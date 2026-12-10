from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    DocumentProcessingStatus,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
    SimulationStateStatus,
    TaxReferenceType,
)
from app.core.config import settings
from app.models import (
    Alert,
    Document,
    EventPublication,
    Invoice,
    Refund,
    Settlement,
    SettlementAdjustment,
    SimulationState,
    TaxRecord,
    Transaction,
)
from app.schemas.financial import (
    AlertOut,
    BreakdownItemOut,
    DashboardActivityOut,
    DashboardBreakdownItemOut,
    DashboardDeductionsOut,
    DashboardInsightOut,
    DashboardOverviewOut,
    DashboardRangeOut,
    DashboardSummaryOut,
    DashboardTrendOut,
    DashboardTrendPointOut,
    FinancialHealthCheckOut,
    FinancialMetricsOut,
    InsightOut,
    MetricComparisonOut,
    MonthlyPointOut,
    SettlementBreakdownItemOut,
    SettlementOut,
    SimulationStatusOut,
    TaxSummaryOut,
    TransactionOut,
)
from app.services.financial import utcnow

CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}

DATE_RANGE_DAYS = {
    "today": 1,
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "365d": 365,
}

IST = ZoneInfo("Asia/Kolkata")
OVERVIEW_GRANULARITIES = ("hour", "day", "week", "month")
OVERVIEW_RANGE_KEYS = (
    "today",
    "yesterday",
    "7d",
    "30d",
    "90d",
    "365d",
    "this_month",
    "last_month",
    "custom",
)
MAX_OVERVIEW_SPAN = timedelta(days=366)
MAX_OVERVIEW_POINTS = 400
PAYMENT_PALETTE = ["#2563EB", "#6366F1", "#0EA5E9", "#14B8A6", "#F59E0B"]
SETTLEMENT_PALETTE = {
    SettlementStatus.COMPLETED: "#059669",
    SettlementStatus.PROCESSING: "#2563EB",
    SettlementStatus.PENDING: "#D97706",
    SettlementStatus.FAILED: "#DC2626",
}


@dataclass(frozen=True)
class OverviewWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    comparison_start: datetime
    comparison_end: datetime
    comparison_label: str
    granularity: Literal["hour", "day", "week", "month"]


def safe_bps(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        return 0
    return (int(numerator) * 10_000) // int(denominator)


def _reconciliation_overview(db: Session, window: OverviewWindow) -> object | None:
    from app.schemas.reconciliation import ReconciliationQuery
    from app.services.reconciliation import ReconciliationService

    supported = {
        "today",
        "yesterday",
        "7d",
        "30d",
        "90d",
        "12m",
        "this_month",
        "previous_month",
        "current_quarter",
        "previous_quarter",
        "current_fy",
        "previous_fy",
        "custom",
    }
    aliases = {"last_month": "previous_month", "365d": "12m"}
    range_key = aliases.get(window.key, window.key)
    if range_key not in supported:
        range_key = "30d"
    try:
        return ReconciliationService(db).summary(
            ReconciliationQuery(
                range_key=range_key,
                start_date=window.start.date() if range_key == "custom" else None,
                end_date=window.end.date() if range_key == "custom" else None,
            )
        )
    except Exception:
        return None


def change_bps(value: int, previous_value: int, unit: str) -> int:
    current = int(value)
    previous = int(previous_value)
    if unit == "bps":
        return current - previous
    if previous <= 0:
        if current == 0:
            return 0
        return 10_000 if current > 0 else -10_000
    return ((current - previous) * 10_000) // previous


def average_order_value(gross_paise: int, transaction_count: int) -> int:
    if transaction_count <= 0:
        return 0
    return int(gross_paise) // int(transaction_count)


def _rupees(paise: int) -> str:
    amount = int(paise)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    return f"{sign}Rs {absolute // 100:,}.{absolute % 100:02d}"


def _bps_label(bps: int) -> str:
    value = int(bps)
    sign = "-" if value < 0 else ""
    return f"{sign}{_format_bps(abs(value), 10_000)}"


def _normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _ist_midnight(moment: datetime) -> datetime:
    local = moment.astimezone(IST)
    return datetime(local.year, local.month, local.day, tzinfo=IST)


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _auto_granularity(span: timedelta) -> Literal["hour", "day", "week", "month"]:
    if span <= timedelta(days=1):
        return "hour"
    if span <= timedelta(days=31):
        return "day"
    if span <= timedelta(days=120):
        return "week"
    return "month"


def _bucket_estimate(start: datetime, end: datetime, granularity: str) -> int:
    span = end - start
    if span < timedelta(0):
        return 1
    if granularity == "hour":
        return int(span // timedelta(hours=1)) + 2
    if granularity == "day":
        return int(span // timedelta(days=1)) + 2
    if granularity == "week":
        return int(span // timedelta(days=7)) + 2
    return (end.year - start.year) * 12 + (end.month - start.month) + 2


def _resolve_granularity(
    start: datetime,
    end: datetime,
    requested: str,
) -> Literal["hour", "day", "week", "month"]:
    if requested not in ("auto", *OVERVIEW_GRANULARITIES):
        raise HTTPException(status_code=400, detail="Invalid granularity.")
    candidate: Literal["hour", "day", "week", "month"] = (
        _auto_granularity(end - start) if requested == "auto" else requested
    )
    index = OVERVIEW_GRANULARITIES.index(candidate)
    while index < len(OVERVIEW_GRANULARITIES) - 1 and _bucket_estimate(start, end, candidate) > MAX_OVERVIEW_POINTS:
        index += 1
        candidate = OVERVIEW_GRANULARITIES[index]
    return candidate


def resolve_overview_range(
    range_key: str | None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    granularity: str = "auto",
) -> OverviewWindow:
    now = utcnow()
    has_start = start_date is not None
    has_end = end_date is not None

    if range_key == "custom" or (range_key is None and (has_start or has_end)):
        if not has_start or not has_end:
            raise HTTPException(status_code=400, detail="Custom ranges require both start_date and end_date.")
        assert start_date is not None and end_date is not None
        start = _normalize_datetime(start_date)
        end = _normalize_datetime(end_date)
        if start > end:
            raise HTTPException(status_code=400, detail="start_date must be before or equal to end_date.")
        if end - start > MAX_OVERVIEW_SPAN:
            raise HTTPException(status_code=400, detail="Date range cannot exceed 366 days.")
        key = "custom"
        label = "Custom range"
        comparison_label = "Previous period"
    elif range_key is None:
        start = now - timedelta(days=30)
        end = now
        key = "30d"
        label = "Last 30 days"
        comparison_label = "Previous 30 days"
    else:
        if has_start or has_end:
            raise HTTPException(status_code=400, detail="Named ranges cannot be combined with custom dates.")
        if range_key not in OVERVIEW_RANGE_KEYS:
            raise HTTPException(status_code=400, detail="Invalid range.")
        today_start = _ist_midnight(now)
        if range_key == "today":
            start, end = today_start, now
            label = "Today"
            comparison_label = "Previous day"
        elif range_key == "yesterday":
            start, end = today_start - timedelta(days=1), today_start
            label = "Yesterday"
            comparison_label = "Previous day"
        elif range_key == "this_month":
            start = datetime(now.astimezone(IST).year, now.astimezone(IST).month, 1, tzinfo=IST)
            end = now
            label = "This month"
            comparison_label = "Previous period"
        elif range_key == "last_month":
            local = now.astimezone(IST)
            year, month = _shift_month(local.year, local.month, -1)
            start = datetime(year, month, 1, tzinfo=IST)
            end = datetime(local.year, local.month, 1, tzinfo=IST)
            label = "Last month"
            comparison_label = "Previous month"
        else:
            days = DATE_RANGE_DAYS[range_key]
            start, end = now - timedelta(days=days), now
            label = f"Last {days} days"
            comparison_label = f"Previous {days} days"
        key = range_key

    duration = end - start
    return OverviewWindow(
        key=key,
        label=label,
        start=start.astimezone(timezone.utc),
        end=end.astimezone(timezone.utc),
        comparison_start=(start - duration).astimezone(timezone.utc),
        comparison_end=start.astimezone(timezone.utc),
        comparison_label=comparison_label,
        granularity=_resolve_granularity(start, end, granularity),
    )


def _align_bucket(moment: datetime, granularity: str) -> datetime:
    local = moment.astimezone(IST).replace(tzinfo=None)
    if granularity == "hour":
        return local.replace(minute=0, second=0, microsecond=0)
    if granularity == "day":
        return local.replace(hour=0, minute=0, second=0, microsecond=0)
    if granularity == "week":
        day = local.date() - timedelta(days=local.weekday())
        return datetime.combine(day, time.min)
    return datetime(local.year, local.month, 1)


def _next_bucket(bucket: datetime, granularity: str) -> datetime:
    if granularity == "hour":
        return bucket + timedelta(hours=1)
    if granularity == "day":
        return bucket + timedelta(days=1)
    if granularity == "week":
        return bucket + timedelta(days=7)
    year, month = _shift_month(bucket.year, bucket.month, 1)
    return datetime(year, month, 1)


def overview_buckets(start: datetime, end: datetime, granularity: str) -> list[datetime]:
    first = _align_bucket(start, granularity)
    last = end.astimezone(IST).replace(tzinfo=None)
    buckets: list[datetime] = []
    cursor = first
    while cursor <= last and len(buckets) < MAX_OVERVIEW_POINTS:
        buckets.append(cursor)
        cursor = _next_bucket(cursor, granularity)
    return buckets


def _bucket_label(bucket: datetime, granularity: str) -> str:
    if granularity == "hour":
        return bucket.strftime("%b %d %H:%M")
    if granularity == "day":
        return bucket.strftime("%b %d")
    if granularity == "week":
        return f"Week of {bucket.strftime('%b %d')}"
    return bucket.strftime("%b %Y")


def _int_value(value: object) -> int:
    return int(value or 0)


def resolve_range(range_key: str | None, period_days: int) -> tuple[int, str | None]:
    if range_key is None:
        return period_days, None
    if range_key not in DATE_RANGE_DAYS:
        return period_days, None
    return DATE_RANGE_DAYS[range_key], range_key


def _range_start(range_key: str | None, period_days: int, end: datetime) -> datetime:
    if range_key == "today":
        ist = end.astimezone(ZoneInfo("Asia/Kolkata"))
        midnight = datetime(ist.year, ist.month, ist.day, tzinfo=ZoneInfo("Asia/Kolkata"))
        return midnight.astimezone(timezone.utc)
    return end - timedelta(days=period_days)


def _sum(rows: list[tuple[int | None]], index: int = 0) -> int:
    return int(sum((row[index] or 0) for row in rows))


def _format_bps(numerator: int, denominator: int) -> str:
    if denominator <= 0:
        return "0.00%"
    bps = (numerator * 10_000) // denominator
    return f"{bps // 100}.{bps % 100:02d}%"


def _month_key(moment: datetime) -> str:
    return f"{moment.year:04d}-{moment.month:02d}"


def _month_label(key: str) -> str:
    year, month = key.split("-")
    return date(int(year), int(month), 1).strftime("%b %Y")


def _month_range(start: datetime, end: datetime) -> list[str]:
    cursor = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    keys: list[str] = []
    while cursor <= last:
        keys.append(f"{cursor.year:04d}-{cursor.month:02d}")
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return keys


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()

    def summary(self, period_days: int = 30, range_key: str | None = None) -> DashboardSummaryOut:
        end = utcnow()
        start = _range_start(range_key, period_days, end)

        transaction_rows = list(
            self.db.execute(
                select(
                    sa.func.coalesce(sa.func.sum(Transaction.amount_paise), 0),
                    sa.func.coalesce(sa.func.sum(Transaction.fee_paise), 0),
                    sa.func.coalesce(sa.func.sum(Transaction.gst_paise), 0),
                    sa.func.count(Transaction.id),
                ).where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.captured_at.is_not(None),
                    Transaction.captured_at >= start,
                    Transaction.captured_at <= end,
                )
            ).one()
        )
        gross = int(transaction_rows[0] or 0)
        fees = int(transaction_rows[1] or 0)
        processing_gst = int(transaction_rows[2] or 0)
        transaction_count = int(transaction_rows[3] or 0)

        refunds_paise = int(
            self.db.scalar(
                select(sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0)).where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.refund_status == RefundStatus.PROCESSED,
                    Refund.processed_at.is_not(None),
                    Refund.processed_at >= start,
                    Refund.processed_at <= end,
                )
            )
            or 0
        )

        adjustment_paise = int(
            self.db.scalar(
                select(sa.func.coalesce(sa.func.sum(SettlementAdjustment.signed_amount_paise), 0)).where(
                    SettlementAdjustment.merchant_id == self.merchant_id,
                    SettlementAdjustment.created_at >= start,
                    SettlementAdjustment.created_at <= end,
                )
            )
            or 0
        )

        settlement_rows = list(
            self.db.execute(
                select(
                    sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise), 0),
                    sa.func.coalesce(sa.func.sum(Settlement.actual_payout_paise), 0),
                    sa.func.count(Settlement.id),
                ).where(
                    Settlement.merchant_id == self.merchant_id,
                    Settlement.settlement_date >= start,
                    Settlement.settlement_date <= end,
                )
            ).one()
        )
        expected_from_settlements = int(settlement_rows[0] or 0)
        actual_payout = int(settlement_rows[1] or 0)
        settlement_count = int(settlement_rows[2] or 0)
        expected_payout = gross - refunds_paise - fees - processing_gst + adjustment_paise

        method_rows = list(
            self.db.execute(
                select(Transaction.payment_method, sa.func.coalesce(sa.func.sum(Transaction.amount_paise), 0))
                .where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.captured_at.is_not(None),
                    Transaction.captured_at >= start,
                    Transaction.captured_at <= end,
                )
                .group_by(Transaction.payment_method)
                .order_by(sa.desc(sa.func.sum(Transaction.amount_paise)))
            ).all()
        )
        palette = ["#2563EB", "#6366F1", "#0EA5E9", "#14B8A6", "#F59E0B"]
        payment_methods = [
            BreakdownItemOut(
                label=method.value if isinstance(method, PaymentMethod) else str(method),
                amount_paise=int(amount or 0),
                color=palette[index % len(palette)],
            )
            for index, (method, amount) in enumerate(method_rows)
        ]

        settlement_rows_by_status = list(
            self.db.execute(
                select(Settlement.settlement_status, sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise), 0))
                .where(
                    Settlement.merchant_id == self.merchant_id,
                    Settlement.settlement_date >= start,
                    Settlement.settlement_date <= end,
                )
                .group_by(Settlement.settlement_status)
                .order_by(sa.asc(Settlement.settlement_status))
            ).all()
        )
        settlement_palette = {
            SettlementStatus.COMPLETED: "#059669",
            SettlementStatus.PROCESSING: "#2563EB",
            SettlementStatus.PENDING: "#D97706",
            SettlementStatus.FAILED: "#DC2626",
        }
        settlement_breakdown = [
            BreakdownItemOut(
                label=status.value.title() if isinstance(status, SettlementStatus) else str(status).title(),
                amount_paise=int(amount or 0),
                color=settlement_palette.get(status, "#64748B"),
            )
            for status, amount in settlement_rows_by_status
        ]

        monthly_sales = list(
            self.db.execute(
                select(
                    sa.func.to_char(
                        sa.func.timezone("Asia/Kolkata", Transaction.captured_at),
                        "YYYY-MM",
                    ),
                    sa.func.coalesce(sa.func.sum(Transaction.amount_paise), 0),
                )
                .where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.captured_at.is_not(None),
                    Transaction.captured_at >= start,
                    Transaction.captured_at <= end,
                )
                .group_by(sa.text("1"))
                .order_by(sa.text("1"))
            ).all()
        )
        monthly_refunds = list(
            self.db.execute(
                select(
                    sa.func.to_char(sa.func.timezone("Asia/Kolkata", Refund.processed_at), "YYYY-MM"),
                    sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0),
                )
                .where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.refund_status == RefundStatus.PROCESSED,
                    Refund.processed_at.is_not(None),
                    Refund.processed_at >= start,
                    Refund.processed_at <= end,
                )
                .group_by(sa.text("1"))
                .order_by(sa.text("1"))
            ).all()
        )
        monthly_settlements = list(
            self.db.execute(
                select(
                    sa.func.to_char(sa.func.timezone("Asia/Kolkata", Settlement.settlement_date), "YYYY-MM"),
                    sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise), 0),
                    sa.func.coalesce(sa.func.sum(Settlement.actual_payout_paise), 0),
                )
                .where(
                    Settlement.merchant_id == self.merchant_id,
                    Settlement.settlement_date >= start,
                    Settlement.settlement_date <= end,
                )
                .group_by(sa.text("1"))
                .order_by(sa.text("1"))
            ).all()
        )

        sales_by_month = {str(key): int(value or 0) for key, value in monthly_sales}
        refunds_by_month = {str(key): int(value or 0) for key, value in monthly_refunds}
        expected_by_month = {str(key): int(expected or 0) for key, _, expected in monthly_settlements}
        actual_by_month = {str(key): int(actual or 0) for key, _, actual in monthly_settlements}
        months = _month_range(start, end)
        monthly_points = [
            MonthlyPointOut(
                label=_month_label(key),
                sales_paise=sales_by_month.get(key, 0),
                refunds_paise=refunds_by_month.get(key, 0),
                expected_payout_paise=expected_by_month.get(key, 0),
                actual_payout_paise=actual_by_month.get(key, 0),
            )
            for key in months
        ]

        return DashboardSummaryOut(
            period_start=start,
            period_end=end,
            gross_sales_paise=gross,
            refunds_paise=refunds_paise,
            fees_paise=fees,
            processing_fee_gst_paise=processing_gst,
            adjustments_paise=adjustment_paise,
            expected_payout_paise=expected_payout,
            actual_payout_paise=actual_payout,
            settlement_difference_paise=actual_payout - expected_from_settlements,
            transaction_count=transaction_count,
            settlement_count=settlement_count,
            payment_methods=payment_methods,
            settlements=settlement_breakdown,
            monthly_points=monthly_points,
            generated_at=end,
        )

    def overview(
        self,
        range_key: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        granularity: str = "auto",
        limit: int = 8,
    ) -> DashboardOverviewOut:
        window = resolve_overview_range(range_key, start_date, end_date, granularity)
        now = utcnow()
        safe_limit = max(1, min(int(limit), 50))

        current_txn = sa.and_(Transaction.captured_at >= window.start, Transaction.captured_at <= window.end)
        previous_txn = sa.and_(
            Transaction.captured_at >= window.comparison_start,
            Transaction.captured_at <= window.comparison_end,
        )
        txn_row = self.db.execute(
            select(
                sa.func.coalesce(sa.func.sum(Transaction.amount_paise).filter(current_txn), 0),
                sa.func.coalesce(sa.func.sum(Transaction.fee_paise).filter(current_txn), 0),
                sa.func.coalesce(sa.func.sum(Transaction.gst_paise).filter(current_txn), 0),
                sa.func.count(Transaction.id).filter(current_txn),
                sa.func.coalesce(sa.func.sum(Transaction.amount_paise).filter(previous_txn), 0),
                sa.func.coalesce(sa.func.sum(Transaction.fee_paise).filter(previous_txn), 0),
                sa.func.coalesce(sa.func.sum(Transaction.gst_paise).filter(previous_txn), 0),
                sa.func.count(Transaction.id).filter(previous_txn),
            ).where(
                Transaction.merchant_id == self.merchant_id,
                Transaction.payment_status.in_(CAPTURED_STATUSES),
                Transaction.captured_at.is_not(None),
                Transaction.captured_at >= window.comparison_start,
                Transaction.captured_at <= window.end,
            )
        ).one()

        current_refund_processed = sa.and_(
            Refund.refund_status == RefundStatus.PROCESSED,
            Refund.processed_at >= window.start,
            Refund.processed_at <= window.end,
        )
        previous_refund_processed = sa.and_(
            Refund.refund_status == RefundStatus.PROCESSED,
            Refund.processed_at >= window.comparison_start,
            Refund.processed_at <= window.comparison_end,
        )
        current_refund_initiated = sa.and_(
            Refund.initiated_at >= window.start,
            Refund.initiated_at <= window.end,
        )
        previous_refund_initiated = sa.and_(
            Refund.initiated_at >= window.comparison_start,
            Refund.initiated_at <= window.comparison_end,
        )
        refund_row = self.db.execute(
            select(
                sa.func.coalesce(sa.func.sum(Refund.amount_paise).filter(current_refund_processed), 0),
                sa.func.coalesce(sa.func.sum(Refund.amount_paise).filter(previous_refund_processed), 0),
                sa.func.count(Refund.id).filter(current_refund_processed),
                sa.func.count(Refund.id).filter(previous_refund_processed),
                sa.func.count(Refund.id).filter(
                    sa.and_(Refund.refund_status.in_((RefundStatus.PENDING, RefundStatus.FAILED)), current_refund_initiated)
                ),
                sa.func.coalesce(
                    sa.func.sum(Refund.amount_paise).filter(
                        sa.and_(
                            Refund.refund_status.in_((RefundStatus.PENDING, RefundStatus.FAILED)),
                            current_refund_initiated,
                        )
                    ),
                    0,
                ),
                sa.func.count(Refund.id).filter(
                    sa.and_(Refund.refund_status == RefundStatus.PENDING, current_refund_initiated)
                ),
                sa.func.count(Refund.id).filter(
                    sa.and_(Refund.refund_status == RefundStatus.FAILED, current_refund_initiated)
                ),
            ).where(
                Refund.merchant_id == self.merchant_id,
                sa.or_(
                    sa.and_(
                        Refund.initiated_at >= window.comparison_start,
                        Refund.initiated_at <= window.end,
                    ),
                    sa.and_(
                        Refund.processed_at >= window.comparison_start,
                        Refund.processed_at <= window.end,
                    ),
                ),
            )
        ).one()

        current_adjustment = sa.and_(
            SettlementAdjustment.created_at >= window.start,
            SettlementAdjustment.created_at <= window.end,
        )
        previous_adjustment = sa.and_(
            SettlementAdjustment.created_at >= window.comparison_start,
            SettlementAdjustment.created_at <= window.comparison_end,
        )
        adjustment_row = self.db.execute(
            select(
                sa.func.coalesce(sa.func.sum(SettlementAdjustment.signed_amount_paise).filter(current_adjustment), 0),
                sa.func.coalesce(sa.func.sum(SettlementAdjustment.signed_amount_paise).filter(previous_adjustment), 0),
            ).where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                SettlementAdjustment.created_at >= window.comparison_start,
                SettlementAdjustment.created_at <= window.end,
            )
        ).one()

        current_settlement = sa.and_(
            Settlement.settlement_date >= window.start,
            Settlement.settlement_date <= window.end,
        )
        previous_settlement = sa.and_(
            Settlement.settlement_date >= window.comparison_start,
            Settlement.settlement_date <= window.comparison_end,
        )
        settlement_row = self.db.execute(
            select(
                sa.func.count(Settlement.id).filter(current_settlement),
                sa.func.count(Settlement.id).filter(
                    sa.and_(current_settlement, Settlement.settlement_status == SettlementStatus.COMPLETED)
                ),
                sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise).filter(current_settlement), 0),
                sa.func.coalesce(sa.func.sum(Settlement.actual_payout_paise).filter(current_settlement), 0),
                sa.func.count(Settlement.id).filter(previous_settlement),
                sa.func.count(Settlement.id).filter(
                    sa.and_(previous_settlement, Settlement.settlement_status == SettlementStatus.COMPLETED)
                ),
                sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise).filter(previous_settlement), 0),
                sa.func.coalesce(sa.func.sum(Settlement.actual_payout_paise).filter(previous_settlement), 0),
                sa.func.count(Settlement.id).filter(
                    sa.and_(
                        current_settlement,
                        Settlement.actual_payout_paise != Settlement.expected_payout_paise,
                    )
                ),
                    sa.func.coalesce(
                        sa.func.sum(
                            sa.func.abs(Settlement.actual_payout_paise - Settlement.expected_payout_paise)
                        ).filter(
                            sa.and_(
                                current_settlement,
                                Settlement.actual_payout_paise != Settlement.expected_payout_paise,
                            )
                        ),
                        0,
                    ),
            ).where(
                Settlement.merchant_id == self.merchant_id,
                Settlement.settlement_date >= window.comparison_start,
                Settlement.settlement_date <= window.end,
            )
        ).one()

        gross_sales = _int_value(txn_row[0])
        fees_paise = _int_value(txn_row[1])
        processing_gst = _int_value(txn_row[2])
        transaction_count = _int_value(txn_row[3])
        previous_gross_sales = _int_value(txn_row[4])
        previous_fees_paise = _int_value(txn_row[5])
        previous_processing_gst = _int_value(txn_row[6])
        previous_transaction_count = _int_value(txn_row[7])

        refunds_paise = _int_value(refund_row[0])
        previous_refunds_paise = _int_value(refund_row[1])
        pending_failed_refund_count = _int_value(refund_row[4])
        pending_failed_refund_amount = _int_value(refund_row[5])
        pending_refund_count = _int_value(refund_row[6])
        failed_refund_count = _int_value(refund_row[7])
        adjustments_paise = _int_value(adjustment_row[0])
        previous_adjustments_paise = _int_value(adjustment_row[1])

        settlement_count = _int_value(settlement_row[0])
        completed_settlement_count = _int_value(settlement_row[1])
        expected_from_settlements = _int_value(settlement_row[2])
        actual_payout_paise = _int_value(settlement_row[3])
        previous_settlement_count = _int_value(settlement_row[4])
        previous_completed_settlement_count = _int_value(settlement_row[5])
        discrepancy_count = _int_value(settlement_row[8])
        discrepancy_amount = _int_value(settlement_row[9])

        net_payout = gross_sales - refunds_paise - fees_paise - processing_gst + adjustments_paise
        previous_net_payout = (
            previous_gross_sales
            - previous_refunds_paise
            - previous_fees_paise
            - previous_processing_gst
            + previous_adjustments_paise
        )
        expected_payout = net_payout
        settlement_rate_bps = safe_bps(completed_settlement_count, settlement_count)
        previous_settlement_rate_bps = safe_bps(previous_completed_settlement_count, previous_settlement_count)
        average_order = average_order_value(gross_sales, transaction_count)
        previous_average_order = average_order_value(previous_gross_sales, previous_transaction_count)

        def metric(
            key: str,
            label: str,
            value: int,
            previous_value: int,
            unit: Literal["paise", "bps", "count"],
        ) -> MetricComparisonOut:
            return MetricComparisonOut(
                key=key,
                label=label,
                value=value,
                previous_value=previous_value,
                change_bps=change_bps(value, previous_value, unit),
                unit=unit,
                caption=f"vs {window.comparison_label.lower()}",
            )

        kpis = {
            "gross_sales": metric("gross_sales", "Gross sales", gross_sales, previous_gross_sales, "paise"),
            "net_payout": metric("net_payout", "Net payout", net_payout, previous_net_payout, "paise"),
            "fees": metric("fees", "Processing fees", fees_paise, previous_fees_paise, "paise"),
            "refunds": metric("refunds", "Refunds", refunds_paise, previous_refunds_paise, "paise"),
            "settlement_success_rate": metric(
                "settlement_success_rate",
                "Settlement success rate",
                settlement_rate_bps,
                previous_settlement_rate_bps,
                "bps",
            ),
            "average_order_value": metric(
                "average_order_value",
                "Average order value",
                average_order,
                previous_average_order,
                "paise",
            ),
        }

        txn_bucket = sa.func.date_trunc(
            window.granularity,
            sa.func.timezone("Asia/Kolkata", Transaction.captured_at),
        )
        txn_trend_rows = list(
            self.db.execute(
                select(
                    txn_bucket,
                    sa.func.coalesce(sa.func.sum(Transaction.amount_paise), 0),
                    sa.func.coalesce(sa.func.sum(Transaction.fee_paise), 0),
                    sa.func.coalesce(sa.func.sum(Transaction.gst_paise), 0),
                    sa.func.count(Transaction.id),
                ).where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.captured_at.is_not(None),
                    current_txn,
                )
                .group_by(txn_bucket)
                .order_by(txn_bucket)
            ).all()
        )
        refund_bucket = sa.func.date_trunc(
            window.granularity,
            sa.func.timezone("Asia/Kolkata", Refund.processed_at),
        )
        refund_trend_rows = list(
            self.db.execute(
                select(
                    refund_bucket,
                    sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0),
                ).where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.refund_status == RefundStatus.PROCESSED,
                    Refund.processed_at.is_not(None),
                    current_refund_processed,
                )
                .group_by(refund_bucket)
                .order_by(refund_bucket)
            ).all()
        )
        adjustment_bucket = sa.func.date_trunc(
            window.granularity,
            sa.func.timezone("Asia/Kolkata", SettlementAdjustment.created_at),
        )
        adjustment_trend_rows = list(
            self.db.execute(
                select(
                    adjustment_bucket,
                    sa.func.coalesce(sa.func.sum(SettlementAdjustment.signed_amount_paise), 0),
                ).where(
                    SettlementAdjustment.merchant_id == self.merchant_id,
                    current_adjustment,
                )
                .group_by(adjustment_bucket)
                .order_by(adjustment_bucket)
            ).all()
        )

        def bucket_key(value: object) -> object:
            if isinstance(value, datetime):
                return value.replace(tzinfo=None)
            return value

        txn_by_bucket = {
            bucket_key(row[0]): tuple(_int_value(row[index]) for index in range(1, 5))
            for row in txn_trend_rows
        }
        refund_by_bucket = {bucket_key(row[0]): _int_value(row[1]) for row in refund_trend_rows}
        adjustment_by_bucket = {bucket_key(row[0]): _int_value(row[1]) for row in adjustment_trend_rows}

        points: list[DashboardTrendPointOut] = []
        for bucket in overview_buckets(window.start, window.end, window.granularity):
            sales, bucket_fees, bucket_gst, bucket_count = txn_by_bucket.get(
                bucket.replace(tzinfo=None), (0, 0, 0, 0)
            )
            bucket_refunds = refund_by_bucket.get(bucket.replace(tzinfo=None), 0)
            bucket_adjustments = adjustment_by_bucket.get(bucket.replace(tzinfo=None), 0)
            points.append(
                DashboardTrendPointOut(
                    label=_bucket_label(bucket, window.granularity),
                    start=bucket.replace(tzinfo=IST).astimezone(timezone.utc),
                    sales_paise=sales,
                    refunds_paise=bucket_refunds,
                    fees_paise=bucket_fees,
                    net_payout_paise=sales - bucket_refunds - bucket_fees - bucket_gst + bucket_adjustments,
                    transaction_count=bucket_count,
                )
            )
        trend = DashboardTrendOut(granularity=window.granularity, points=points)

        method_rows = list(
            self.db.execute(
                select(
                    Transaction.payment_method,
                    sa.func.coalesce(sa.func.sum(Transaction.amount_paise), 0),
                    sa.func.count(Transaction.id),
                ).where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.captured_at.is_not(None),
                    current_txn,
                )
                .group_by(Transaction.payment_method)
                .order_by(sa.desc(sa.func.sum(Transaction.amount_paise)), sa.asc(Transaction.payment_method))
            ).all()
        )
        method_total = sum(_int_value(row[1]) for row in method_rows)
        payment_methods = [
            DashboardBreakdownItemOut(
                label=method.value if isinstance(method, PaymentMethod) else str(method),
                amount_paise=_int_value(amount),
                transaction_count=_int_value(count),
                percentage_bps=safe_bps(_int_value(amount), method_total),
                color=PAYMENT_PALETTE[index % len(PAYMENT_PALETTE)],
            )
            for index, (method, amount, count) in enumerate(method_rows)
        ]

        settlement_status_rows = list(
            self.db.execute(
                select(
                    Settlement.settlement_status,
                    sa.func.coalesce(sa.func.sum(Settlement.expected_payout_paise), 0),
                    sa.func.coalesce(sa.func.sum(Settlement.actual_payout_paise), 0),
                    sa.func.count(Settlement.id),
                ).where(
                    Settlement.merchant_id == self.merchant_id,
                    current_settlement,
                )
                .group_by(Settlement.settlement_status)
                .order_by(sa.asc(Settlement.settlement_status))
            ).all()
        )
        settlement_total = sum(_int_value(row[1]) for row in settlement_status_rows)
        settlement_breakdown = [
            SettlementBreakdownItemOut(
                label=status.value.title() if isinstance(status, SettlementStatus) else str(status).title(),
                status=status.value if isinstance(status, SettlementStatus) else str(status),
                settlement_count=_int_value(count),
                expected_payout_paise=_int_value(expected),
                actual_payout_paise=_int_value(actual),
                percentage_bps=safe_bps(_int_value(expected), settlement_total),
                color=SETTLEMENT_PALETTE.get(status, "#64748B"),
            )
            for status, expected, actual, count in settlement_status_rows
        ]

        deductions = DashboardDeductionsOut(
            gross_sales_paise=gross_sales,
            refunds_paise=refunds_paise,
            fees_paise=fees_paise,
            processing_gst_paise=processing_gst,
            adjustments_paise=adjustments_paise,
            expected_payout_paise=expected_payout,
            actual_payout_paise=actual_payout_paise,
            variance_paise=actual_payout_paise - expected_from_settlements,
        )

        recent_transactions = [
            TransactionOut.model_validate(item)
            for item in self.db.scalars(
                select(Transaction)
                .where(Transaction.merchant_id == self.merchant_id)
                .order_by(sa.desc(Transaction.created_at), sa.desc(Transaction.id))
                .limit(safe_limit)
            ).all()
        ]
        upcoming_settlements = [
            SettlementOut.model_validate(item)
            for item in self.db.scalars(
                select(Settlement)
                .where(
                    Settlement.merchant_id == self.merchant_id,
                    Settlement.settlement_date >= now,
                    Settlement.settlement_status.in_((SettlementStatus.PENDING, SettlementStatus.PROCESSING)),
                )
                .order_by(sa.asc(Settlement.settlement_date), sa.asc(Settlement.id))
                .limit(min(safe_limit, 5))
            ).all()
        ]

        discrepancy_rows = list(
            self.db.execute(
                select(
                    Settlement.settlement_reference,
                    Settlement.expected_payout_paise,
                    Settlement.actual_payout_paise,
                ).where(
                    Settlement.merchant_id == self.merchant_id,
                    current_settlement,
                    Settlement.actual_payout_paise != Settlement.expected_payout_paise,
                )
                .order_by(sa.desc(Settlement.settlement_date), sa.desc(Settlement.id))
                .limit(3)
            ).all()
        )
        open_alerts = _int_value(
            self.db.scalar(
                select(sa.func.count(Alert.id)).where(
                    Alert.merchant_id == self.merchant_id,
                    Alert.alert_status == AlertStatus.OPEN,
                )
            )
        )
        alert_rows = list(
            self.db.execute(
                select(Alert.title, Alert.severity).where(
                    Alert.merchant_id == self.merchant_id,
                    Alert.alert_status == AlertStatus.OPEN,
                )
                .order_by(sa.desc(Alert.created_at), sa.desc(Alert.id))
                .limit(3)
            ).all()
        )

        insights: list[DashboardInsightOut] = []
        refund_rate_bps = safe_bps(refunds_paise, gross_sales)
        if gross_sales > 0:
            insights.append(
                DashboardInsightOut(
                    id="refund-rate",
                    rule_id="REFUND_RATE_5PCT_V1",
                    category="Refunds",
                    severity=AlertSeverity.WARNING if refund_rate_bps >= 500 else AlertSeverity.INFO,
                    title="Refund rate within review threshold" if refund_rate_bps < 500 else "Refund rate elevated",
                    detail=f"Processed refunds represent {_bps_label(refund_rate_bps)} of captured sales in {window.label.lower()}.",
                    impact_paise=refunds_paise,
                    href="/refunds",
                    evidence=[
                        f"Processed refunds {_rupees(refunds_paise)}",
                        f"Captured sales {_rupees(gross_sales)}",
                        f"Refund rate {_bps_label(refund_rate_bps)}",
                    ],
                )
            )
        if discrepancy_count > 0:
            discrepancy_evidence = [
                f"{reference}: expected {_rupees(expected)}, actual {_rupees(actual)}, variance {_rupees(_int_value(actual) - _int_value(expected))}"
                for reference, expected, actual in discrepancy_rows
            ]
            if not discrepancy_evidence:
                discrepancy_evidence = [f"Discrepant settlements {discrepancy_count}"]
            discrepancy_evidence.append(f"Absolute variance {_rupees(discrepancy_amount)}")
            insights.append(
                DashboardInsightOut(
                    id="settlement-discrepancy",
                    rule_id="SETTLEMENT_VARIANCE_V1",
                    category="Settlements",
                    severity=AlertSeverity.DANGER,
                    title="Settlement payout variance detected",
                    detail=f"{discrepancy_count} settlement record(s) show a difference between expected and actual payouts.",
                    impact_paise=discrepancy_amount,
                    href="/settlements",
                    evidence=discrepancy_evidence[:4],
                )
            )
        else:
            insights.append(
                DashboardInsightOut(
                    id="settlement-reconciled",
                    rule_id="SETTLEMENT_RECONCILED_V1",
                    category="Settlements",
                    severity=AlertSeverity.INFO,
                    title="Settlement payouts match expected amounts",
                    detail=f"All {settlement_count} settlement record(s) in the selected range match expected payouts.",
                    impact_paise=0,
                    href="/settlements",
                    evidence=[
                        f"Settlements in range {settlement_count}",
                        f"Expected payouts {_rupees(expected_from_settlements)}",
                        f"Actual payouts {_rupees(actual_payout_paise)}",
                    ],
                )
            )
        if payment_methods:
            top_label, top_amount, top_count = max(
                ((item.label, item.amount_paise, item.transaction_count) for item in payment_methods),
                key=lambda item: (item[1], item[0]),
            )
            insights.append(
                DashboardInsightOut(
                    id="top-payment-method",
                    rule_id="TOP_PAYMENT_METHOD_V1",
                    category="Payments",
                    severity=AlertSeverity.INFO,
                    title=f"{top_label} leads collections",
                    detail=f"{top_label} accounts for {_bps_label(safe_bps(top_amount, gross_sales))} of captured sales.",
                    impact_paise=top_amount,
                    href="/transactions",
                    evidence=[
                        f"Top method {top_label}",
                        f"Collections {_rupees(top_amount)}",
                        f"Transactions {top_count}",
                        f"Share {_bps_label(safe_bps(top_amount, gross_sales))}",
                    ],
                )
            )
        if open_alerts > 0:
            alert_evidence = [f"Open alerts {open_alerts}"]
            alert_evidence.extend(f"{title}: {severity.value if isinstance(severity, AlertSeverity) else severity}" for title, severity in alert_rows)
            insights.append(
                DashboardInsightOut(
                    id="open-alerts",
                    rule_id="OPEN_ALERTS_V1",
                    category="Risk",
                    severity=AlertSeverity.WARNING,
                    title=f"{open_alerts} open alert{'s' if open_alerts != 1 else ''}",
                    detail="Open monitoring alerts require review.",
                    impact_paise=0,
                    href="/alerts",
                    evidence=alert_evidence[:4],
                )
            )
        if pending_failed_refund_count > 0:
            insights.append(
                DashboardInsightOut(
                    id="refund-status-watch",
                    rule_id="REFUND_STATUS_WATCH_V1",
                    category="Refunds",
                    severity=AlertSeverity.DANGER if failed_refund_count > 0 else AlertSeverity.WARNING,
                    title="Refunds require attention",
                    detail="Pending or failed refunds were recorded in the selected range.",
                    impact_paise=pending_failed_refund_amount,
                    href="/refunds",
                    evidence=[
                        f"Pending refunds {pending_refund_count}",
                        f"Failed refunds {failed_refund_count}",
                        f"Affected amount {_rupees(pending_failed_refund_amount)}",
                    ],
                )
            )

        freshness_row = self.db.execute(
            select(
                select(sa.func.max(Transaction.created_at))
                .where(Transaction.merchant_id == self.merchant_id)
                .scalar_subquery(),
                select(sa.func.max(Refund.created_at))
                .where(Refund.merchant_id == self.merchant_id)
                .scalar_subquery(),
                select(sa.func.max(Settlement.created_at))
                .where(Settlement.merchant_id == self.merchant_id)
                .scalar_subquery(),
            )
        ).one()
        activity_timestamps = [item for item in freshness_row if isinstance(item, datetime)]
        latest_activity = max(activity_timestamps) if activity_timestamps else now
        activity_age = now - latest_activity if latest_activity.tzinfo else now - latest_activity.replace(tzinfo=timezone.utc)
        activity_age_minutes = max(0, int(activity_age // timedelta(minutes=1)))
        if not activity_timestamps or activity_age > timedelta(days=7):
            freshness_status: Literal["ok", "warning", "danger"] = "danger"
        elif activity_age > timedelta(days=1):
            freshness_status = "warning"
        else:
            freshness_status = "ok"

        published_at = self.db.scalar(
            select(sa.func.max(EventPublication.published_at)).where(
                EventPublication.merchant_id == self.merchant_id
            )
        )
        if isinstance(published_at, datetime):
            publication_age = now - published_at if published_at.tzinfo else now - published_at.replace(tzinfo=timezone.utc)
            publication_age_minutes = max(0, int(publication_age // timedelta(minutes=1)))
            if publication_age > timedelta(hours=24):
                publication_status: Literal["ok", "warning", "danger"] = "danger"
            elif publication_age > timedelta(minutes=15):
                publication_status = "warning"
            else:
                publication_status = "ok"
            publication_observed_at = published_at
            publication_detail = f"Latest event publication {publication_age_minutes} minute(s) ago."
        else:
            publication_status = "danger"
            publication_observed_at = now
            publication_detail = "No event publication found for this merchant."

        health: list[FinancialHealthCheckOut] = [
            FinancialHealthCheckOut(
                id="data-freshness",
                label="Financial data freshness",
                status=freshness_status,
                detail=f"Latest financial activity {activity_age_minutes} minute(s) ago.",
                observed_at=latest_activity,
                href="/transactions",
            ),
            FinancialHealthCheckOut(
                id="settlement-reconciliation",
                label="Settlement reconciliation",
                status="danger" if discrepancy_count > 0 else "ok",
                detail=(
                    f"{discrepancy_count} settlement record(s) differ by {_rupees(discrepancy_amount)} in total."
                    if discrepancy_count > 0
                    else f"All {settlement_count} settlement record(s) match expected payouts."
                ),
                observed_at=now,
                href="/settlements",
            ),
            FinancialHealthCheckOut(
                id="refund-rate",
                label="Refund rate",
                status="warning" if refund_rate_bps >= 500 else "ok",
                detail=f"Refund rate is {_bps_label(refund_rate_bps)} of captured sales.",
                observed_at=now,
                href="/refunds",
            ),
            FinancialHealthCheckOut(
                id="open-alerts",
                label="Open alerts",
                status="warning" if open_alerts > 0 else "ok",
                detail=f"{open_alerts} open alert(s) in the monitoring queue.",
                observed_at=now,
                href="/alerts",
            ),
            FinancialHealthCheckOut(
                id="event-publication",
                label="Event publication",
                status=publication_status,
                detail=publication_detail,
                observed_at=publication_observed_at,
                href="/events",
            ),
        ]

        reconciliation_summary = _reconciliation_overview(self.db, window)
        return DashboardOverviewOut(
            selected_range=DashboardRangeOut(
                key=window.key,
                label=window.label,
                start=window.start,
                end=window.end,
                comparison_label=window.comparison_label,
                comparison_start=window.comparison_start,
                comparison_end=window.comparison_end,
                granularity=window.granularity,
            ),
            kpis=kpis,
            trend=trend,
            payment_methods=payment_methods,
            settlement_breakdown=settlement_breakdown,
            deductions=deductions,
            recent_transactions=recent_transactions,
            upcoming_settlements=upcoming_settlements,
            insights=insights,
            health=health,
            reconciliation=reconciliation_summary,
            generated_at=now,
        )

    def insights(self, period_days: int = 30, range_key: str | None = None) -> list[InsightOut]:
        summary = self.summary(period_days, range_key)
        insights: list[InsightOut] = []

        if summary.gross_sales_paise:
            refund_rate = _format_bps(summary.refunds_paise, summary.gross_sales_paise)
            insights.append(
                InsightOut(
                    id="refund-rate",
                    category="Refunds",
                    severity="warning" if summary.refunds_paise * 100 > summary.gross_sales_paise else "info",
                    title="Refund rate",
                    detail=f"{refund_rate} of captured sales were refunded in the selected period.",
                    impact_paise=summary.refunds_paise,
                )
            )

        if summary.settlement_difference_paise:
            insights.append(
                InsightOut(
                    id="settlement-difference",
                    category="Settlements",
                    severity="danger",
                    title="Settlement discrepancy detected",
                    detail="Actual payout differs from the expected payout derived from settlement records.",
                    impact_paise=summary.settlement_difference_paise,
                )
            )
        else:
            insights.append(
                InsightOut(
                    id="settlement-reconciled",
                    category="Settlements",
                    severity="info",
                    title="Settlements reconciled",
                    detail="Actual payouts match expected payouts for the selected period.",
                    impact_paise=0,
                )
            )

        if summary.payment_methods:
            top = max(summary.payment_methods, key=lambda item: item.amount_paise)
            share = _format_bps(top.amount_paise, summary.gross_sales_paise)
            insights.append(
                InsightOut(
                    id="top-payment-method",
                    category="Payments",
                    severity="info",
                    title=f"{top.label} leads collections",
                    detail=f"{top.label} accounts for {share} of captured sales.",
                    impact_paise=top.amount_paise,
                )
            )

        open_alerts = int(
            self.db.scalar(
                select(sa.func.count(Alert.id)).where(
                    Alert.merchant_id == self.merchant_id,
                    Alert.alert_status == AlertStatus.OPEN,
                )
            )
            or 0
        )
        if open_alerts:
            insights.append(
                InsightOut(
                    id="open-alerts",
                    category="Monitoring",
                    severity="warning",
                    title=f"{open_alerts} open alert{'s' if open_alerts != 1 else ''}",
                    detail="Review the monitoring queue for unresolved financial events.",
                    impact_paise=0,
                )
            )

        return insights

    def activity(self, period_days: int = 30, limit: int = 8, range_key: str | None = None) -> DashboardActivityOut:
        transactions = list(
            self.db.scalars(
                select(Transaction)
                .where(Transaction.merchant_id == self.merchant_id)
                .order_by(sa.desc(Transaction.created_at), sa.desc(Transaction.id))
                .limit(limit)
            ).all()
        )
        alerts = list(
            self.db.scalars(
                select(Alert)
                .where(Alert.merchant_id == self.merchant_id)
                .order_by(sa.desc(Alert.created_at), sa.desc(Alert.id))
                .limit(limit)
            ).all()
        )
        return DashboardActivityOut(
            recent_transactions=[TransactionOut.model_validate(item) for item in transactions],
            insights=self.insights(period_days, range_key),
            alerts=[AlertOut.model_validate(item) for item in alerts],
            generated_at=utcnow(),
        )

    def metrics(self, period_days: int = 365, range_key: str | None = None) -> FinancialMetricsOut:
        end = utcnow()
        start = _range_start(range_key, period_days, end)

        refund_rows = list(
            self.db.execute(
                select(
                    sa.func.count(Refund.id),
                    sa.func.count(Refund.id).filter(Refund.refund_status == RefundStatus.PROCESSED),
                    sa.func.count(Refund.id).filter(Refund.refund_status == RefundStatus.PENDING),
                    sa.func.count(Refund.id).filter(Refund.refund_status == RefundStatus.FAILED),
                    sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0),
                ).where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.initiated_at >= start,
                    Refund.initiated_at <= end,
                )
            ).one()
        )

        invoice_rows = list(
            self.db.execute(
                select(
                    sa.func.count(Invoice.id),
                    sa.func.count(Invoice.id).filter(Invoice.invoice_status == InvoiceStatus.PAID),
                    sa.func.count(Invoice.id).filter(Invoice.invoice_status != InvoiceStatus.PAID),
                    sa.func.coalesce(sa.func.sum(Invoice.total_amount_paise), 0),
                    sa.func.coalesce(sa.func.sum(Invoice.tax_amount_paise), 0),
                ).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.issued_at >= start,
                    Invoice.issued_at <= end,
                )
            ).one()
        )

        alert_rows = list(
            self.db.execute(
                select(
                    sa.func.count(Alert.id),
                    sa.func.count(Alert.id).filter(Alert.alert_status == AlertStatus.OPEN),
                    sa.func.count(Alert.id).filter(Alert.alert_status == AlertStatus.MONITORING),
                    sa.func.count(Alert.id).filter(Alert.alert_status == AlertStatus.RESOLVED),
                ).where(
                    Alert.merchant_id == self.merchant_id,
                    Alert.created_at >= start,
                    Alert.created_at <= end,
                )
            ).one()
        )

        document_rows = list(
            self.db.execute(
                select(
                    sa.func.count(Document.id),
                    sa.func.count(Document.id).filter(
                        Document.processing_status == DocumentProcessingStatus.PROCESSED
                    ),
                ).where(
                    Document.merchant_id == self.merchant_id,
                    Document.uploaded_at >= start,
                    Document.uploaded_at <= end,
                )
            ).one()
        )

        tax_record_count = int(
            self.db.scalar(
                select(sa.func.count(TaxRecord.id)).where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.created_at >= start,
                    TaxRecord.created_at <= end,
                )
            )
            or 0
        )

        return FinancialMetricsOut(
            period_start=start,
            period_end=end,
            refund_count=int(refund_rows[0] or 0),
            processed_refund_count=int(refund_rows[1] or 0),
            pending_refund_count=int(refund_rows[2] or 0),
            failed_refund_count=int(refund_rows[3] or 0),
            refunded_paise=int(refund_rows[4] or 0),
            invoice_count=int(invoice_rows[0] or 0),
            paid_invoice_count=int(invoice_rows[1] or 0),
            outstanding_invoice_count=int(invoice_rows[2] or 0),
            billed_paise=int(invoice_rows[3] or 0),
            invoice_tax_paise=int(invoice_rows[4] or 0),
            alert_count=int(alert_rows[0] or 0),
            open_alert_count=int(alert_rows[1] or 0),
            monitoring_alert_count=int(alert_rows[2] or 0),
            resolved_alert_count=int(alert_rows[3] or 0),
            document_count=int(document_rows[0] or 0),
            processed_document_count=int(document_rows[1] or 0),
            tax_record_count=tax_record_count,
            generated_at=end,
        )

    def tax_summary(self, period: str) -> TaxSummaryOut:
        rows = list(
            self.db.execute(
                select(TaxRecord.reference_type, sa.func.coalesce(sa.func.sum(TaxRecord.total_tax_paise), 0))
                .where(TaxRecord.merchant_id == self.merchant_id, TaxRecord.tax_period == period)
                .group_by(TaxRecord.reference_type)
            ).all()
        )
        values = {reference: int(amount or 0) for reference, amount in rows}
        count = int(
            self.db.scalar(
                select(sa.func.count(TaxRecord.id)).where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.tax_period == period,
                )
            )
            or 0
        )
        processing = values.get(TaxReferenceType.PAYMENT_PROCESSING_FEE, 0)
        sales = values.get(TaxReferenceType.MERCHANT_SALE, 0)
        invoice = values.get(TaxReferenceType.INVOICE, 0)
        return TaxSummaryOut(
            period=period,
            processing_fee_gst_paise=processing,
            sales_gst_paise=sales,
            invoice_gst_paise=invoice,
            total_tax_paise=processing + sales + invoice,
            record_count=count,
            generated_at=utcnow(),
        )


class SimulationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def status(self) -> SimulationStatusOut:
        state = self.db.scalar(
            select(SimulationState).where(SimulationState.merchant_id == tenant_context.get_merchant_id())
        )
        if state is None:
            return SimulationStatusOut(
                status=SimulationStateStatus.STOPPED,
                speed=1,
                interval_ms=1000,
                total_events_generated=0,
                last_event_at=None,
                supported_event_types=(
                    "payment.captured",
                    "payment.pending",
                    "payment.failed",
                    "refund.processed",
                    "settlement.completed",
                    "adjustment.created",
                    "anomaly.detected",
                ),
            )
        return SimulationStatusOut(
            status=state.simulation_status,
            speed=state.speed_multiplier,
            interval_ms=state.event_interval_ms,
            total_events_generated=state.total_events_generated,
            last_event_at=state.last_event_at,
            supported_event_types=(
                "payment.captured",
                "payment.pending",
                "payment.failed",
                "refund.processed",
                "settlement.completed",
                "adjustment.created",
                "anomaly.detected",
            ),
        )
