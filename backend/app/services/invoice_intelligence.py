from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Literal
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import Response
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import DataSource, InvoiceStatus, PaymentMethod, PaymentStatus, RefundStatus
from app.core.errors import APIError
from app.models import (
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    InvoiceCreditAdjustment,
    InvoiceItem,
    InvoiceReminder,
    Refund,
    Transaction,
)
from app.models.common import new_id
from app.schemas.financial import Page
from app.schemas.invoice_intelligence import (
    AgingBucketOut,
    AgingOut,
    BreakdownItemOut,
    CustomerOut,
    CustomersOut,
    DetailOut,
    EvidenceOut,
    ExplorerItemOut,
    InvoiceCreateItem,
    InvoiceCreateRequest,
    InvoiceIntelligenceQuery,
    InvoiceUpdateRequest,
    LineItemOut,
    MetricItemOut,
    PaymentRowOut,
    PaymentsOut,
    ReminderCreate,
    ReminderOut,
    RemindersOut,
    SelectedRangeOut,
    SimulatePaymentOut,
    SimulatePaymentRequest,
    SummaryOut,
    TimelineEntryOut,
    TrendPointOut,
    TrendsOut,
)
from app.services.dashboard import average_order_value, change_bps, safe_bps
from app.services.financial import EventService, not_found, utcnow

IST = ZoneInfo("Asia/Kolkata")
MAX_EXPORT_ROWS = 20_000
MAX_RANGE_SPAN = timedelta(days=366)
MAX_TREND_POINTS = 400
LIFECYCLE_ORDER = ("draft", "issued", "paid", "overdue", "cancelled")
PAID_STATUSES = {InvoiceStatus.PAID}
OPEN_STATUSES = {InvoiceStatus.DRAFT, InvoiceStatus.SENT, InvoiceStatus.OVERDUE}


@dataclass(frozen=True)
class InvoiceWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: str
    granularity: str
    timezone: str = "Asia/Kolkata"


def _status_value(value: Any) -> str:
    return getattr(value, "value", str(value))


def _normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _date_start(value: date) -> datetime:
    return datetime(value.year, value.month, value.day, tzinfo=IST).astimezone(timezone.utc)


def _date_end(value: date) -> datetime:
    return (datetime.combine(value, time.min, tzinfo=IST) + timedelta(days=1)).astimezone(timezone.utc)


def _ist_midnight(moment: datetime) -> datetime:
    local = moment.astimezone(IST)
    return datetime(local.year, local.month, local.day, tzinfo=IST).astimezone(timezone.utc)


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _align_bucket(moment: datetime, granularity: str) -> datetime:
    local = moment.astimezone(IST).replace(tzinfo=None)
    if granularity == "hour":
        aligned = local.replace(minute=0, second=0, microsecond=0)
    elif granularity == "day":
        aligned = local.replace(hour=0, minute=0, second=0, microsecond=0)
    elif granularity == "week":
        aligned = datetime.combine(local.date() - timedelta(days=local.weekday()), time.min)
    else:
        aligned = datetime(local.year, local.month, 1)
    return aligned.replace(tzinfo=IST).astimezone(timezone.utc)


def _next_bucket(bucket: datetime, granularity: str) -> datetime:
    local = bucket.astimezone(IST).replace(tzinfo=None)
    if granularity == "hour":
        advanced = local + timedelta(hours=1)
    elif granularity == "day":
        advanced = local + timedelta(days=1)
    elif granularity == "week":
        advanced = local + timedelta(days=7)
    else:
        year, month = _shift_month(local.year, local.month, 1)
        advanced = datetime(year, month, 1)
    return advanced.replace(tzinfo=IST).astimezone(timezone.utc)


def _bucket_label(bucket: datetime, granularity: str) -> str:
    local = bucket.astimezone(IST)
    if granularity == "hour":
        return local.strftime("%b %d %H:%M")
    if granularity == "week":
        return f"Week of {local.strftime('%b %d')}"
    if granularity == "month":
        return local.strftime("%b %Y")
    return local.strftime("%b %d")


def _round_half_up(numerator: int, denominator: int) -> int:
    if denominator == 0:
        return 0
    return (numerator * 2 + denominator) // (denominator * 2)


def _inr(paise: int) -> str:
    amount = int(paise)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


class InvoiceIntelligenceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()
        self.events = EventService()

    def resolve_window(self, query: InvoiceIntelligenceQuery) -> InvoiceWindow:
        now = utcnow()
        has_start = query.start_date is not None
        has_end = query.end_date is not None
        if query.range_key == "custom" or (query.range_key is None and (has_start or has_end)):
            if not has_start or not has_end:
                raise APIError(
                    400,
                    "invalid_range",
                    "Custom ranges require both start_date and end_date.",
                    {"range": "custom"},
                )
            assert query.start_date is not None and query.end_date is not None
            start, end = _date_start(query.start_date), _date_end(query.end_date)
            if start >= end:
                raise APIError(
                    400,
                    "invalid_range",
                    "start_date must be before end_date.",
                    {
                        "start_date": query.start_date.isoformat(),
                        "end_date": query.end_date.isoformat(),
                    },
                )
            if end - start > MAX_RANGE_SPAN:
                raise APIError(
                    400,
                    "invalid_range",
                    "Date range cannot exceed 366 days.",
                    {"span_days": (end - start).days},
                )
            return InvoiceWindow("custom", "Custom range", start, end, query.date_basis, query.granularity)
        if query.range_key is None:
            local_today = _ist_midnight(now)
            return InvoiceWindow(
                "30d",
                "Last 30 days",
                local_today - timedelta(days=29),
                now,
                query.date_basis,
                query.granularity,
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
        elif key == "12m":
            start, end = now - timedelta(days=365), now
            label = "Last 12 months"
        else:
            raise APIError(400, "invalid_range", "Invalid range.", {"range": key})
        return InvoiceWindow(key, label, start, end, query.date_basis, query.granularity)

    def _selected_range(self, window: InvoiceWindow) -> SelectedRangeOut:
        return SelectedRangeOut(
            key=window.key,
            label=window.label,
            start=window.start,
            end=window.end,
            date_basis=window.date_basis,
            granularity=window.granularity,
            timezone=window.timezone,
        )

    def _apply_filters(self, stmt: Any, query: InvoiceIntelligenceQuery, window: InvoiceWindow) -> Any:
        date_column = getattr(Invoice, window.date_basis)
        stmt = stmt.where(
            Invoice.merchant_id == self.merchant_id,
            date_column >= window.start,
            date_column < window.end,
        )
        if query.search:
            escaped = query.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                sa.or_(
                    Invoice.id.ilike(pattern, escape="\\"),
                    Invoice.invoice_number.ilike(pattern, escape="\\"),
                    Invoice.customer_reference.ilike(pattern, escape="\\"),
                    sa.func.coalesce(Invoice.customer_email, "").ilike(pattern, escape="\\"),
                )
            )
        for column, value in (
            (Invoice.customer_reference, query.customer_reference),
            (Invoice.invoice_number, query.invoice_number),
        ):
            if value:
                stmt = stmt.where(column == value)
        if query.min_amount_paise is not None:
            stmt = stmt.where(Invoice.total_amount_paise >= query.min_amount_paise)
        if query.max_amount_paise is not None:
            stmt = stmt.where(Invoice.total_amount_paise <= query.max_amount_paise)
        if query.status is not None:
            now = utcnow()
            if query.status == "draft":
                stmt = stmt.where(Invoice.invoice_status == InvoiceStatus.DRAFT)
            elif query.status == "issued":
                stmt = stmt.where(
                    Invoice.invoice_status == InvoiceStatus.SENT,
                    Invoice.due_at >= now,
                )
            elif query.status == "sent":
                stmt = stmt.where(Invoice.invoice_status == InvoiceStatus.SENT)
            elif query.status == "paid":
                stmt = stmt.where(Invoice.invoice_status == InvoiceStatus.PAID)
            elif query.status == "overdue":
                stmt = stmt.where(
                    sa.or_(
                        Invoice.invoice_status == InvoiceStatus.OVERDUE,
                        sa.and_(Invoice.invoice_status == InvoiceStatus.SENT, Invoice.due_at < now),
                    )
                )
            elif query.status == "cancelled":
                stmt = stmt.where(Invoice.invoice_status == InvoiceStatus.CANCELLED)
        return stmt

    def _sort_column(self, sort_by: str) -> Any:
        columns = {
            "issued_at": Invoice.issued_at,
            "due_at": Invoice.due_at,
            "updated_at": Invoice.updated_at,
            "paid_at": Invoice.paid_at,
            "total_amount_paise": Invoice.total_amount_paise,
            "invoice_number": Invoice.invoice_number,
            "customer_reference": Invoice.customer_reference,
            "id": Invoice.id,
        }
        if sort_by not in columns:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": sort_by, "allowed": sorted(columns)},
            )
        return columns[sort_by]

    def _invoice_rows(
        self,
        query: InvoiceIntelligenceQuery,
        window: InvoiceWindow,
        *,
        page: int | None = None,
        page_size: int | None = None,
    ) -> tuple[list[Invoice], int]:
        stmt = self._apply_filters(select(Invoice), query, window)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        if page is not None and page_size is not None:
            direction = sa.asc if query.sort_order == "asc" else sa.desc
            column = self._sort_column(query.sort_by)
            if query.sort_by == "outstanding_paise":
                column = Invoice.total_amount_paise
            stmt = stmt.order_by(direction(column), sa.asc(Invoice.id)).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt).all()), total

    def _lifecycle(self, invoice: Invoice, now: datetime) -> Literal["draft", "issued", "paid", "overdue", "cancelled"]:
        stored = invoice.invoice_status
        if stored == InvoiceStatus.CANCELLED:
            return "cancelled"
        if stored in PAID_STATUSES:
            return "paid"
        if invoice.due_at < now and stored in OPEN_STATUSES:
            return "overdue"
        if stored == InvoiceStatus.SENT:
            return "issued"
        return "draft"

    def _item_rows(self, invoice_ids: list[str]) -> dict[str, list[InvoiceItem]]:
        if not invoice_ids:
            return {}
        rows = self.db.scalars(
            select(InvoiceItem)
            .where(InvoiceItem.merchant_id == self.merchant_id, InvoiceItem.invoice_id.in_(invoice_ids))
            .order_by(sa.asc(InvoiceItem.id))
        ).all()
        grouped: dict[str, list[InvoiceItem]] = {}
        for item in rows:
            grouped.setdefault(item.invoice_id, []).append(item)
        return grouped

    def _payment_data(self, invoices: list[Invoice]) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {
            invoice.id: {
                "payments": [],
                "credits": [],
                "collected_paise": 0,
                "credited_paise": 0,
                "collected_from_refunds_paise": 0,
                "payments_by_transaction": {},
            }
            for invoice in invoices
        }
        if not invoices:
            return result
        ids = [invoice.id for invoice in invoices]
        allocations = self.db.scalars(
            select(InvoiceAllocation)
            .where(InvoiceAllocation.merchant_id == self.merchant_id, InvoiceAllocation.invoice_id.in_(ids))
            .order_by(sa.asc(InvoiceAllocation.created_at), sa.asc(InvoiceAllocation.id))
        ).all()
        transaction_ids = [allocation.transaction_id for allocation in allocations]
        transactions: dict[str, Transaction] = {}
        if transaction_ids:
            transactions = {
                transaction.id: transaction
                for transaction in self.db.scalars(
                    select(Transaction).where(
                        Transaction.merchant_id == self.merchant_id,
                        Transaction.id.in_(transaction_ids),
                    )
                ).all()
            }
        refunds: dict[str, int] = {}
        if transaction_ids:
            refund_rows = self.db.scalars(
                select(Refund).where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.transaction_id.in_(transaction_ids),
                    Refund.refund_status == RefundStatus.PROCESSED,
                )
            ).all()
            for refund in refund_rows:
                refunds[refund.transaction_id] = refunds.get(refund.transaction_id, 0) + int(refund.amount_paise)
        credits = self.db.scalars(
            select(InvoiceCreditAdjustment)
            .where(
                InvoiceCreditAdjustment.merchant_id == self.merchant_id,
                InvoiceCreditAdjustment.invoice_id.in_(ids),
            )
            .order_by(sa.asc(InvoiceCreditAdjustment.created_at), sa.asc(InvoiceCreditAdjustment.id))
        ).all()
        for credit in credits:
            bucket = result[credit.invoice_id]
            bucket["credits"].append(credit)
            bucket["credited_paise"] += int(credit.amount_paise)
        for allocation in allocations:
            transaction = transactions.get(allocation.transaction_id)
            refund_paise = min(int(allocation.amount_paise), refunds.get(allocation.transaction_id, 0))
            net_allocation = max(0, int(allocation.amount_paise) - refund_paise)
            bucket = result[allocation.invoice_id]
            bucket["payments"].append((allocation, transaction, refund_paise, net_allocation))
            bucket["payments_by_transaction"][allocation.transaction_id] = net_allocation
            bucket["collected_paise"] += net_allocation
            bucket["collected_from_refunds_paise"] += refund_paise
        for invoice in invoices:
            bucket = result[invoice.id]
            if (
                invoice.invoice_status == InvoiceStatus.PAID
                and not bucket["payments"]
                and not bucket["credits"]
            ):
                bucket["collected_paise"] = int(invoice.total_amount_paise)
        return result

    def _records(self, invoices: list[Invoice], now: datetime | None = None) -> list[dict[str, Any]]:
        if not invoices:
            return []
        moment = now or utcnow()
        payment_data = self._payment_data(invoices)
        records: list[dict[str, Any]] = []
        for invoice in invoices:
            bucket = payment_data[invoice.id]
            collected = int(bucket["collected_paise"])
            credited = int(bucket["credited_paise"])
            outstanding = max(0, int(invoice.total_amount_paise) - collected - credited)
            days_overdue = max(0, (moment - invoice.due_at).days) if invoice.due_at < moment else 0
            lifecycle = self._lifecycle(invoice, moment)
            overdue_paise = outstanding if lifecycle == "overdue" else 0
            records.append(
                {
                    "id": invoice.id,
                    "merchant_id": invoice.merchant_id,
                    "invoice_number": invoice.invoice_number,
                    "customer_reference": invoice.customer_reference,
                    "customer_email": invoice.customer_email,
                    "currency": invoice.currency,
                    "invoice_status": lifecycle,
                    "stored_invoice_status": _status_value(invoice.invoice_status),
                    "subtotal_paise": int(invoice.subtotal_paise),
                    "discount_paise": int(invoice.discount_paise),
                    "tax_amount_paise": int(invoice.tax_amount_paise),
                    "total_amount_paise": int(invoice.total_amount_paise),
                    "collected_paise": collected,
                    "credited_paise": credited,
                    "outstanding_paise": outstanding,
                    "overdue_paise": overdue_paise,
                    "days_overdue": days_overdue,
                    "issued_at": invoice.issued_at,
                    "due_at": invoice.due_at,
                    "paid_at": invoice.paid_at,
                    "created_at": invoice.created_at,
                    "updated_at": invoice.updated_at,
                    "data_source": invoice.data_source,
                    "collected_from_refunds_paise": int(bucket["collected_from_refunds_paise"]),
                    "billing_address": invoice.billing_address,
                    "gstin": invoice.gstin,
                    "notes": invoice.notes,
                    "terms": invoice.terms,
                    "idempotency_key": invoice.idempotency_key,
                    "_payment_data": bucket,
                }
            )
        return records

    @staticmethod
    def _line_item_out(item: InvoiceItem) -> LineItemOut:
        net = int(item.quantity) * int(item.unit_price_paise) - int(item.discount_paise)
        return LineItemOut(
            id=item.id,
            merchant_id=item.merchant_id,
            invoice_id=item.invoice_id,
            description=item.description,
            quantity=int(item.quantity),
            unit_price_paise=int(item.unit_price_paise),
            discount_paise=int(item.discount_paise),
            tax_rate_bps=int(item.tax_rate_bps),
            tax_amount_paise=int(item.tax_amount_paise),
            net_amount_paise=net,
            total_amount_paise=int(item.total_amount_paise),
        )

    def _event_title(self, event_type: str) -> str:
        return event_type.replace(".", " ").replace("_", " ").title()

    def _metric_item(
        self,
        key: str,
        label: str,
        value: int,
        previous_value: int,
        unit: str,
        caption: str,
    ) -> MetricItemOut:
        return MetricItemOut(
            key=key,
            label=label,
            value=int(value),
            previous_value=int(previous_value),
            change_bps=change_bps(int(value), int(previous_value), unit),
            unit=unit,
            caption=caption,
        )

    def _metric_values(self, records: list[dict[str, Any]]) -> dict[str, int]:
        total = len(records)
        billed = sum(int(item["total_amount_paise"]) for item in records)
        collected = sum(int(item["collected_paise"]) + int(item["credited_paise"]) for item in records)
        outstanding = sum(int(item["outstanding_paise"]) for item in records)
        overdue = sum(int(item["overdue_paise"]) for item in records)
        paid = sum(1 for item in records if item["invoice_status"] == "paid")
        issued = sum(1 for item in records if item["invoice_status"] in {"issued", "sent"})
        overdue_count = sum(1 for item in records if item["invoice_status"] == "overdue")
        cancelled = sum(1 for item in records if item["invoice_status"] == "cancelled")
        return {
            "total_invoices": total,
            "billed_paise": billed,
            "collected_paise": collected,
            "outstanding_paise": outstanding,
            "overdue_paise": overdue,
            "paid_invoices": paid,
            "issued_invoices": issued,
            "overdue_invoices": overdue_count,
            "cancelled_invoices": cancelled,
            "collection_rate_bps": safe_bps(collected, billed),
            "average_invoice_paise": average_order_value(billed, total),
        }

    def summary(self, query: InvoiceIntelligenceQuery) -> SummaryOut:
        window = self.resolve_window(query)
        invoices, _ = self._invoice_rows(query, window)
        records = self._records(invoices)
        previous_window = replace(
            window,
            key="previous",
            label="Previous period",
            start=window.start - (window.end - window.start),
            end=window.start,
        )
        previous_invoices, _ = self._invoice_rows(query, previous_window)
        previous_records = self._records(previous_invoices)
        current = self._metric_values(records)
        previous = self._metric_values(previous_records)
        kpi_specs = (
            ("total_invoices", "Total invoices", "count", "Invoices issued in the selected range"),
            ("billed_paise", "Billed", "paise", "Authoritative invoice totals"),
            ("collected_paise", "Collected", "paise", "Allocated payments and credits net of refunds"),
            ("outstanding_paise", "Outstanding", "paise", "Billed amount minus collections"),
            ("overdue_paise", "Overdue", "paise", "Outstanding amount on overdue invoices"),
        )
        metric_specs = (
            ("paid_invoices", "Paid invoices", "count", "Invoices fully collected"),
            ("issued_invoices", "Issued invoices", "count", "Issued and not yet paid"),
            ("overdue_invoices", "Overdue invoices", "count", "Outstanding past due date"),
            ("cancelled_invoices", "Cancelled invoices", "count", "Cancelled invoices"),
            ("collection_rate_bps", "Collection rate", "bps", "Collected divided by billed"),
            ("average_invoice_paise", "Average invoice", "paise", "Billed divided by invoice count"),
        )
        kpis = {
            key: self._metric_item(key, label, current[key], previous[key], unit, caption)
            for key, label, unit, caption in kpi_specs
        }
        metrics = {
            key: self._metric_item(key, label, current[key], previous[key], unit, caption)
            for key, label, unit, caption in metric_specs
        }
        total = len(records)
        status_breakdown = [
            BreakdownItemOut(
                key=status,
                label=status.title(),
                count=sum(1 for item in records if item["invoice_status"] == status),
                amount_paise=sum(
                    int(item["outstanding_paise"]) for item in records if item["invoice_status"] == status
                ),
                percentage_bps=safe_bps(
                    sum(1 for item in records if item["invoice_status"] == status),
                    total,
                ),
            )
            for status in LIFECYCLE_ORDER
        ]
        return SummaryOut(
            selected_range=self._selected_range(window),
            kpis=kpis,
            metrics=metrics,
            status_breakdown=status_breakdown,
            generated_at=utcnow(),
        )

    def trends(self, query: InvoiceIntelligenceQuery) -> TrendsOut:
        window = self.resolve_window(query)
        invoices, _ = self._invoice_rows(query, window)
        records = self._records(invoices)
        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, query.granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, query.granularity)
        if not buckets:
            buckets = [_align_bucket(window.start, query.granularity)]
        grouped: dict[datetime, list[dict[str, Any]]] = {bucket: [] for bucket in buckets}
        for record in records:
            local = record["issued_at"].astimezone(IST).replace(tzinfo=None)
            key = _align_bucket(local.replace(tzinfo=IST).astimezone(timezone.utc), query.granularity)
            if key in grouped:
                grouped[key].append(record)
        points: list[TrendPointOut] = []
        for bucket in buckets:
            items = grouped[bucket]
            billed = sum(int(item["total_amount_paise"]) for item in items)
            collected = sum(int(item["collected_paise"]) + int(item["credited_paise"]) for item in items)
            paid = sum(1 for item in items if item["invoice_status"] == "paid")
            overdue = sum(1 for item in items if item["invoice_status"] == "overdue")
            points.append(
                TrendPointOut(
                    start=bucket,
                    label=_bucket_label(bucket, query.granularity),
                    invoice_count=len(items),
                    paid_count=paid,
                    overdue_count=overdue,
                    billed_paise=billed,
                    collected_paise=collected,
                    outstanding_paise=sum(int(item["outstanding_paise"]) for item in items),
                    collection_rate_bps=safe_bps(collected, billed),
                    average_invoice_paise=average_order_value(billed, len(items)),
                )
            )
        return TrendsOut(
            selected_range=self._selected_range(window),
            granularity=query.granularity,
            points=points,
        )

    def aging(self, query: InvoiceIntelligenceQuery) -> AgingOut:
        window = self.resolve_window(query)
        invoices, _ = self._invoice_rows(query, window)
        records = [
            item
            for item in self._records(invoices)
            if item["invoice_status"] in {"issued", "overdue"} and item["outstanding_paise"] > 0
        ]
        specs = (
            ("current", "Current", lambda days: days <= 0),
            ("1_30", "1-30 days", lambda days: 1 <= days <= 30),
            ("31_60", "31-60 days", lambda days: 31 <= days <= 60),
            ("61_90", "61-90 days", lambda days: 61 <= days <= 90),
            ("90_plus", "90+ days", lambda days: days > 90),
        )
        total_outstanding = sum(int(item["outstanding_paise"]) for item in records)
        buckets = [
            AgingBucketOut(
                key=key,
                label=label,
                invoice_count=sum(1 for item in records if matcher(int(item["days_overdue"]))),
                amount_paise=sum(
                    int(item["outstanding_paise"])
                    for item in records
                    if matcher(int(item["days_overdue"]))
                ),
                percentage_bps=safe_bps(
                    sum(1 for item in records if matcher(int(item["days_overdue"]))),
                    len(records),
                ),
            )
            for key, label, matcher in specs
        ]
        return AgingOut(
            selected_range=self._selected_range(window),
            buckets=buckets,
            total_outstanding_paise=total_outstanding,
            total_overdue_paise=sum(int(item["overdue_paise"]) for item in records),
            generated_at=utcnow(),
        )

    def customers(self, query: InvoiceIntelligenceQuery) -> CustomersOut:
        window = self.resolve_window(query)
        invoices, _ = self._invoice_rows(query, window)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for record in self._records(invoices):
            grouped.setdefault(str(record["customer_reference"]), []).append(record)
        items = [
            CustomerOut(
                customer_reference=reference,
                invoice_count=len(records),
                paid_count=sum(1 for item in records if item["invoice_status"] == "paid"),
                overdue_count=sum(1 for item in records if item["invoice_status"] == "overdue"),
                billed_paise=sum(int(item["total_amount_paise"]) for item in records),
                collected_paise=sum(
                    int(item["collected_paise"]) + int(item["credited_paise"]) for item in records
                ),
                outstanding_paise=sum(int(item["outstanding_paise"]) for item in records),
                last_issued_at=max(item["issued_at"] for item in records),
            )
            for reference, records in sorted(grouped.items())
        ]
        return CustomersOut(
            selected_range=self._selected_range(window),
            items=items,
            total=len(items),
            generated_at=utcnow(),
        )

    def explorer(self, query: InvoiceIntelligenceQuery) -> Page[ExplorerItemOut]:
        window = self.resolve_window(query)
        invoices, total = self._invoice_rows(query, window, page=query.page, page_size=query.page_size)
        records = self._records(invoices)
        for record in records:
            record["note"] = (
                "Fully paid historical invoice has no recorded allocation; collection is inferred from paid status."
                if record["invoice_status"] == "paid"
                and not record["_payment_data"]["payments"]
                and not record["_payment_data"]["credits"]
                else None
            )
        return Page[ExplorerItemOut](
            items=[ExplorerItemOut.model_validate(record) for record in records],
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def export(self, query: InvoiceIntelligenceQuery) -> Response:
        window = self.resolve_window(query)
        invoices, _ = self._invoice_rows(query, window, page=1, page_size=MAX_EXPORT_ROWS + 1)
        if len(invoices) > MAX_EXPORT_ROWS:
            raise APIError(
                400,
                "export_too_large",
                "The export exceeds the 20000 row limit. Narrow the filters and retry.",
                {"max_rows": MAX_EXPORT_ROWS},
            )
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(
            [
                "invoice_id",
                "invoice_number",
                "customer_reference",
                "customer_email",
                "status",
                "subtotal_paise",
                "discount_paise",
                "tax_amount_paise",
                "total_amount_paise",
                "total_amount_inr",
                "collected_paise",
                "credited_paise",
                "outstanding_paise",
                "overdue_paise",
                "days_overdue",
                "issued_at",
                "due_at",
                "paid_at",
                "data_source",
            ]
        )
        for item in self._records(invoices):
            writer.writerow(
                [
                    item["id"],
                    item["invoice_number"],
                    item["customer_reference"],
                    item["customer_email"],
                    item["invoice_status"],
                    item["subtotal_paise"],
                    item["discount_paise"],
                    item["tax_amount_paise"],
                    item["total_amount_paise"],
                    _inr(int(item["total_amount_paise"])),
                    item["collected_paise"],
                    item["credited_paise"],
                    item["outstanding_paise"],
                    item["overdue_paise"],
                    item["days_overdue"],
                    item["issued_at"].isoformat(),
                    item["due_at"].isoformat(),
                    item["paid_at"].isoformat() if item["paid_at"] else "",
                    _status_value(item["data_source"]),
                ]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="invoices_export.csv"'},
        )

    def _require_invoice(self, invoice_id: str) -> Invoice:
        invoice = self.db.scalar(
            select(Invoice).where(Invoice.merchant_id == self.merchant_id, Invoice.id == invoice_id)
        )
        if invoice is None:
            raise not_found("Invoice", invoice_id)
        return invoice

    def _detail(self, invoice: Invoice) -> DetailOut:
        record = self._records([invoice])[0]
        items = self.db.scalars(
            select(InvoiceItem)
            .where(InvoiceItem.merchant_id == self.merchant_id, InvoiceItem.invoice_id == invoice.id)
            .order_by(sa.asc(InvoiceItem.id))
        ).all()
        payload = dict(record)
        payload["line_items"] = [self._line_item_out(item) for item in items]
        payload["data_freshness_at"] = utcnow()
        payload.pop("_payment_data", None)
        return DetailOut.model_validate(payload)

    def detail(self, invoice_id: str) -> DetailOut:
        return self._detail(self._require_invoice(invoice_id))

    def line_items(self, invoice_id: str) -> list[LineItemOut]:
        invoice = self._require_invoice(invoice_id)
        return [self._line_item_out(item) for item in self._item_rows([invoice.id]).get(invoice.id, [])]

    def payments(self, invoice_id: str) -> PaymentsOut:
        invoice = self._require_invoice(invoice_id)
        record = self._records([invoice])[0]
        bucket = record["_payment_data"]
        items: list[PaymentRowOut] = []
        for allocation, transaction, refund_paise, net_allocation in bucket["payments"]:
            items.append(
                PaymentRowOut(
                    id=allocation.id,
                    allocation_type="payment",
                    reference=(
                        transaction.payment_id
                        if transaction is not None
                        else str(allocation.payment_reference or allocation.id)
                    ),
                    transaction_id=allocation.transaction_id,
                    payment_id=transaction.payment_id if transaction is not None else None,
                    payment_method=transaction.payment_method if transaction is not None else None,
                    payment_status=transaction.payment_status if transaction is not None else None,
                    amount_paise=net_allocation,
                    reason=f"Processed refund deduction: {refund_paise}" if refund_paise else None,
                    data_source=allocation.data_source,
                    created_at=allocation.created_at,
                )
            )
        for credit in bucket["credits"]:
            items.append(
                PaymentRowOut(
                    id=credit.id,
                    allocation_type="credit",
                    reference=credit.id,
                    transaction_id=None,
                    payment_id=None,
                    payment_method=None,
                    payment_status=None,
                    amount_paise=int(credit.amount_paise),
                    reason=credit.reason,
                    data_source=credit.data_source,
                    created_at=credit.created_at,
                )
            )
        items.sort(key=lambda item: (item.created_at, item.id))
        return PaymentsOut(
            items=items,
            total=len(items),
            collected_paise=int(record["collected_paise"]),
            credited_paise=int(record["credited_paise"]),
            outstanding_paise=int(record["outstanding_paise"]),
            note="Payment allocations are authoritative; processed refunds reduce each linked allocation.",
        )

    def timeline(self, invoice_id: str) -> list[TimelineEntryOut]:
        invoice = self._require_invoice(invoice_id)
        entries: dict[str, dict[str, Any]] = {}
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_((invoice.id, invoice.invoice_number, invoice.customer_reference)),
            )
            .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.event_id))
        ).all()
        for event in events:
            entries[f"event:{event.event_id}"] = {
                "id": f"event:{event.event_id}",
                "event_type": event.event_type,
                "title": self._event_title(event.event_type),
                "description": f"Persisted event recorded for {event.entity_id}",
                "occurred_at": event.occurred_at,
                "entity_id": event.entity_id,
                "source": "persisted_event",
                "data_source": _status_value(event.payload.get("data_source") or invoice.data_source),
            }
        recorded = (
            ("created", "invoice.created", "Invoice record created", invoice.created_at),
            ("issued", "invoice.issued", "Invoice issued", invoice.issued_at),
            ("updated", "invoice.updated", "Invoice record updated", invoice.updated_at),
            ("paid", "invoice.paid", "Invoice paid", invoice.paid_at),
        )
        for suffix, event_type, title, moment in recorded:
            if moment is None:
                continue
            entries[f"recorded:{invoice.id}:{suffix}"] = {
                "id": f"recorded:{invoice.id}:{suffix}",
                "event_type": event_type,
                "title": title,
                "description": f"Authoritative {suffix} timestamp on the invoice record",
                "entity_id": invoice.id,
                "source": "recorded_timestamp",
                "data_source": _status_value(invoice.data_source),
                "occurred_at": moment,
            }
        ordered = sorted(
            entries.values(),
            key=lambda entry: (
                entry["occurred_at"] is None,
                entry["occurred_at"] or datetime.min.replace(tzinfo=timezone.utc),
                entry["id"],
            ),
        )
        return [TimelineEntryOut.model_validate(entry) for entry in ordered]

    def evidence(self, invoice_id: str) -> list[EvidenceOut]:
        invoice = self._require_invoice(invoice_id)
        record = self._records([invoice])[0]
        entries: list[dict[str, Any]] = []

        def add(
            evidence_type: str,
            reference: str,
            field: str,
            value: Any,
            timestamp: datetime | None,
            source: str,
            navigation: str,
        ) -> None:
            entries.append(
                {
                    "type": evidence_type,
                    "reference": reference,
                    "field": field,
                    "value": value,
                    "timestamp": timestamp,
                    "source": source,
                    "navigation": navigation,
                }
            )

        href = f"/api/v1/invoices/{invoice.id}/detail"
        for field in (
            "invoice_number",
            "customer_reference",
            "subtotal_paise",
            "discount_paise",
            "tax_amount_paise",
            "total_amount_paise",
            "invoice_status",
            "issued_at",
            "due_at",
            "paid_at",
            "data_source",
        ):
            value = getattr(invoice, field)
            add(
                "invoice",
                invoice.invoice_number,
                field,
                _status_value(value) if hasattr(value, "value") else value,
                invoice.updated_at,
                "invoices",
                href,
            )
        add(
            "derived",
            invoice.invoice_number,
            "lifecycle_status",
            record["invoice_status"],
            utcnow(),
            "invoice_intelligence",
            href,
        )
        add(
            "derived",
            invoice.invoice_number,
            "outstanding_paise",
            record["outstanding_paise"],
            utcnow(),
            "invoice_intelligence",
            href,
        )
        for item in self._item_rows([invoice.id]).get(invoice.id, []):
            for field in (
                "description",
                "quantity",
                "unit_price_paise",
                "discount_paise",
                "tax_rate_bps",
                "tax_amount_paise",
                "total_amount_paise",
            ):
                value = getattr(item, field)
                add(
                    "invoice_item",
                    item.id,
                    field,
                    _status_value(value) if hasattr(value, "value") else value,
                    invoice.updated_at,
                    "invoice_items",
                    href,
                )
        bucket = record["_payment_data"]
        for allocation, transaction, _, net_allocation in bucket["payments"]:
            add(
                "invoice_allocation",
                allocation.id,
                "amount_paise",
                int(allocation.amount_paise),
                allocation.created_at,
                "invoice_allocations",
                f"/api/v1/transactions/{transaction.payment_id}/detail" if transaction else "/transactions",
            )
            add(
                "invoice_allocation",
                allocation.id,
                "net_collected_paise",
                net_allocation,
                allocation.created_at,
                "invoice_allocations",
                href,
            )
        for credit in bucket["credits"]:
            add(
                "invoice_credit_adjustment",
                credit.id,
                "amount_paise",
                int(credit.amount_paise),
                credit.created_at,
                "invoice_credit_adjustments",
                href,
            )
        for entry in self.timeline(invoice.id):
            add(
                "financial_event",
                entry.entity_id,
                entry.event_type,
                _status_value(invoice.data_source),
                entry.occurred_at,
                "financial_events",
                "/events/recent",
            )
        reminders = self.db.scalars(
            select(InvoiceReminder)
            .where(
                InvoiceReminder.merchant_id == self.merchant_id,
                InvoiceReminder.invoice_id == invoice.id,
            )
            .order_by(sa.asc(InvoiceReminder.created_at), sa.asc(InvoiceReminder.id))
        ).all()
        for reminder in reminders:
            add(
                "invoice_reminder",
                reminder.id,
                reminder.channel,
                reminder.status,
                reminder.created_at,
                "invoice_reminders",
                href,
            )
        entries.sort(
            key=lambda entry: (
                entry["timestamp"] is None,
                -(entry["timestamp"].timestamp() if entry["timestamp"] is not None else 0),
                entry["type"],
                entry["field"],
                entry["reference"],
            )
        )
        return [EvidenceOut.model_validate(entry) for entry in entries[:100]]

    def reminders(self, invoice_id: str) -> RemindersOut:
        invoice = self._require_invoice(invoice_id)
        rows = self.db.scalars(
            select(InvoiceReminder)
            .where(
                InvoiceReminder.merchant_id == self.merchant_id,
                InvoiceReminder.invoice_id == invoice.id,
            )
            .order_by(sa.asc(InvoiceReminder.created_at), sa.asc(InvoiceReminder.id))
        ).all()
        return RemindersOut(
            items=[ReminderOut.model_validate(row) for row in rows],
            total=len(rows),
        )

    def create_reminder(self, invoice_id: str, payload: ReminderCreate) -> InvoiceReminder:
        invoice = self._require_invoice(invoice_id)
        idempotency_key = payload.idempotency_key or f"reminder:{new_id()}"
        existing = self.db.scalar(
            select(InvoiceReminder).where(
                InvoiceReminder.merchant_id == self.merchant_id,
                InvoiceReminder.invoice_id == invoice.id,
                InvoiceReminder.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing
        reminder = InvoiceReminder(
            id=new_id(),
            merchant_id=self.merchant_id,
            invoice_id=invoice.id,
            channel=payload.channel,
            message=payload.message,
            status="manual" if payload.channel == "manual" else "queued",
            idempotency_key=idempotency_key,
        )
        self.db.add(reminder)
        self.db.flush()
        self.events.record(
            self.db,
            "invoice.reminder_created",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "channel": reminder.channel,
                "status": reminder.status,
                "data_source": _status_value(invoice.data_source),
            },
        )
        return reminder

    def pdf(
        self, invoice_id: str) -> Response:
        invoice = self._require_invoice(invoice_id)
        record = self._records([invoice])[0]
        items = self._item_rows([invoice.id]).get(invoice.id, [])
        buffer = io.BytesIO()
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Invoice {invoice.invoice_number}",
        )
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"Invoice {invoice.invoice_number}", styles["Title"]),
            Spacer(1, 6 * mm),
            Paragraph(f"Customer: {invoice.customer_reference}", styles["Normal"]),
            Paragraph(f"Status: {record['invoice_status']}", styles["Normal"]),
            Paragraph(f"Issued: {invoice.issued_at.astimezone(IST).strftime('%d %b %Y')}", styles["Normal"]),
            Paragraph(f"Due: {invoice.due_at.astimezone(IST).strftime('%d %b %Y')}", styles["Normal"]),
            Spacer(1, 5 * mm),
        ]
        line_rows = [["Description", "Qty", "Rate", "Discount", "Tax", "Total"]]
        for item in items:
            line_rows.append(
                [
                    item.description,
                    str(item.quantity),
                    _inr(int(item.unit_price_paise)),
                    _inr(int(item.discount_paise)),
                    _inr(int(item.tax_amount_paise)),
                    _inr(int(item.total_amount_paise)),
                ]
            )
        table = Table(line_rows, colWidths=[62 * mm, 12 * mm, 24 * mm, 24 * mm, 24 * mm, 26 * mm])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B1428")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.extend(
            [
                table,
                Spacer(1, 5 * mm),
                Paragraph(f"Subtotal: {_inr(int(invoice.subtotal_paise))}", styles["Normal"]),
                Paragraph(f"Discount: {_inr(int(invoice.discount_paise))}", styles["Normal"]),
                Paragraph(f"Tax: {_inr(int(invoice.tax_amount_paise))}", styles["Normal"]),
                Paragraph(f"Total: {_inr(int(invoice.total_amount_paise))}", styles["Normal"]),
                Paragraph(f"Collected: {_inr(int(record['collected_paise']) + int(record['credited_paise']))}", styles["Normal"]),
                Paragraph(f"Outstanding: {_inr(int(record['outstanding_paise']))}", styles["Normal"]),
            ]
        )
        if invoice.notes:
            story.extend([Spacer(1, 4 * mm), Paragraph(f"Notes: {invoice.notes}", styles["Normal"])])
        if invoice.terms:
            story.append(Paragraph(f"Terms: {invoice.terms}", styles["Normal"]))
        document.build(story)
        return Response(
            content=buffer.getvalue(),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="invoice-{invoice.invoice_number}.pdf"'
            },
        )

    def _recompute_totals(self, invoice: Invoice, items: list[InvoiceItem]) -> None:
        subtotal = 0
        discount = 0
        tax = 0
        for item in items:
            net = int(item.quantity) * int(item.unit_price_paise) - int(item.discount_paise)
            if net < 0:
                raise APIError(
                    422,
                    "validation_error",
                    "Line discount cannot exceed the line subtotal.",
                    {"invoice_item_id": item.id},
                )
            if int(item.tax_rate_bps) > 0:
                item.tax_amount_paise = _round_half_up(net * int(item.tax_rate_bps), 10_000)
            if int(item.tax_amount_paise) < 0:
                raise APIError(
                    422,
                    "validation_error",
                    "Line tax cannot be negative.",
                    {"invoice_item_id": item.id},
                )
            item.total_amount_paise = net + int(item.tax_amount_paise)
            subtotal += net
            discount += int(item.discount_paise)
            tax += int(item.tax_amount_paise)
        invoice.subtotal_paise = subtotal
        invoice.discount_paise = discount
        invoice.tax_amount_paise = tax
        invoice.total_amount_paise = subtotal + tax

    def _existing_invoice_number(self, invoice_number: str) -> bool:
        return (
            self.db.scalar(
                select(Invoice.id).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.invoice_number == invoice_number,
                )
            )
            is not None
        )

    def create(self, payload: InvoiceCreateRequest) -> Invoice:
        if self._existing_invoice_number(payload.invoice_number):
            raise APIError(
                409,
                "invoice_number_exists",
                "An invoice with this number already exists.",
                {"invoice_number": payload.invoice_number},
            )
        if payload.idempotency_key:
            existing = self.db.scalar(
                select(Invoice.id).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.idempotency_key == payload.idempotency_key,
                )
            )
            if existing is not None:
                raise APIError(
                    409,
                    "idempotency_key_exists",
                    "An invoice with this idempotency key already exists.",
                    {"idempotency_key": payload.idempotency_key},
                )
        invoice = Invoice(
            id=payload.id or new_id(),
            merchant_id=self.merchant_id,
            invoice_number=payload.invoice_number,
            customer_reference=payload.customer_reference,
            customer_email=payload.customer_email,
            billing_address=payload.billing_address,
            gstin=payload.gstin,
            notes=payload.notes,
            terms=payload.terms,
            currency=payload.currency,
            idempotency_key=payload.idempotency_key,
            subtotal_paise=0,
            discount_paise=0,
            tax_amount_paise=0,
            total_amount_paise=0,
            invoice_status=(
                InvoiceStatus.SENT if payload.invoice_status == "sent" else InvoiceStatus.DRAFT
            ),
            issued_at=_normalize_datetime(payload.issued_at),
            due_at=_normalize_datetime(payload.due_at),
            paid_at=None,
            data_source=payload.data_source,
        )
        invoice.items = [self._build_item(invoice, item) for item in payload.items]
        self._recompute_totals(invoice, invoice.items)
        self.db.add(invoice)
        self.db.flush()
        self.events.record(
            self.db,
            "invoice.created",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "customer_reference": invoice.customer_reference,
                "total_amount_paise": int(invoice.total_amount_paise),
                "data_source": _status_value(invoice.data_source),
            },
        )
        return invoice

    def _build_item(self, invoice: Invoice, payload: InvoiceCreateItem) -> InvoiceItem:
        return InvoiceItem(
            id=new_id(),
            merchant_id=self.merchant_id,
            invoice_id=invoice.id,
            description=payload.description,
            quantity=int(payload.quantity),
            unit_price_paise=int(payload.unit_price_paise),
            discount_paise=int(payload.discount_paise),
            tax_rate_bps=int(payload.tax_rate_bps or 0),
            tax_amount_paise=int(payload.tax_amount_paise or 0),
            total_amount_paise=0,
        )

    def update(self, invoice_id: str, payload: InvoiceUpdateRequest) -> Invoice:
        invoice = self._require_invoice(invoice_id)
        supplied = payload.model_fields_set
        for field in (
            "customer_reference",
            "customer_email",
            "billing_address",
            "gstin",
            "notes",
            "terms",
        ):
            if field in supplied:
                setattr(invoice, field, getattr(payload, field))
        if "due_at" in supplied and payload.due_at is not None:
            invoice.due_at = _normalize_datetime(payload.due_at)
        if invoice.due_at < invoice.issued_at:
            raise APIError(
                422,
                "validation_error",
                "due_at must be after issued_at.",
                {"invoice_id": invoice.id},
            )
        items = self._item_rows([invoice.id]).get(invoice.id, [])
        if "items" in supplied and payload.items is not None:
            by_id = {item.id: item for item in items}
            for update in payload.items:
                item = by_id.get(update.id)
                if item is None:
                    raise APIError(
                        404,
                        "not_found",
                        "Invoice item was not found.",
                        {"id": update.id},
                    )
                for field in ("description", "quantity", "unit_price_paise", "discount_paise", "tax_amount_paise"):
                    value = getattr(update, field)
                    if value is not None:
                        setattr(item, field, int(value) if field not in {"description"} else value)
                if "tax_rate_bps" in update.model_fields_set:
                    item.tax_rate_bps = int(update.tax_rate_bps or 0)
        self._recompute_totals(invoice, items)
        self.events.record(
            self.db,
            "invoice.updated",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "total_amount_paise": int(invoice.total_amount_paise),
                "data_source": _status_value(invoice.data_source),
            },
        )
        return invoice

    def issue(self, invoice_id: str) -> Invoice:
        invoice = self._require_invoice(invoice_id)
        if invoice.invoice_status != InvoiceStatus.DRAFT:
            raise APIError(
                409,
                "invalid_invoice_state",
                "Only draft invoices can be issued.",
                {"status": _status_value(invoice.invoice_status)},
            )
        invoice.invoice_status = InvoiceStatus.SENT
        self.events.record(
            self.db,
            "invoice.issued",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "due_at": invoice.due_at.isoformat(),
                "data_source": _status_value(invoice.data_source),
            },
        )
        return invoice

    def cancel(self, invoice_id: str) -> Invoice:
        invoice = self._require_invoice(invoice_id)
        if invoice.invoice_status in {InvoiceStatus.CANCELLED, InvoiceStatus.PAID}:
            raise APIError(
                409,
                "invalid_invoice_state",
                "This invoice cannot be cancelled.",
                {"status": _status_value(invoice.invoice_status)},
            )
        invoice.invoice_status = InvoiceStatus.CANCELLED
        self.events.record(
            self.db,
            "invoice.cancelled",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "data_source": _status_value(invoice.data_source),
            },
        )
        return invoice

    def simulate_payment(self, invoice_id: str, payload: SimulatePaymentRequest) -> SimulatePaymentOut:
        invoice = self._require_invoice(invoice_id)
        if invoice.invoice_status in {InvoiceStatus.CANCELLED, InvoiceStatus.PAID}:
            raise APIError(
                409,
                "invalid_invoice_state",
                "This invoice cannot accept another payment.",
                {"status": _status_value(invoice.invoice_status)},
            )
        record = self._records([invoice])[0]
        outstanding = int(record["outstanding_paise"])
        if outstanding <= 0:
            raise APIError(
                409,
                "invoice_fully_collected",
                "The invoice has no outstanding amount.",
                {"invoice_id": invoice.id},
            )
        amount = int(payload.amount_paise) if payload.amount_paise is not None else outstanding
        if amount > outstanding:
            raise APIError(
                422,
                "validation_error",
                "Payment amount cannot exceed the outstanding invoice amount.",
                {"amount_paise": amount, "outstanding_paise": outstanding},
            )
        idempotency_key = payload.idempotency_key or f"allocation:{new_id()}"
        existing = self.db.scalar(
            select(InvoiceAllocation.id).where(
                InvoiceAllocation.merchant_id == self.merchant_id,
                InvoiceAllocation.invoice_id == invoice.id,
                InvoiceAllocation.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            raise APIError(
                409,
                "idempotency_key_exists",
                "A payment with this idempotency key is already allocated.",
                {"idempotency_key": idempotency_key},
            )
        now = utcnow()
        payment_id = payload.payment_reference or f"sim_pay_{new_id()[:12]}"
        transaction = Transaction(
            id=new_id(),
            merchant_id=self.merchant_id,
            payment_id=payment_id,
            order_id=invoice.invoice_number,
            customer_reference=invoice.customer_reference,
            amount_paise=amount,
            currency=invoice.currency,
            payment_method=payload.payment_method,
            payment_status=PaymentStatus.CAPTURED,
            fee_paise=0,
            gst_paise=0,
            captured_at=now,
            data_source=DataSource.SIMULATION,
        )
        self.db.add(transaction)
        self.db.flush()
        allocation = InvoiceAllocation(
            id=new_id(),
            merchant_id=self.merchant_id,
            invoice_id=invoice.id,
            transaction_id=transaction.id,
            amount_paise=amount,
            payment_reference=payment_id,
            payment_method=_status_value(payload.payment_method),
            idempotency_key=idempotency_key,
            data_source=DataSource.SIMULATION,
        )
        self.db.add(allocation)
        self.db.flush()
        self.events.record(
            self.db,
            "payment.captured",
            transaction.id,
            {
                "payment_id": payment_id,
                "order_id": invoice.invoice_number,
                "amount_paise": amount,
                "data_source": _status_value(DataSource.SIMULATION),
            },
        )
        self.events.record(
            self.db,
            "invoice.payment_allocated",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "payment_id": payment_id,
                "amount_paise": amount,
                "allocation_id": allocation.id,
                "data_source": _status_value(DataSource.SIMULATION),
            },
        )
        refreshed = self._records([invoice])[0]
        remaining = int(refreshed["outstanding_paise"])
        if remaining == 0:
            invoice.invoice_status = InvoiceStatus.PAID
            invoice.paid_at = now
            self.events.record(
                self.db,
                "invoice.paid",
                invoice.id,
                {
                    "invoice_number": invoice.invoice_number,
                    "payment_id": payment_id,
                    "total_amount_paise": int(invoice.total_amount_paise),
                    "data_source": _status_value(DataSource.SIMULATION),
                },
            )
        else:
            self.events.record(
                self.db,
                "invoice.updated",
                invoice.id,
                {
                    "invoice_number": invoice.invoice_number,
                    "payment_id": payment_id,
                    "outstanding_paise": remaining,
                    "data_source": _status_value(DataSource.SIMULATION),
                },
            )
        self.db.flush()
        return SimulatePaymentOut(
            invoice=self._detail(invoice),
            transaction_id=transaction.id,
            payment_id=payment_id,
            allocation_id=allocation.id,
            amount_paise=amount,
            outstanding_paise=remaining,
        )
