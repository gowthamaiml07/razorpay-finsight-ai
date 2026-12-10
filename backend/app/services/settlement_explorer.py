from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta, timezone
from typing import Any, Literal
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import Response
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    AlertType,
    RefundStatus,
    SettlementStatus,
    TaxReferenceType,
)
from app.core.errors import APIError
from app.models import (
    Alert,
    EventOutbox,
    FinancialEvent,
    Merchant,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxRecord,
    Transaction,
)
from app.schemas.financial import MetricComparisonOut, Page, SettlementOut
from app.schemas.settlement_explorer import (
    NestedQuery,
    SettlementAdjustmentRowOut,
    SettlementBreakdownBucketOut,
    SettlementBreakdownOut,
    SettlementCauseOut,
    SettlementDetailOut,
    SettlementDiscrepancyOut,
    SettlementEvidenceOut,
    SettlementExplorerMetricsOut,
    SettlementExplorerQuery,
    SettlementExplorerRowOut,
    SettlementExplorerSummaryOut,
    SettlementFeeTaxTotalsOut,
    SettlementRangeOut,
    SettlementRefundRowOut,
    SettlementTimelineEntryOut,
    SettlementTransactionRowOut,
    SettlementTrendOut,
    SettlementTrendPointOut,
)
from app.services.dashboard import change_bps, safe_bps
from app.services.financial import SettlementService, not_found, utcnow

IST = ZoneInfo("Asia/Kolkata")
MAX_EXPORT_ROWS = 5000
MAX_RANGE_SPAN = timedelta(days=366)
MAX_TREND_POINTS = 400
CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
RECONCILIATION_STATUSES = (
    "not_eligible",
    "matched",
    "payout_shortfall",
    "payout_excess",
    "insufficient_evidence",
    "requires_review",
)
SETTLEMENT_FIELDS = (
    "id",
    "merchant_id",
    "settlement_reference",
    "gross_amount_paise",
    "refund_amount_paise",
    "fee_amount_paise",
    "gst_amount_paise",
    "adjustment_amount_paise",
    "expected_payout_paise",
    "actual_payout_paise",
    "settlement_status",
    "utr_reference",
    "settlement_date",
    "created_at",
    "updated_at",
    "data_source",
)


@dataclass(frozen=True)
class ExplorerWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: str
    granularity: str | None = None
    timezone: str = "Asia/Kolkata"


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


def _align_bucket(moment: datetime, granularity: str) -> datetime:
    local = moment.astimezone(IST).replace(tzinfo=None)
    if granularity == "day":
        aligned = local.replace(hour=0, minute=0, second=0, microsecond=0)
    elif granularity == "week":
        day = local.date() - timedelta(days=local.weekday())
        aligned = datetime.combine(day, time.min)
    else:
        aligned = datetime(local.year, local.month, 1)
    return aligned.replace(tzinfo=IST).astimezone(timezone.utc)


def _next_bucket(bucket: datetime, granularity: str) -> datetime:
    if granularity == "day":
        return bucket + timedelta(days=1)
    if granularity == "week":
        return bucket + timedelta(days=7)
    local = bucket.astimezone(IST)
    year, month = _shift_month(local.year, local.month, 1)
    return datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)


def _bucket_label(bucket: datetime, granularity: str) -> str:
    local = bucket.astimezone(IST)
    if granularity == "week":
        return f"Week of {local.strftime('%b %d')}"
    if granularity == "month":
        return local.strftime("%b %Y")
    return local.strftime("%b %d")


def _status_value(value: Any) -> str:
    return getattr(value, "value", str(value))


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    text = str(value)
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"} and not CSV_NUMERIC_PATTERN.fullmatch(text):
        return "'" + text
    return text


def _inr(paise: int) -> str:
    amount = int(paise)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
    return cleaned or "export"


class SettlementExplorerService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()

    def resolve_window(self, query: SettlementExplorerQuery) -> ExplorerWindow:
        has_start = query.start_date is not None
        has_end = query.end_date is not None
        now = utcnow()

        if query.range_key == "custom" or (query.range_key is None and (has_start or has_end)):
            if not has_start or not has_end:
                raise APIError(
                    400,
                    "invalid_range",
                    "Custom ranges require both start_date and end_date.",
                    {"range": "custom"},
                )
            assert query.start_date is not None and query.end_date is not None
            start = _normalize_datetime(query.start_date)
            end = _normalize_datetime(query.end_date)
            if start >= end:
                raise APIError(
                    400,
                    "invalid_range",
                    "start_date must be before end_date.",
                    {"start_date": start.isoformat(), "end_date": end.isoformat()},
                )
            if end - start > MAX_RANGE_SPAN:
                raise APIError(
                    400,
                    "invalid_range",
                    "Date range cannot exceed 366 days.",
                    {"span_days": (end - start).days},
                )
            return ExplorerWindow("custom", "Custom range", start, end, query.date_basis)

        if query.range_key is None:
            local_today = _ist_midnight(now)
            return ExplorerWindow(
                "30d",
                "Last 30 days",
                local_today - timedelta(days=29),
                now,
                query.date_basis,
            )

        if has_start or has_end:
            raise APIError(
                400,
                "invalid_range",
                "Named ranges cannot be combined with custom dates.",
                {"range": query.range_key},
            )

        local_today = _ist_midnight(now)
        local = now.astimezone(IST)
        key = query.range_key
        if key == "today":
            start, end, label = local_today, now, "Today"
        elif key == "yesterday":
            start, end, label = local_today - timedelta(days=1), local_today, "Yesterday"
        elif key == "this_month":
            start = datetime(local.year, local.month, 1, tzinfo=IST)
            end, label = now, "This month"
        elif key == "last_month":
            year, month = _shift_month(local.year, local.month, -1)
            start = datetime(year, month, 1, tzinfo=IST)
            end = datetime(local.year, local.month, 1, tzinfo=IST)
            label = "Last month"
        elif key in {"7d", "30d", "90d", "365d"}:
            days = int(key[:-1])
            start, end = local_today - timedelta(days=days - 1), now
            label = f"Last {days} days"
        else:
            raise APIError(400, "invalid_range", "Invalid range.", {"range": key})
        return ExplorerWindow(key, label, start, end, query.date_basis)

    def _settlement_view(self) -> sa.Select[Any]:
        item_agg = (
            select(
                SettlementItem.settlement_id.label("settlement_id"),
                func.count(SettlementItem.id).label("item_count"),
                func.count(func.distinct(SettlementItem.transaction_id)).label("distinct_transaction_count"),
                func.coalesce(func.sum(SettlementItem.amount_paise), 0).label("item_gross_paise"),
                func.coalesce(func.sum(SettlementItem.refund_paise), 0).label("item_refunds_paise"),
                func.coalesce(func.sum(SettlementItem.fee_paise), 0).label("item_fees_paise"),
                func.coalesce(func.sum(SettlementItem.gst_paise), 0).label("item_gst_paise"),
                func.coalesce(func.sum(SettlementItem.net_amount_paise), 0).label("item_net_paise"),
            )
            .where(SettlementItem.merchant_id == self.merchant_id)
            .group_by(SettlementItem.settlement_id)
            .subquery("settlement_item_agg")
        )
        adjustment_agg = (
            select(
                SettlementAdjustment.settlement_id.label("settlement_id"),
                func.count(SettlementAdjustment.id).label("adjustment_count"),
                func.coalesce(func.sum(SettlementAdjustment.signed_amount_paise), 0).label("recorded_adjustments_paise"),
            )
            .where(SettlementAdjustment.merchant_id == self.merchant_id)
            .group_by(SettlementAdjustment.settlement_id)
            .subquery("settlement_adjustment_agg")
        )

        item_count = func.coalesce(item_agg.c.item_count, 0)
        item_gross = func.coalesce(item_agg.c.item_gross_paise, 0)
        item_refunds = func.coalesce(item_agg.c.item_refunds_paise, 0)
        item_fees = func.coalesce(item_agg.c.item_fees_paise, 0)
        item_gst = func.coalesce(item_agg.c.item_gst_paise, 0)
        item_net = func.coalesce(item_agg.c.item_net_paise, 0)
        distinct_transactions = func.coalesce(item_agg.c.distinct_transaction_count, 0)
        recorded_adjustments = func.coalesce(adjustment_agg.c.recorded_adjustments_paise, 0)
        adjustment_count = func.coalesce(adjustment_agg.c.adjustment_count, 0)
        item_derived = item_gross - item_refunds - item_fees - item_gst + recorded_adjustments
        variance = item_derived - Settlement.expected_payout_paise
        evidence_complete = sa.and_(item_count > 0, variance == 0)
        discrepancy = Settlement.actual_payout_paise - Settlement.expected_payout_paise
        proxy_seconds = func.extract("epoch", Settlement.updated_at - Settlement.created_at)
        proxy_minutes = func.cast(func.floor(proxy_seconds / 60), sa.BigInteger)
        completion_proxy = case(
            (
                Settlement.settlement_status == SettlementStatus.COMPLETED,
                func.greatest(proxy_minutes, 0),
            ),
            else_=None,
        ).label("completion_proxy_minutes")
        reconciliation_status = case(
            (Settlement.settlement_status != SettlementStatus.COMPLETED, "not_eligible"),
            (item_count == 0, "insufficient_evidence"),
            (sa.not_(evidence_complete), "requires_review"),
            (discrepancy < 0, "payout_shortfall"),
            (discrepancy > 0, "payout_excess"),
            else_="matched",
        ).label("reconciliation_status")

        columns = [
            Settlement.id.label("id"),
            Settlement.merchant_id.label("merchant_id"),
            Settlement.settlement_reference.label("settlement_reference"),
            Settlement.gross_amount_paise.label("gross_amount_paise"),
            Settlement.refund_amount_paise.label("refund_amount_paise"),
            Settlement.fee_amount_paise.label("fee_amount_paise"),
            Settlement.gst_amount_paise.label("gst_amount_paise"),
            Settlement.adjustment_amount_paise.label("adjustment_amount_paise"),
            Settlement.expected_payout_paise.label("expected_payout_paise"),
            Settlement.actual_payout_paise.label("actual_payout_paise"),
            Settlement.settlement_status.label("settlement_status"),
            Settlement.utr_reference.label("utr_reference"),
            Settlement.settlement_date.label("settlement_date"),
            Settlement.created_at.label("created_at"),
            Settlement.updated_at.label("updated_at"),
            Settlement.updated_at.label("completed_at"),
            Settlement.data_source.label("data_source"),
            discrepancy.label("discrepancy_paise"),
            func.abs(discrepancy).label("absolute_discrepancy_paise"),
            item_count.label("transaction_count"),
            distinct_transactions.label("distinct_transaction_count"),
            item_gross.label("item_gross_paise"),
            item_refunds.label("item_refunds_paise"),
            item_fees.label("item_fees_paise"),
            item_gst.label("item_gst_paise"),
            item_net.label("item_net_paise"),
            recorded_adjustments.label("recorded_adjustments_paise"),
            adjustment_count.label("adjustment_count"),
            variance.label("allocation_variance_paise"),
            item_derived.label("item_derived_paise"),
            evidence_complete.label("evidence_complete"),
            reconciliation_status,
            completion_proxy,
        ]
        return (
            select(*columns)
            .select_from(
                sa.outerjoin(Settlement, item_agg, item_agg.c.settlement_id == Settlement.id).outerjoin(
                    adjustment_agg, adjustment_agg.c.settlement_id == Settlement.id
                )
            )
            .where(Settlement.merchant_id == self.merchant_id)
        )

    def _filtered_view(
        self,
        query: SettlementExplorerQuery,
        window: ExplorerWindow,
        *,
        page: int | None = None,
        page_size: int | None = None,
    ) -> tuple[list[Any], int]:
        view = self._settlement_view().subquery("settlement_explorer_view")
        columns = view.c
        stmt = select(view)
        date_column = getattr(columns, window.date_basis)
        stmt = stmt.where(date_column >= window.start, date_column < window.end)

        if query.status != "all":
            stmt = stmt.where(columns.settlement_status == SettlementStatus(query.status))
        if query.search:
            escaped = query.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                sa.or_(
                    columns.settlement_reference.ilike(pattern, escape="\\"),
                    columns.utr_reference.ilike(pattern, escape="\\"),
                    columns.id.ilike(pattern, escape="\\"),
                )
            )
        if query.min_amount_paise is not None:
            stmt = stmt.where(columns.expected_payout_paise >= query.min_amount_paise)
        if query.max_amount_paise is not None:
            stmt = stmt.where(columns.expected_payout_paise <= query.max_amount_paise)
        if query.reconciliation_status != "all":
            stmt = stmt.where(columns.reconciliation_status == query.reconciliation_status)
        if query.discrepancy == "none":
            stmt = stmt.where(columns.reconciliation_status == "matched")
        elif query.discrepancy == "shortfall":
            stmt = stmt.where(columns.reconciliation_status == "payout_shortfall")
        elif query.discrepancy == "excess":
            stmt = stmt.where(columns.reconciliation_status == "payout_excess")
        if query.scheduled_status != "all":
            upcoming = sa.and_(
                columns.settlement_status.in_((SettlementStatus.PENDING, SettlementStatus.PROCESSING)),
                columns.settlement_date > utcnow(),
            )
            if query.scheduled_status == "upcoming":
                stmt = stmt.where(upcoming)
            else:
                stmt = stmt.where(sa.not_(upcoming))

        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        if page is not None and page_size is not None:
            direction = sa.asc if query.sort_order == "asc" else sa.desc
            stmt = stmt.order_by(direction(columns[query.sort_by]), sa.asc(columns.id))
            stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        return list(self.db.execute(stmt).all()), total

    def _is_upcoming(self, record: dict[str, Any], now: datetime) -> bool:
        return (
            record["settlement_status"] in {SettlementStatus.PENDING, SettlementStatus.PROCESSING}
            and record["settlement_date"] > now
        )

    def _row_to_record(self, row: Any, now: datetime | None = None) -> dict[str, Any]:
        values = row._mapping
        moment = now or utcnow()
        record = {field: values[field] for field in SETTLEMENT_FIELDS}
        record["completed_at"] = values["completed_at"]
        record["difference_paise"] = int(values["discrepancy_paise"])
        record["reconciliation_status"] = str(values["reconciliation_status"])
        record["discrepancy_paise"] = int(values["discrepancy_paise"])
        record["absolute_discrepancy_paise"] = int(values["absolute_discrepancy_paise"])
        record["evidence_complete"] = bool(values["evidence_complete"])
        record["transaction_count"] = int(values["transaction_count"])
        record["distinct_transaction_count"] = int(values["distinct_transaction_count"])
        record["item_gross_paise"] = int(values["item_gross_paise"])
        record["item_refunds_paise"] = int(values["item_refunds_paise"])
        record["item_fees_paise"] = int(values["item_fees_paise"])
        record["item_gst_paise"] = int(values["item_gst_paise"])
        record["item_net_paise"] = int(values["item_net_paise"])
        record["recorded_adjustments_paise"] = int(values["recorded_adjustments_paise"])
        record["adjustment_count"] = int(values["adjustment_count"])
        record["allocation_variance_paise"] = int(values["allocation_variance_paise"])
        record["item_derived_paise"] = int(values["item_derived_paise"])
        proxy = values["completion_proxy_minutes"]
        record["completion_proxy_minutes"] = None if proxy is None else int(proxy)
        record["scheduled_status"] = "upcoming" if self._is_upcoming(record, moment) else "not_upcoming"
        return record

    def _explorer_row(self, record: dict[str, Any]) -> SettlementExplorerRowOut:
        return SettlementExplorerRowOut.model_validate(record)

    def _settlement_row(self, settlement_id: str) -> Any:
        view = self._settlement_view().subquery("settlement_explorer_view")
        row = self.db.execute(select(view).where(view.c.id == settlement_id)).first()
        if row is None:
            raise not_found("Settlement", settlement_id)
        return row

    def _require_settlement(self, settlement_id: str) -> Settlement:
        return SettlementService(self.db).get(settlement_id)

    def _outstanding(self, status: SettlementStatus) -> int:
        value = self.db.scalar(
            select(func.coalesce(func.sum(Settlement.expected_payout_paise), 0)).where(
                Settlement.merchant_id == self.merchant_id,
                Settlement.settlement_status == status,
            )
        )
        return int(value or 0)

    def _next_settlement_at(self) -> datetime | None:
        return self.db.scalar(
            select(Settlement.settlement_date)
            .where(
                Settlement.merchant_id == self.merchant_id,
                Settlement.settlement_status.in_((SettlementStatus.PENDING, SettlementStatus.PROCESSING)),
                Settlement.settlement_date > utcnow(),
            )
            .order_by(sa.asc(Settlement.settlement_date))
            .limit(1)
        )

    def _kpi(
        self,
        key: str,
        label: str,
        value: int,
        previous_value: int,
        caption: str,
    ) -> MetricComparisonOut:
        return MetricComparisonOut(
            key=key,
            label=label,
            value=int(value),
            previous_value=int(previous_value),
            change_bps=change_bps(int(value), int(previous_value), "paise"),
            unit="paise",
            caption=caption,
        )

    def _breakdown_bucket(
        self,
        key: str,
        label: str,
        count: int,
        amount_paise: int,
        denominator: int,
    ) -> SettlementBreakdownBucketOut:
        return SettlementBreakdownBucketOut(
            key=key,
            label=label,
            count=int(count),
            amount_paise=int(amount_paise),
            percentage_bps=safe_bps(count, denominator),
        )

    def summary(self, query: SettlementExplorerQuery) -> SettlementExplorerSummaryOut:
        window = self.resolve_window(query)
        rows, _ = self._filtered_view(query, window)
        previous_window = replace(
            window,
            key="previous",
            label="Previous period",
            start=window.start - (window.end - window.start),
            end=window.start,
        )
        previous_rows, _ = self._filtered_view(query, previous_window)
        now = utcnow()
        records = [self._row_to_record(row, now) for row in rows]
        previous_records = [self._row_to_record(row, window.start) for row in previous_rows]

        completed = [item for item in records if item["settlement_status"] == SettlementStatus.COMPLETED]
        previous_completed = [
            item for item in previous_records if item["settlement_status"] == SettlementStatus.COMPLETED
        ]
        total_settled = sum(item["actual_payout_paise"] for item in completed)
        previous_total_settled = sum(item["actual_payout_paise"] for item in previous_completed)
        absolute_discrepancy = sum(item["absolute_discrepancy_paise"] for item in completed)
        previous_absolute_discrepancy = sum(
            item["absolute_discrepancy_paise"] for item in previous_completed
        )
        pending_outstanding = self._outstanding(SettlementStatus.PENDING)
        processing_outstanding = self._outstanding(SettlementStatus.PROCESSING)
        failed_outstanding = self._outstanding(SettlementStatus.FAILED)
        next_settlement = self._next_settlement_at()

        settlement_count = len(records)
        status_breakdown = []
        for status in SettlementStatus:
            matching = [item for item in records if item["settlement_status"] == status]
            status_breakdown.append(
                self._breakdown_bucket(
                    status.value,
                    status.value.title(),
                    len(matching),
                    sum(item["expected_payout_paise"] for item in matching),
                    settlement_count,
                )
            )
        reconciliation_breakdown = []
        for status in RECONCILIATION_STATUSES:
            matching = [item for item in records if item["reconciliation_status"] == status]
            reconciliation_breakdown.append(
                self._breakdown_bucket(
                    status,
                    status.replace("_", " ").title(),
                    len(matching),
                    sum(item["expected_payout_paise"] for item in matching),
                    settlement_count,
                )
            )

        metrics = SettlementExplorerMetricsOut(
            settlement_count=settlement_count,
            completed_count=sum(
                1 for item in records if item["settlement_status"] == SettlementStatus.COMPLETED
            ),
            pending_count=sum(1 for item in records if item["settlement_status"] == SettlementStatus.PENDING),
            processing_count=sum(
                1 for item in records if item["settlement_status"] == SettlementStatus.PROCESSING
            ),
            failed_count=sum(1 for item in records if item["settlement_status"] == SettlementStatus.FAILED),
            completion_rate_bps=safe_bps(
                sum(1 for item in records if item["settlement_status"] == SettlementStatus.COMPLETED),
                settlement_count,
            ),
            expected_payout_paise=sum(item["expected_payout_paise"] for item in records),
            actual_payout_paise=sum(item["actual_payout_paise"] for item in records),
            gross_amount_paise=sum(item["gross_amount_paise"] for item in records),
            processing_fees_paise=sum(item["fee_amount_paise"] for item in records),
            processing_gst_paise=sum(item["gst_amount_paise"] for item in records),
            refund_deductions_paise=sum(item["refund_amount_paise"] for item in records),
            signed_adjustments_paise=sum(item["adjustment_amount_paise"] for item in records),
            net_discrepancy_paise=sum(item["discrepancy_paise"] for item in completed),
            absolute_discrepancy_paise=absolute_discrepancy,
            next_settlement_at=next_settlement,
            outstanding_pending_paise=pending_outstanding,
            outstanding_processing_paise=processing_outstanding,
            outstanding_failed_paise=failed_outstanding,
        )
        kpis = {
            "total_settled_amount": self._kpi(
                "total_settled_amount",
                "Total settled",
                total_settled,
                previous_total_settled,
                "Recorded completed payouts in the selected range",
            ),
            "pending_settlement_amount": self._kpi(
                "pending_settlement_amount",
                "Pending settlements",
                pending_outstanding,
                pending_outstanding,
                "Current all-time expected payout for pending settlements",
            ),
            "processing_payout_amount": self._kpi(
                "processing_payout_amount",
                "Processing payouts",
                processing_outstanding,
                processing_outstanding,
                "Current all-time expected payout for processing settlements",
            ),
            "payout_discrepancy_amount": self._kpi(
                "payout_discrepancy_amount",
                "Payout discrepancy",
                absolute_discrepancy,
                previous_absolute_discrepancy,
                "Sum of absolute completed payout differences in the selected range",
            ),
        }
        return SettlementExplorerSummaryOut(
            selected_range=SettlementRangeOut(
                key=window.key,
                label=window.label,
                start=window.start,
                end=window.end,
                date_basis=window.date_basis,
                granularity=None,
                timezone=window.timezone,
            ),
            kpis=kpis,
            metrics=metrics,
            status_breakdown=status_breakdown,
            reconciliation_breakdown=reconciliation_breakdown,
            generated_at=utcnow(),
        )

    def trends(self, query: SettlementExplorerQuery) -> SettlementTrendOut:
        window = replace(self.resolve_window(query), granularity=query.granularity)
        rows, _ = self._filtered_view(query, window)
        records = [self._row_to_record(row) for row in rows]
        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, query.granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, query.granularity)
        if not buckets:
            buckets = [_align_bucket(window.start, query.granularity)]
        grouped: dict[datetime, list[dict[str, Any]]] = {bucket: [] for bucket in buckets}
        for record in records:
            moment = record[window.date_basis]
            bucket = _align_bucket(moment, query.granularity)
            if bucket in grouped:
                grouped[bucket].append(record)

        points: list[SettlementTrendPointOut] = []
        for bucket in buckets:
            items = grouped[bucket]
            completed = [
                item for item in items if item["settlement_status"] == SettlementStatus.COMPLETED
            ]
            proxy_values = [
                item["completion_proxy_minutes"]
                for item in completed
                if item["completion_proxy_minutes"] is not None
            ]
            points.append(
                SettlementTrendPointOut(
                    label=_bucket_label(bucket, query.granularity),
                    start=bucket,
                    expected_payout_paise=sum(item["expected_payout_paise"] for item in items),
                    actual_payout_paise=sum(item["actual_payout_paise"] for item in items),
                    settlement_count=len(items),
                    completed_count=len(completed),
                    discrepancy_count=sum(1 for item in completed if item["discrepancy_paise"] != 0),
                    absolute_discrepancy_paise=sum(
                        item["absolute_discrepancy_paise"] for item in completed
                    ),
                    processing_fees_paise=sum(item["fee_amount_paise"] for item in items),
                    processing_gst_paise=sum(item["gst_amount_paise"] for item in items),
                    average_completion_proxy_minutes=(
                        sum(proxy_values) // len(proxy_values) if proxy_values else 0
                    ),
                )
            )

        status_distribution = []
        for status in SettlementStatus:
            matching = [item for item in records if item["settlement_status"] == status]
            status_distribution.append(
                self._breakdown_bucket(
                    status.value,
                    status.value.title(),
                    len(matching),
                    sum(item["expected_payout_paise"] for item in matching),
                    len(records),
                )
            )
        reconciliation_distribution = []
        for status in RECONCILIATION_STATUSES:
            matching = [item for item in records if item["reconciliation_status"] == status]
            reconciliation_distribution.append(
                self._breakdown_bucket(
                    status,
                    status.replace("_", " ").title(),
                    len(matching),
                    sum(item["expected_payout_paise"] for item in matching),
                    len(records),
                )
            )
        return SettlementTrendOut(
            selected_range=SettlementRangeOut(
                key=window.key,
                label=window.label,
                start=window.start,
                end=window.end,
                date_basis=window.date_basis,
                granularity=query.granularity,
                timezone=window.timezone,
            ),
            granularity=query.granularity,
            points=points,
            status_distribution=status_distribution,
            reconciliation_distribution=reconciliation_distribution,
            fee_tax_totals=SettlementFeeTaxTotalsOut(
                processing_fees_paise=sum(item["fee_amount_paise"] for item in records),
                processing_gst_paise=sum(item["gst_amount_paise"] for item in records),
                refund_deductions_paise=sum(item["refund_amount_paise"] for item in records),
                signed_adjustments_paise=sum(item["adjustment_amount_paise"] for item in records),
                absolute_discrepancy_paise=sum(
                    item["absolute_discrepancy_paise"]
                    for item in records
                    if item["settlement_status"] == SettlementStatus.COMPLETED
                ),
            ),
            generated_at=utcnow(),
        )

    def explorer(self, query: SettlementExplorerQuery) -> Page[SettlementExplorerRowOut]:
        window = self.resolve_window(query)
        rows, total = self._filtered_view(query, window, page=query.page, page_size=query.page_size)
        now = utcnow()
        items = [self._explorer_row(self._row_to_record(row, now)) for row in rows]
        return Page[SettlementExplorerRowOut](
            items=items,
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def breakdown(self, settlement_id: str) -> SettlementBreakdownOut:
        record = self._row_to_record(self._settlement_row(settlement_id))
        return SettlementBreakdownOut(
            gross_captured_paise=record["gross_amount_paise"],
            refund_deductions_paise=record["refund_amount_paise"],
            processing_fees_paise=record["fee_amount_paise"],
            processing_gst_paise=record["gst_amount_paise"],
            signed_adjustments_paise=record["recorded_adjustments_paise"],
            expected_payout_paise=record["expected_payout_paise"],
            actual_payout_paise=record["actual_payout_paise"],
            discrepancy_paise=record["discrepancy_paise"],
            absolute_discrepancy_paise=record["absolute_discrepancy_paise"],
            evidence_complete=record["evidence_complete"],
            item_count=record["transaction_count"],
            item_gross_paise=record["item_gross_paise"],
            item_refunds_paise=record["item_refunds_paise"],
            item_fees_paise=record["item_fees_paise"],
            item_gst_paise=record["item_gst_paise"],
            item_net_paise=record["item_net_paise"],
            allocation_variance_paise=record["allocation_variance_paise"],
        )

    def _cohort_transaction_ids(self, settlement_id: str) -> list[str]:
        self._require_settlement(settlement_id)
        rows = self.db.execute(
            select(SettlementItem.transaction_id)
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id == settlement_id,
            )
            .order_by(sa.asc(SettlementItem.id))
        ).all()
        return [str(row[0]) for row in rows]

    def detail(self, settlement_id: str) -> SettlementDetailOut:
        settlement = self._require_settlement(settlement_id)
        record = self._row_to_record(self._settlement_row(settlement_id))
        transaction_ids = self._cohort_transaction_ids(settlement_id)
        refund_count = 0
        if transaction_ids:
            refund_count = int(
                self.db.scalar(
                    select(func.count(Refund.id)).where(
                        Refund.merchant_id == self.merchant_id,
                        Refund.transaction_id.in_(transaction_ids),
                    )
                )
                or 0
            )
        adjustment_count = int(
            self.db.scalar(
                select(func.count(SettlementAdjustment.id)).where(
                    SettlementAdjustment.merchant_id == self.merchant_id,
                    SettlementAdjustment.settlement_id == settlement_id,
                )
            )
            or 0
        )
        timeline = self.timeline(settlement_id)
        evidence = self.evidence(settlement_id)
        return SettlementDetailOut(
            settlement=self._explorer_row(record),
            breakdown=self.breakdown(settlement_id),
            reconciliation_status=record["reconciliation_status"],
            transaction_count=record["transaction_count"],
            refund_count=refund_count,
            adjustment_count=adjustment_count,
            evidence_count=len(evidence),
            timeline_count=len(timeline),
            generated_at=utcnow(),
        )

    def transactions(
        self,
        settlement_id: str,
        query: NestedQuery,
    ) -> Page[SettlementTransactionRowOut]:
        self._require_settlement(settlement_id)
        net_contribution = (
            SettlementItem.amount_paise
            - SettlementItem.fee_paise
            - SettlementItem.gst_paise
            - SettlementItem.refund_paise
        )
        sort_columns: dict[str, Any] = {
            "id": SettlementItem.id,
            "transaction_id": SettlementItem.transaction_id,
            "payment_id": Transaction.payment_id,
            "order_id": Transaction.order_id,
            "captured_at": Transaction.captured_at,
            "transaction_amount_paise": Transaction.amount_paise,
            "allocated_amount_paise": SettlementItem.amount_paise,
            "fee_paise": SettlementItem.fee_paise,
            "gst_paise": SettlementItem.gst_paise,
            "refund_deduction_paise": SettlementItem.refund_paise,
            "net_contribution_paise": net_contribution,
            "created_at": SettlementItem.created_at,
        }
        if query.sort_by not in sort_columns:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": query.sort_by, "allowed": sorted(sort_columns)},
            )
        base = (
            select(
                SettlementItem.id.label("id"),
                SettlementItem.transaction_id.label("transaction_id"),
                Transaction.payment_id.label("payment_id"),
                Transaction.order_id.label("order_id"),
                Transaction.payment_method.label("payment_method"),
                Transaction.payment_status.label("payment_status"),
                Transaction.captured_at.label("captured_at"),
                Transaction.amount_paise.label("transaction_amount_paise"),
                SettlementItem.amount_paise.label("allocated_amount_paise"),
                SettlementItem.fee_paise.label("fee_paise"),
                SettlementItem.gst_paise.label("gst_paise"),
                SettlementItem.refund_paise.label("refund_deduction_paise"),
                net_contribution.label("net_contribution_paise"),
                SettlementItem.created_at.label("created_at"),
            )
            .join(
                Transaction,
                sa.and_(
                    Transaction.id == SettlementItem.transaction_id,
                    Transaction.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id == settlement_id,
            )
        )
        if query.search:
            escaped = query.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            base = base.where(
                sa.or_(
                    SettlementItem.id.ilike(pattern, escape="\\"),
                    SettlementItem.transaction_id.ilike(pattern, escape="\\"),
                    Transaction.payment_id.ilike(pattern, escape="\\"),
                    Transaction.order_id.ilike(pattern, escape="\\"),
                )
            )
        total = int(self.db.scalar(select(func.count()).select_from(base.subquery())) or 0)
        direction = sa.asc if query.sort_order == "asc" else sa.desc
        rows = self.db.execute(
            base.order_by(direction(sort_columns[query.sort_by]), sa.asc(SettlementItem.id))
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        ).all()
        items: list[SettlementTransactionRowOut] = []
        for row in rows:
            values = row._mapping
            record = {key: values[key] for key in values.keys()}
            allocated = int(values["allocated_amount_paise"])
            transaction_amount = int(values["transaction_amount_paise"])
            record["allocation_share_bps"] = safe_bps(allocated, transaction_amount)
            items.append(SettlementTransactionRowOut.model_validate(record))
        return Page[SettlementTransactionRowOut](
            items=items,
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def _refund_records(self, settlement_id: str) -> list[dict[str, Any]]:
        settlement = self._require_settlement(settlement_id)
        item_rows = self.db.execute(
            select(
                SettlementItem.id.label("id"),
                SettlementItem.transaction_id.label("transaction_id"),
                SettlementItem.refund_paise.label("refund_paise"),
                SettlementItem.created_at.label("created_at"),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id == settlement_id,
            )
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).all()
        transaction_ids = [str(row.transaction_id) for row in item_rows]
        if not transaction_ids:
            return []
        refund_rows = self.db.execute(
            select(Refund, Transaction.payment_id.label("payment_id"))
            .join(
                Transaction,
                sa.and_(
                    Transaction.id == Refund.transaction_id,
                    Transaction.merchant_id == Refund.merchant_id,
                ),
            )
            .where(
                Refund.merchant_id == self.merchant_id,
                Refund.transaction_id.in_(transaction_ids),
            )
        ).all()
        other_rows = self.db.execute(
            select(
                SettlementItem.transaction_id.label("transaction_id"),
                func.coalesce(func.sum(SettlementItem.refund_paise), 0).label("allocated_paise"),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id != settlement_id,
                SettlementItem.transaction_id.in_(transaction_ids),
            )
            .group_by(SettlementItem.transaction_id)
        ).all()
        other_allocation = {str(row.transaction_id): int(row.allocated_paise) for row in other_rows}
        by_transaction: dict[str, list[Refund]] = {}
        for refund, _ in refund_rows:
            by_transaction.setdefault(refund.transaction_id, []).append(refund)

        cutoff = settlement.updated_at
        attribution: dict[str, int] = {}
        for item in item_rows:
            remaining = int(item.refund_paise)
            candidates = sorted(
                (
                    refund
                    for refund in by_transaction.get(str(item.transaction_id), [])
                    if refund.refund_status == RefundStatus.PROCESSED
                    and refund.processed_at is not None
                    and refund.processed_at <= cutoff
                ),
                key=lambda refund: (refund.processed_at, refund.id),
            )
            for refund in candidates:
                if remaining <= 0:
                    break
                allocated = min(int(refund.amount_paise), remaining)
                attribution[refund.id] = attribution.get(refund.id, 0) + allocated
                remaining -= allocated

        records: list[dict[str, Any]] = []
        for refund, payment_id in refund_rows:
            allocated = attribution.get(refund.id, 0)
            if refund.refund_status != RefundStatus.PROCESSED:
                deduction_status = "requires_review" if refund.refund_status == RefundStatus.PENDING else "not_deducted"
            elif refund.processed_at is None or refund.processed_at > cutoff:
                deduction_status = "not_deducted"
            elif allocated >= int(refund.amount_paise) and allocated > 0:
                deduction_status = "deducted_current"
            elif allocated > 0:
                deduction_status = "requires_review"
            elif other_allocation.get(refund.transaction_id, 0) > 0:
                deduction_status = "deducted_other"
            else:
                deduction_status = "not_deducted"
            records.append(
                {
                    "id": refund.id,
                    "merchant_id": refund.merchant_id,
                    "transaction_id": refund.transaction_id,
                    "refund_reference": refund.refund_reference,
                    "amount_paise": int(refund.amount_paise),
                    "refund_status": refund.refund_status,
                    "refund_reason": refund.refund_reason,
                    "initiated_at": refund.initiated_at,
                    "processed_at": refund.processed_at,
                    "created_at": refund.created_at,
                    "data_source": refund.data_source,
                    "payment_id": payment_id,
                    "deduction_status": deduction_status,
                    "deducted_amount_paise": allocated,
                    "settlement_reference": settlement.settlement_reference,
                }
            )
        return records

    def refunds(self, settlement_id: str, query: NestedQuery) -> Page[SettlementRefundRowOut]:
        self._require_settlement(settlement_id)
        records = self._refund_records(settlement_id)
        if query.search:
            needle = query.search.casefold()
            records = [
                record
                for record in records
                if any(
                    needle in str(record[field]).casefold()
                    for field in ("refund_reference", "payment_id", "refund_reason", "transaction_id", "id")
                )
            ]
        sort_fields = {
            "id": str,
            "amount_paise": int,
            "initiated_at": lambda value: value,
            "processed_at": lambda value: value,
            "created_at": lambda value: value,
            "deduction_status": str,
            "deducted_amount_paise": int,
        }
        if query.sort_by not in sort_fields:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": query.sort_by, "allowed": sorted(sort_fields)},
            )
        fallback: dict[str, Any] = {
            "id": "\uffff" if query.sort_order == "desc" else "",
            "amount_paise": -(10**18) if query.sort_order == "desc" else 10**18,
            "initiated_at": datetime.min.replace(tzinfo=timezone.utc),
            "processed_at": datetime.min.replace(tzinfo=timezone.utc),
            "created_at": datetime.min.replace(tzinfo=timezone.utc),
            "deduction_status": "\uffff" if query.sort_order == "desc" else "",
            "deducted_amount_paise": -(10**18) if query.sort_order == "desc" else 10**18,
        }
        field = query.sort_by
        records.sort(
            key=lambda record: (
                record[field] is not None,
                record[field] if record[field] is not None else fallback[field],
            ),
            reverse=query.sort_order == "desc",
        )
        total = len(records)
        page_records = records[(query.page - 1) * query.page_size : query.page * query.page_size]
        return Page[SettlementRefundRowOut](
            items=[SettlementRefundRowOut.model_validate(record) for record in page_records],
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def adjustments(self, settlement_id: str, query: NestedQuery) -> Page[SettlementAdjustmentRowOut]:
        self._require_settlement(settlement_id)
        sort_columns = {
            "id": SettlementAdjustment.id,
            "adjustment_type": SettlementAdjustment.adjustment_type,
            "signed_amount_paise": SettlementAdjustment.signed_amount_paise,
            "created_at": SettlementAdjustment.created_at,
        }
        if query.sort_by not in sort_columns:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": query.sort_by, "allowed": sorted(sort_columns)},
            )
        stmt = select(SettlementAdjustment).where(
            SettlementAdjustment.merchant_id == self.merchant_id,
            SettlementAdjustment.settlement_id == settlement_id,
        )
        if query.search:
            escaped = query.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                sa.or_(
                    SettlementAdjustment.reason.ilike(pattern, escape="\\"),
                    SettlementAdjustment.reference.ilike(pattern, escape="\\"),
                    SettlementAdjustment.adjustment_type.ilike(pattern, escape="\\"),
                )
            )
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        direction = sa.asc if query.sort_order == "asc" else sa.desc
        rows = self.db.scalars(
            stmt.order_by(direction(sort_columns[query.sort_by]), sa.asc(SettlementAdjustment.id))
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        ).all()
        return Page[SettlementAdjustmentRowOut](
            items=[SettlementAdjustmentRowOut.model_validate(row) for row in rows],
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def timeline(self, settlement_id: str) -> list[SettlementTimelineEntryOut]:
        settlement = self._require_settlement(settlement_id)
        now = utcnow()
        entries: dict[str, dict[str, Any]] = {}

        def add(entry: dict[str, Any]) -> None:
            entries.setdefault(str(entry["id"]), entry)

        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_({settlement.id, settlement.settlement_reference}),
            )
            .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.event_id))
        ).all()
        for event in events:
            add(
                {
                    "id": f"event:{event.event_id}",
                    "event_type": event.event_type,
                    "label": event.event_type,
                    "detail": f"Persisted event payload for {event.entity_id}",
                    "occurred_at": event.occurred_at,
                    "scheduled_for": None,
                    "source": "persisted_event",
                    "entity_id": event.entity_id,
                }
            )

        add(
            {
                "id": f"settlement:{settlement.id}:created",
                "event_type": "settlement.created",
                "label": "Settlement record created",
                "detail": "Recorded at settlement record creation",
                "occurred_at": settlement.created_at,
                "scheduled_for": None,
                "source": "recorded_timestamp",
                "entity_id": settlement.id,
            }
        )
        scheduled_future = (
            settlement.settlement_date > now
            and settlement.settlement_status in {SettlementStatus.PENDING, SettlementStatus.PROCESSING}
        )
        add(
            {
                "id": f"settlement:{settlement.id}:scheduled",
                "event_type": "settlement.scheduled",
                "label": "Scheduled settlement date",
                "detail": "Recorded scheduled settlement date" if not scheduled_future else "Expected future settlement",
                "occurred_at": None if scheduled_future else settlement.settlement_date,
                "scheduled_for": settlement.settlement_date if scheduled_future else None,
                "source": "expected_future" if scheduled_future else "recorded_timestamp",
                "entity_id": settlement.id,
            }
        )

        adjustments = self.db.scalars(
            select(SettlementAdjustment)
            .where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                SettlementAdjustment.settlement_id == settlement.id,
            )
            .order_by(sa.asc(SettlementAdjustment.created_at), sa.asc(SettlementAdjustment.id))
        ).all()
        for adjustment in adjustments:
            add(
                {
                    "id": f"adjustment:{adjustment.id}",
                    "event_type": f"adjustment.{adjustment.adjustment_type.value}",
                    "label": "Adjustment recorded",
                    "detail": adjustment.reason,
                    "occurred_at": adjustment.created_at,
                    "scheduled_for": None,
                    "source": "recorded_timestamp",
                    "entity_id": adjustment.id,
                }
            )

        record = self._row_to_record(self._settlement_row(settlement.id), now)
        if record["settlement_status"] == SettlementStatus.COMPLETED and record["discrepancy_paise"] != 0:
            add(
                {
                    "id": f"settlement:{settlement.id}:discrepancy",
                    "event_type": "settlement.discrepancy_observed",
                    "label": "Discrepancy observed at recorded update",
                    "detail": f"Signed difference {record['discrepancy_paise']} paise",
                    "occurred_at": settlement.updated_at,
                    "scheduled_for": None,
                    "source": "recorded_timestamp",
                    "entity_id": settlement.id,
                }
            )

        alerts = self.db.scalars(
            select(Alert)
            .where(
                Alert.merchant_id == self.merchant_id,
                Alert.entity_id.in_({settlement.id, settlement.settlement_reference}),
            )
            .order_by(sa.asc(Alert.created_at), sa.asc(Alert.id))
        ).all()
        for alert in alerts:
            add(
                {
                    "id": f"alert:{alert.id}",
                    "event_type": f"alert.{alert.alert_type.value}",
                    "label": alert.title,
                    "detail": alert.description,
                    "occurred_at": alert.created_at,
                    "scheduled_for": None,
                    "source": "recorded_timestamp",
                    "entity_id": alert.id,
                }
            )

        ordered = sorted(
            entries.values(),
            key=lambda entry: (
                entry["occurred_at"] or entry["scheduled_for"] or datetime.min.replace(tzinfo=timezone.utc),
                str(entry["id"]),
            ),
        )
        return [SettlementTimelineEntryOut.model_validate(entry) for entry in ordered]

    def evidence(self, settlement_id: str) -> list[SettlementEvidenceOut]:
        settlement = self._require_settlement(settlement_id)
        entries: list[dict[str, Any]] = []

        def add(
            evidence_type: str,
            entity_id: str,
            field: str,
            recorded_value: Any,
            recorded_at: datetime | None,
            source_table_or_api: str,
            navigation_href: str,
        ) -> None:
            entries.append(
                {
                    "evidence_type": evidence_type,
                    "entity_id": entity_id,
                    "field": field,
                    "recorded_value": recorded_value,
                    "recorded_at": recorded_at,
                    "source_table_or_api": source_table_or_api,
                    "navigation_href": navigation_href,
                }
            )

        detail_href = f"/settlements/{settlement.id}/detail"
        settlement_fields = (
            ("settlement_reference", settlement.settlement_reference, settlement.created_at),
            ("settlement_date", settlement.settlement_date, settlement.created_at),
            ("settlement_status", _status_value(settlement.settlement_status), settlement.updated_at),
            ("gross_amount_paise", settlement.gross_amount_paise, settlement.created_at),
            ("refund_amount_paise", settlement.refund_amount_paise, settlement.updated_at),
            ("fee_amount_paise", settlement.fee_amount_paise, settlement.created_at),
            ("gst_amount_paise", settlement.gst_amount_paise, settlement.created_at),
            ("adjustment_amount_paise", settlement.adjustment_amount_paise, settlement.updated_at),
            ("expected_payout_paise", settlement.expected_payout_paise, settlement.updated_at),
            ("actual_payout_paise", settlement.actual_payout_paise, settlement.updated_at),
            ("utr_reference", settlement.utr_reference, settlement.updated_at),
        )
        for field, value, recorded_at in settlement_fields:
            add("settlement", settlement.id, field, value, recorded_at, "settlements", detail_href)

        items = self.db.execute(
            select(SettlementItem, Transaction.payment_id.label("payment_id"))
            .join(
                Transaction,
                sa.and_(
                    Transaction.id == SettlementItem.transaction_id,
                    Transaction.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id == settlement.id,
            )
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).all()
        transaction_ids: list[str] = []
        for item, _ in items:
            transaction_ids.append(item.transaction_id)
            href = f"/settlements/{settlement.id}/transactions"
            for field in ("amount_paise", "fee_paise", "gst_paise", "refund_paise", "net_amount_paise"):
                add(
                    "transaction_allocation",
                    item.id,
                    field,
                    int(getattr(item, field)),
                    item.created_at,
                    "settlement_items",
                    href,
                )

        if transaction_ids:
            refunds = self.db.scalars(
                select(Refund)
                .where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.transaction_id.in_(transaction_ids),
                )
                .order_by(sa.asc(Refund.created_at), sa.asc(Refund.id))
            ).all()
            for refund in refunds:
                href = f"/refunds/{refund.id}"
                add(
                    "refund",
                    refund.id,
                    "refund_reference",
                    refund.refund_reference,
                    refund.created_at,
                    "refunds",
                    href,
                )
                add(
                    "refund",
                    refund.id,
                    "amount_paise",
                    int(refund.amount_paise),
                    refund.created_at,
                    "refunds",
                    href,
                )
                add(
                    "refund",
                    refund.id,
                    "processed_at",
                    refund.processed_at,
                    refund.processed_at or refund.created_at,
                    "refunds",
                    href,
                )
                add(
                    "refund",
                    refund.id,
                    "refund_status",
                    _status_value(refund.refund_status),
                    refund.updated_at if hasattr(refund, "updated_at") else refund.created_at,
                    "refunds",
                    href,
                )

            tax_records = self.db.scalars(
                select(TaxRecord)
                .where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
                    TaxRecord.reference_id.in_(transaction_ids),
                )
                .order_by(sa.asc(TaxRecord.created_at), sa.asc(TaxRecord.id))
            ).all()
            for record in tax_records:
                href = f"/tax/records/{record.id}"
                for field in ("cgst_paise", "sgst_paise", "igst_paise", "total_tax_paise"):
                    add(
                        "fee_tax_record",
                        record.id,
                        field,
                        int(getattr(record, field)),
                        record.created_at,
                        "tax_records",
                        href,
                    )

        adjustments = self.db.scalars(
            select(SettlementAdjustment)
            .where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                SettlementAdjustment.settlement_id == settlement.id,
            )
            .order_by(sa.asc(SettlementAdjustment.created_at), sa.asc(SettlementAdjustment.id))
        ).all()
        for adjustment in adjustments:
            href = f"/settlements/{settlement.id}/adjustments"
            add(
                "adjustment",
                adjustment.id,
                "signed_amount_paise",
                int(adjustment.signed_amount_paise),
                adjustment.created_at,
                "settlement_adjustments",
                href,
            )
            add(
                "adjustment",
                adjustment.id,
                "reason",
                adjustment.reason,
                adjustment.created_at,
                "settlement_adjustments",
                href,
            )
            add(
                "adjustment",
                adjustment.id,
                "reference",
                adjustment.reference,
                adjustment.created_at,
                "settlement_adjustments",
                href,
            )

        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_((settlement.id, settlement.settlement_reference)),
            )
            .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.event_id))
        ).all()
        event_ids = [event.event_id for event in events]
        for event in events:
            add(
                "financial_event",
                event.event_id,
                event.event_type,
                event.payload,
                event.occurred_at,
                "financial_events",
                "/events/recent",
            )
        if event_ids:
            publications = self.db.scalars(
                select(EventOutbox)
                .where(
                    EventOutbox.merchant_id == self.merchant_id,
                    EventOutbox.event_id.in_(event_ids),
                )
                .order_by(sa.asc(EventOutbox.created_at), sa.asc(EventOutbox.id))
            ).all()
            for publication in publications:
                add(
                    "event_publication",
                    publication.event_id,
                    "published_at",
                    publication.published_at,
                    publication.created_at,
                    "event_outbox",
                    "/events/recent",
                )

        entries.sort(
            key=lambda entry: (
                entry["recorded_at"] is None,
                -(entry["recorded_at"].timestamp() if entry["recorded_at"] is not None else 0),
                str(entry["evidence_type"]),
                str(entry["field"]),
                str(entry["entity_id"]),
            )
        )
        return [SettlementEvidenceOut.model_validate(entry) for entry in entries[:100]]

    def discrepancy(self, settlement_id: str) -> SettlementDiscrepancyOut:
        settlement = self._require_settlement(settlement_id)
        record = self._row_to_record(self._settlement_row(settlement_id))
        causes: list[SettlementCauseOut] = []

        def add_cause(rule_id: str, label: str, detail: str, evidence: list[str]) -> None:
            causes.append(
                SettlementCauseOut(rule_id=rule_id, label=label, detail=detail, evidence=evidence)
            )

        item_count = record["transaction_count"]
        variance = record["allocation_variance_paise"]
        if item_count == 0:
            add_cause(
                "missing_transaction_allocation",
                "Missing transaction allocation",
                "No settlement item allocations are recorded.",
                [f"settlement_items.count={item_count}", f"expected_payout_paise={record['expected_payout_paise']}"],
            )
        elif variance != 0:
            add_cause(
                "missing_transaction_allocation",
                "Missing transaction allocation",
                "Recorded item components do not reproduce the expected payout.",
                [
                    f"item_count={item_count}",
                    f"item_derived_paise={record['item_derived_paise']}",
                    f"expected_payout_paise={record['expected_payout_paise']}",
                    f"allocation_variance_paise={variance}",
                ],
            )
        if record["item_refunds_paise"] != record["refund_amount_paise"]:
            add_cause(
                "refund_deduction_difference",
                "Refund deduction difference",
                "Recorded refund deductions differ from item-level refund allocations.",
                [
                    f"settlements.refund_amount_paise={record['refund_amount_paise']}",
                    f"settlement_items.refund_paise={record['item_refunds_paise']}",
                ],
            )
        if record["item_fees_paise"] != record["fee_amount_paise"]:
            add_cause(
                "processing_fee_difference",
                "Processing fee difference",
                "Recorded processing fees differ from item-level fee allocations.",
                [
                    f"settlements.fee_amount_paise={record['fee_amount_paise']}",
                    f"settlement_items.fee_paise={record['item_fees_paise']}",
                ],
            )
        if record["item_gst_paise"] != record["gst_amount_paise"]:
            add_cause(
                "gst_difference",
                "GST difference",
                "Recorded processing GST differs from item-level GST allocations.",
                [
                    f"settlements.gst_amount_paise={record['gst_amount_paise']}",
                    f"settlement_items.gst_paise={record['item_gst_paise']}",
                ],
            )
        if record["recorded_adjustments_paise"] != record["adjustment_amount_paise"]:
            add_cause(
                "signed_adjustment_difference",
                "Signed adjustment difference",
                "Recorded adjustment rows differ from the settlement adjustment total.",
                [
                    f"settlements.adjustment_amount_paise={record['adjustment_amount_paise']}",
                    f"settlement_adjustments.signed_amount_paise={record['recorded_adjustments_paise']}",
                ],
            )
        if settlement.settlement_status == SettlementStatus.COMPLETED and (
            not settlement.utr_reference or (record["actual_payout_paise"] == 0 and record["expected_payout_paise"] > 0)
        ):
            add_cause(
                "missing_payout_evidence",
                "Missing payout evidence",
                "The completed settlement has no persisted bank reference or recorded actual payout.",
                [
                    f"settlements.utr_reference={settlement.utr_reference or 'missing'}",
                    f"settlements.actual_payout_paise={record['actual_payout_paise']}",
                ],
            )
        if record["transaction_count"] != record["distinct_transaction_count"]:
            add_cause(
                "duplicate_allocation",
                "Duplicate allocation",
                "More allocation rows than distinct transactions are recorded.",
                [
                    f"settlement_items.count={record['transaction_count']}",
                    f"settlement_items.distinct_transaction_id={record['distinct_transaction_count']}",
                ],
            )
        record_expected = (
            record["gross_amount_paise"]
            - record["refund_amount_paise"]
            - record["fee_amount_paise"]
            - record["gst_amount_paise"]
            + record["adjustment_amount_paise"]
        )
        item_net_expected = (
            record["item_gross_paise"]
            - record["item_refunds_paise"]
            - record["item_fees_paise"]
            - record["item_gst_paise"]
        )
        if record_expected != record["expected_payout_paise"] or record["item_net_paise"] != item_net_expected:
            add_cause(
                "inconsistent_settlement_totals",
                "Inconsistent settlement totals",
                "Persisted totals do not match their recorded components.",
                [
                    f"component_expected_paise={record_expected}",
                    f"settlements.expected_payout_paise={record['expected_payout_paise']}",
                    f"item_net_paise={record['item_net_paise']}",
                    f"item_component_net_paise={item_net_expected}",
                ],
            )

        if settlement.settlement_status != SettlementStatus.COMPLETED:
            conclusion = "Settlement is not completed; payout discrepancy is not evaluated."
        elif not causes and record["discrepancy_paise"] == 0:
            conclusion = "Expected payout matches recorded actual payout."
        elif not causes:
            conclusion = "Discrepancy detected. Root cause cannot be established from available records."
        elif record["discrepancy_paise"] != 0:
            conclusion = "Discrepancy detected. Recorded evidence supports the listed causes."
        else:
            conclusion = "Expected and actual payouts match, but recorded evidence is inconsistent."
        return SettlementDiscrepancyOut(
            expected_payout_paise=record["expected_payout_paise"],
            actual_payout_paise=record["actual_payout_paise"],
            signed_discrepancy_paise=record["discrepancy_paise"],
            absolute_discrepancy_paise=record["absolute_discrepancy_paise"],
            reconciliation_status=record["reconciliation_status"],
            evidence_complete=record["evidence_complete"],
            causes=causes,
            conclusion=conclusion,
        )

    def _csv_response(self, rows: list[list[Any]], filename: str) -> Response:
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        for row in rows:
            writer.writerow([_csv_cell(value) for value in row])
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{_safe_filename(filename)}.csv"'},
        )

    def _export_records(self, query: SettlementExplorerQuery) -> list[dict[str, Any]]:
        window = self.resolve_window(query)
        rows, _ = self._filtered_view(query, window, page=1, page_size=MAX_EXPORT_ROWS + 1)
        if len(rows) > MAX_EXPORT_ROWS:
            raise APIError(
                400,
                "export_too_large",
                "The export exceeds the 5000 row limit. Narrow the filters and retry.",
                {"max_rows": MAX_EXPORT_ROWS},
            )
        now = utcnow()
        return [self._row_to_record(row, now) for row in rows]

    def export_settlements(self, query: SettlementExplorerQuery, scope: str) -> Response:
        if scope != "settlements":
            raise APIError(400, "invalid_export_scope", "Unsupported settlement export scope.", {"scope": scope})
        records = self._export_records(query)
        header = [
            "settlement_id",
            "settlement_reference",
            "merchant_id",
            "settlement_status",
            "reconciliation_status",
            "settlement_date",
            "created_at",
            "updated_at",
            "currency",
            "gross_amount_paise",
            "gross_amount_inr",
            "refund_deductions_paise",
            "refund_deductions_inr",
            "processing_fees_paise",
            "processing_fees_inr",
            "processing_gst_paise",
            "processing_gst_inr",
            "signed_adjustments_paise",
            "signed_adjustments_inr",
            "expected_payout_paise",
            "expected_payout_inr",
            "actual_payout_paise",
            "actual_payout_inr",
            "discrepancy_paise",
            "discrepancy_inr",
            "absolute_discrepancy_paise",
            "absolute_discrepancy_inr",
            "evidence_complete",
            "transaction_count",
            "utr_reference",
        ]
        rows: list[list[Any]] = [header]
        for record in records:
            rows.append(
                [
                    record["id"],
                    record["settlement_reference"],
                    record["merchant_id"],
                    _status_value(record["settlement_status"]),
                    record["reconciliation_status"],
                    record["settlement_date"],
                    record["created_at"],
                    record["updated_at"],
                    "INR",
                    record["gross_amount_paise"],
                    _inr(record["gross_amount_paise"]),
                    record["refund_amount_paise"],
                    _inr(record["refund_amount_paise"]),
                    record["fee_amount_paise"],
                    _inr(record["fee_amount_paise"]),
                    record["gst_amount_paise"],
                    _inr(record["gst_amount_paise"]),
                    record["adjustment_amount_paise"],
                    _inr(record["adjustment_amount_paise"]),
                    record["expected_payout_paise"],
                    _inr(record["expected_payout_paise"]),
                    record["actual_payout_paise"],
                    _inr(record["actual_payout_paise"]),
                    record["discrepancy_paise"],
                    _inr(record["discrepancy_paise"]),
                    record["absolute_discrepancy_paise"],
                    _inr(record["absolute_discrepancy_paise"]),
                    record["evidence_complete"],
                    record["transaction_count"],
                    record["utr_reference"],
                ]
            )
        return self._csv_response(rows, "settlements_export")

    def export_settlement(self, settlement_id: str, scope: str) -> Response:
        settlement = self._require_settlement(settlement_id)
        if scope == "breakdown":
            record = self._row_to_record(self._settlement_row(settlement_id))
            header = [
                "settlement_id",
                "settlement_reference",
                "settlement_date",
                "currency",
                "gross_captured_paise",
                "gross_captured_inr",
                "refund_deductions_paise",
                "refund_deductions_inr",
                "processing_fees_paise",
                "processing_fees_inr",
                "processing_gst_paise",
                "processing_gst_inr",
                "signed_adjustments_paise",
                "signed_adjustments_inr",
                "expected_payout_paise",
                "expected_payout_inr",
                "actual_payout_paise",
                "actual_payout_inr",
                "discrepancy_paise",
                "discrepancy_inr",
                "absolute_discrepancy_paise",
                "absolute_discrepancy_inr",
                "allocation_variance_paise",
                "allocation_variance_inr",
                "evidence_complete",
                "item_count",
                "item_gross_paise",
                "item_refunds_paise",
                "item_fees_paise",
                "item_gst_paise",
                "item_net_paise",
            ]
            rows = [
                header,
                [
                    settlement.id,
                    settlement.settlement_reference,
                    settlement.settlement_date,
                    "INR",
                    record["gross_amount_paise"],
                    _inr(record["gross_amount_paise"]),
                    record["refund_amount_paise"],
                    _inr(record["refund_amount_paise"]),
                    record["fee_amount_paise"],
                    _inr(record["fee_amount_paise"]),
                    record["gst_amount_paise"],
                    _inr(record["gst_amount_paise"]),
                    record["recorded_adjustments_paise"],
                    _inr(record["recorded_adjustments_paise"]),
                    record["expected_payout_paise"],
                    _inr(record["expected_payout_paise"]),
                    record["actual_payout_paise"],
                    _inr(record["actual_payout_paise"]),
                    record["discrepancy_paise"],
                    _inr(record["discrepancy_paise"]),
                    record["absolute_discrepancy_paise"],
                    _inr(record["absolute_discrepancy_paise"]),
                    record["allocation_variance_paise"],
                    _inr(record["allocation_variance_paise"]),
                    record["evidence_complete"],
                    record["transaction_count"],
                    record["item_gross_paise"],
                    record["item_refunds_paise"],
                    record["item_fees_paise"],
                    record["item_gst_paise"],
                    record["item_net_paise"],
                ],
            ]
            return self._csv_response(rows, f"{settlement.settlement_reference}_breakdown")
        if scope == "transactions":
            query = NestedQuery.model_construct(page=1, page_size=MAX_EXPORT_ROWS + 1, sort_by="created_at", sort_order="asc")
            page = self.transactions(settlement_id, query)
            if page.total > MAX_EXPORT_ROWS:
                raise APIError(
                    400,
                    "export_too_large",
                    "The export exceeds the 5000 row limit. Narrow the filters and retry.",
                    {"max_rows": MAX_EXPORT_ROWS},
                )
            header = [
                "settlement_id",
                "settlement_reference",
                "settlement_date",
                "item_id",
                "transaction_id",
                "payment_id",
                "order_id",
                "payment_method",
                "payment_status",
                "captured_at",
                "currency",
                "transaction_amount_paise",
                "transaction_amount_inr",
                "allocated_amount_paise",
                "allocated_amount_inr",
                "fee_paise",
                "fee_inr",
                "gst_paise",
                "gst_inr",
                "refund_deduction_paise",
                "refund_deduction_inr",
                "net_contribution_paise",
                "net_contribution_inr",
                "allocation_share_bps",
                "created_at",
            ]
            rows = [header]
            for item in page.items:
                rows.append(
                    [
                        settlement.id,
                        settlement.settlement_reference,
                        settlement.settlement_date,
                        item.id,
                        item.transaction_id,
                        item.payment_id,
                        item.order_id,
                        item.payment_method,
                        item.payment_status,
                        item.captured_at,
                        "INR",
                        item.transaction_amount_paise,
                        _inr(item.transaction_amount_paise),
                        item.allocated_amount_paise,
                        _inr(item.allocated_amount_paise),
                        item.fee_paise,
                        _inr(item.fee_paise),
                        item.gst_paise,
                        _inr(item.gst_paise),
                        item.refund_deduction_paise,
                        _inr(item.refund_deduction_paise),
                        item.net_contribution_paise,
                        _inr(item.net_contribution_paise),
                        item.allocation_share_bps,
                        item.created_at,
                    ]
                )
            return self._csv_response(rows, f"{settlement.settlement_reference}_transactions")
        raise APIError(
            400,
            "invalid_export_scope",
            "Unsupported settlement export scope.",
            {"scope": scope, "allowed": ["breakdown", "transactions"]},
        )
