from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    PAYMENT_TRANSITIONS,
    REFUND_TRANSITIONS,
    DataSource,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
)
from app.core.errors import APIError
from app.models import (
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    InvoiceCreditAdjustment,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxAdjustment,
    Transaction,
)
from app.schemas.financial import RefundCreate
from app.schemas.refund_intelligence import (
    UNRECORDED_FAILURE,
    UNRECORDED_REASON,
    AgingBucketOut,
    CohortOut,
    FailedRefundRowOut,
    FailureItemOut,
    FailurePointOut,
    MerchantContextOut,
    PaymentMethodShareOut,
    ReasonItemOut,
    RefundAgingOut,
    RefundCreateIntelligent,
    RefundCustomerContextOut,
    RefundDetailOut,
    RefundEligibilityOut,
    RefundEvidenceOut,
    RefundFailRequest,
    RefundFailureOut,
    RefundFinancialImpactOut,
    RefundInvoiceAllocationOut,
    RefundCreditOut,
    RefundInvoiceLinkOut,
    RefundInvoiceOut,
    RefundMutationOut,
    RefundPageOut,
    RefundReasonOut,
    RefundRowOut,
    RefundSettlementOut,
    RefundSettlementsOut,
    RefundSummaryOut,
    RefundTimelineEntryOut,
    RefundTimelineOut,
    RefundTrendOut,
    TrendPointOut,
)
from app.services.dashboard import safe_bps
from app.services.financial import EventService, RefundService, conflict, not_found, utcnow
from app.services.tax_intelligence import create_refund_tax_adjustments

IST = ZoneInfo("Asia/Kolkata")
CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
MAX_RANGE_SPAN = timedelta(days=366)
MAX_EXPORT_ROWS = 20_000
MAX_TREND_POINTS = 400
CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
AGING_BUCKETS = (
    ("lt_1h", "Less than 1 hour", 0, 3600),
    ("1_6h", "1 to 6 hours", 3600, 6 * 3600),
    ("6_24h", "6 to 24 hours", 6 * 3600, 24 * 3600),
    ("1_3d", "1 to 3 days", 24 * 3600, 3 * 24 * 3600),
    ("gt_3d", "More than 3 days", 3 * 24 * 3600, None),
)
SORT_COLUMNS = {
    "created_at": "created_at",
    "initiated_at": "initiated_at",
    "processed_at": "processed_at",
    "status_updated_at": "status_updated_at",
    "amount_paise": "amount_paise",
    "captured_amount_paise": "captured_amount_paise",
    "refund_reference": "refund_reference",
    "payment_id": "payment_id",
    "refund_status": "refund_status",
    "refund_type": "refund_type",
    "deduction_status": "deduction_status",
    "processing_duration_seconds": "processing_duration_seconds",
    "id": "id",
}


@dataclass(frozen=True)
class RefundWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: str
    rate_basis: str
    granularity: str
    timezone: str = "Asia/Kolkata"


def _status_value(value: Any) -> str:
    return getattr(value, "value", str(value))


def _amount(value: Any) -> int:
    return int(value or 0)


def _normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _date_start(value: date) -> datetime:
    return datetime(value.year, value.month, value.day, tzinfo=IST).astimezone(timezone.utc)


def _date_end(value: date) -> datetime:
    return _date_start(value)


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
    local = bucket.astimezone(IST).replace(tzinfo=None)
    if granularity == "day":
        advanced = local + timedelta(days=1)
    elif granularity == "week":
        advanced = local + timedelta(days=7)
    else:
        year, month = _shift_month(local.year, local.month, 1)
        advanced = datetime(year, month, 1)
    return advanced.replace(tzinfo=IST).astimezone(timezone.utc)


def _bucket_label(bucket: datetime, granularity: str) -> str:
    local = bucket.astimezone(IST)
    if granularity == "week":
        return f"Week of {local.strftime('%b %d')}"
    if granularity == "month":
        return local.strftime("%b %Y")
    return local.strftime("%b %d")


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"} and not CSV_NUMERIC_PATTERN.fullmatch(text):
        return "'" + text
    return text


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
    return cleaned or "export"


def _allocate_refunds(amounts: list[int], total_refund: int) -> list[int]:
    remaining = max(0, total_refund)
    allocated: list[int] = []
    for amount in amounts:
        applied = min(max(0, amount), remaining)
        allocated.append(applied)
        remaining -= applied
    return allocated


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class RefundIntelligenceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()
        self.events = EventService()

    def resolve_window(self, query: Any) -> RefundWindow:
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
            return RefundWindow(
                "custom",
                "Custom range",
                start,
                end,
                query.date_basis,
                query.rate_basis,
                query.granularity,
            )
        if query.range_key is not None and (has_start or has_end):
            raise APIError(
                400,
                "invalid_range",
                "Named ranges cannot be combined with custom dates.",
                {"range": str(query.range_key)},
            )
        if query.range_key is None:
            local_today = _ist_midnight(now)
            return RefundWindow(
                "30d",
                "Last 30 days",
                local_today - timedelta(days=29),
                now,
                query.date_basis,
                query.rate_basis,
                query.granularity,
            )
        local_today = _ist_midnight(now)
        local = now.astimezone(IST)
        key = str(query.range_key)
        if key == "today":
            start, end, label = local_today, now, "Today"
        elif key == "yesterday":
            start, end, label = local_today - timedelta(days=1), local_today, "Yesterday"
        elif key == "this_month":
            start, end, label = datetime(local.year, local.month, 1, tzinfo=IST), now, "This month"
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
            start, end, label = now - timedelta(days=365), now, "Last 12 months"
        else:
            raise APIError(400, "invalid_range", "Invalid range.", {"range": key})
        return RefundWindow(key, label, start, end, query.date_basis, query.rate_basis, query.granularity)

    def _cohort(self, window: RefundWindow) -> CohortOut:
        return CohortOut(
            key=window.key,
            label=window.label,
            start=window.start,
            end=window.end,
            timezone=window.timezone,
        )

    def _date_column(self, window: RefundWindow) -> Any:
        if window.date_basis == "processed_at":
            return Refund.processed_at
        if window.date_basis == "status_updated_at":
            return func.coalesce(Refund.status_updated_at, Refund.created_at)
        return Refund.created_at

    def _base_statement(self, query: Any, window: RefundWindow) -> Any:
        date_column = self._date_column(window)
        stmt = (
            select(Refund, Transaction)
            .join(
                Transaction,
                sa.and_(
                    Transaction.id == Refund.transaction_id,
                    Transaction.merchant_id == Refund.merchant_id,
                ),
            )
            .where(
                Refund.merchant_id == self.merchant_id,
                date_column >= window.start,
                date_column < window.end,
            )
        )
        if query.refund_id:
            stmt = stmt.where(sa.or_(Refund.id == query.refund_id, Refund.refund_reference == query.refund_id))
        if query.refund_reference:
            stmt = stmt.where(Refund.refund_reference.ilike(_like(query.refund_reference), escape="\\"))
        for column, value in (
            (Transaction.payment_id, query.payment_id),
            (Transaction.order_id, query.order_reference),
            (Transaction.customer_reference, query.customer_reference),
        ):
            if value:
                stmt = stmt.where(column == value)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(
                sa.or_(
                    Refund.id.ilike(pattern, escape="\\"),
                    Refund.refund_reference.ilike(pattern, escape="\\"),
                    Refund.refund_reason.ilike(pattern, escape="\\"),
                    Transaction.payment_id.ilike(pattern, escape="\\"),
                    Transaction.order_id.ilike(pattern, escape="\\"),
                    Transaction.customer_reference.ilike(pattern, escape="\\"),
                )
            )
        if query.invoice_reference:
            pattern = _like(query.invoice_reference)
            invoice_exists = (
                select(InvoiceAllocation.id)
                .join(
                    Invoice,
                    sa.and_(
                        Invoice.id == InvoiceAllocation.invoice_id,
                        Invoice.merchant_id == InvoiceAllocation.merchant_id,
                    ),
                )
                .where(
                    InvoiceAllocation.merchant_id == self.merchant_id,
                    InvoiceAllocation.transaction_id == Refund.transaction_id,
                    Invoice.invoice_number.ilike(pattern, escape="\\"),
                )
                .exists()
            )
            stmt = stmt.where(invoice_exists)
        if query.settlement_reference:
            pattern = _like(query.settlement_reference)
            settlement_exists = (
                select(SettlementItem.id)
                .join(
                    Settlement,
                    sa.and_(
                        Settlement.id == SettlementItem.settlement_id,
                        Settlement.merchant_id == SettlementItem.merchant_id,
                    ),
                )
                .where(
                    SettlementItem.merchant_id == self.merchant_id,
                    SettlementItem.transaction_id == Refund.transaction_id,
                    Settlement.settlement_reference.ilike(pattern, escape="\\"),
                )
                .exists()
            )
            stmt = stmt.where(settlement_exists)
        if query.refund_status is not None:
            stmt = stmt.where(Refund.refund_status == query.refund_status)
        if query.refund_type is not None:
            stmt = stmt.where(Refund.refund_type == query.refund_type)
        if query.payment_method is not None:
            stmt = stmt.where(Transaction.payment_method == query.payment_method)
        if query.reason:
            stmt = stmt.where(Refund.refund_reason.ilike(_like(query.reason), escape="\\"))
        if query.min_amount_paise is not None:
            stmt = stmt.where(Refund.amount_paise >= query.min_amount_paise)
        if query.max_amount_paise is not None:
            stmt = stmt.where(Refund.amount_paise <= query.max_amount_paise)
        return stmt

    def _all_refunds(self, transaction_ids: list[str]) -> dict[str, list[Refund]]:
        if not transaction_ids:
            return {}
        rows = self.db.scalars(
            select(Refund)
            .where(
                Refund.merchant_id == self.merchant_id,
                Refund.transaction_id.in_(transaction_ids),
            )
            .order_by(sa.asc(Refund.created_at), sa.asc(Refund.id))
        ).all()
        grouped: dict[str, list[Refund]] = {}
        for refund in rows:
            grouped.setdefault(refund.transaction_id, []).append(refund)
        return grouped

    def _settlement_attribution(self, transaction_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not transaction_ids:
            return {}
        item_rows = self.db.execute(
            select(SettlementItem, Settlement)
            .join(
                Settlement,
                sa.and_(
                    Settlement.id == SettlementItem.settlement_id,
                    Settlement.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.transaction_id.in_(transaction_ids),
                SettlementItem.refund_paise > 0,
            )
            .order_by(
                sa.asc(func.coalesce(Settlement.updated_at, Settlement.settlement_date)),
                sa.asc(SettlementItem.created_at),
                sa.asc(SettlementItem.id),
            )
        ).all()
        if not item_rows:
            return {}
        processed: dict[str, list[Refund]] = {}
        for refund, _ in [
            (row.Refund, row.Transaction)
            for row in self.db.execute(
                select(Refund, Transaction)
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
                    Refund.refund_status == RefundStatus.PROCESSED,
                    Refund.processed_at.is_not(None),
                )
                .order_by(sa.asc(Refund.processed_at), sa.asc(Refund.id))
            ).all()
        ]:
            processed.setdefault(refund.transaction_id, []).append(refund)

        allocated: dict[str, int] = {}
        details: dict[str, dict[str, Any]] = {}
        item_totals: dict[str, int] = {}
        max_cutoff: dict[str, datetime] = {}
        for row in item_rows:
            item, settlement = row.SettlementItem, row.Settlement
            cutoff = settlement.updated_at or settlement.settlement_date
            item_totals[item.transaction_id] = item_totals.get(item.transaction_id, 0) + _amount(item.refund_paise)
            current_cutoff = max_cutoff.get(item.transaction_id)
            if current_cutoff is None or cutoff > current_cutoff:
                max_cutoff[item.transaction_id] = cutoff
            remaining = _amount(item.refund_paise)
            candidates = [
                refund
                for refund in processed.get(item.transaction_id, [])
                if refund.processed_at is not None and _normalize_datetime(refund.processed_at) <= cutoff
            ]
            for refund in candidates:
                if remaining <= 0:
                    break
                capacity = _amount(refund.amount_paise) - allocated.get(refund.id, 0)
                share = min(capacity, remaining)
                if share <= 0:
                    continue
                allocated[refund.id] = allocated.get(refund.id, 0) + share
                remaining -= share
                bucket = details.setdefault(
                    refund.id,
                    {
                        "deducted_amount_paise": 0,
                        "settlement_ids": [],
                        "allocations": [],
                        "remaining_unallocated_paise": 0,
                    },
                )
                bucket["deducted_amount_paise"] += share
                if settlement.id not in bucket["settlement_ids"]:
                    bucket["settlement_ids"].append(settlement.id)
                bucket["allocations"].append(
                    {
                        "item": item,
                        "settlement": settlement,
                        "allocated_paise": share,
                        "item_remaining_unallocated_paise": remaining,
                        "cutoff": cutoff,
                    }
                )

        result: dict[str, dict[str, Any]] = {}
        for transaction_id, refunds in processed.items():
            for refund in refunds:
                bucket = details.get(
                    refund.id,
                    {
                        "deducted_amount_paise": 0,
                        "settlement_ids": [],
                        "allocations": [],
                        "remaining_unallocated_paise": 0,
                    },
                )
                deducted = int(bucket["deducted_amount_paise"])
                amount = _amount(refund.amount_paise)
                item_total = item_totals.get(transaction_id, 0)
                if deducted > 0 and deducted >= amount:
                    status = "deducted_current"
                elif deducted > 0:
                    status = "requires_review"
                elif item_total > 0 and refund.processed_at is not None and refund.processed_at <= max_cutoff[transaction_id]:
                    status = "requires_review"
                elif item_total > 0:
                    status = "deducted_other"
                else:
                    status = "not_deducted"
                bucket["deduction_status"] = status
                bucket["remaining_unallocated_paise"] = max(0, amount - deducted)
                result[refund.id] = bucket
        return result

    def _invoice_reference_map(self, transaction_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not transaction_ids:
            return {}
        rows = self.db.execute(
            select(InvoiceAllocation, Invoice)
            .join(
                Invoice,
                sa.and_(
                    Invoice.id == InvoiceAllocation.invoice_id,
                    Invoice.merchant_id == InvoiceAllocation.merchant_id,
                ),
            )
            .where(
                InvoiceAllocation.merchant_id == self.merchant_id,
                InvoiceAllocation.transaction_id.in_(transaction_ids),
            )
            .order_by(sa.asc(InvoiceAllocation.created_at), sa.asc(InvoiceAllocation.id))
        ).all()
        result: dict[str, dict[str, Any]] = {}
        for row in rows:
            allocation, invoice = row.InvoiceAllocation, row.Invoice
            bucket = result.setdefault(
                allocation.transaction_id,
                {"references": [], "invoice": invoice, "allocations": []},
            )
            if invoice.invoice_number not in bucket["references"]:
                bucket["references"].append(invoice.invoice_number)
            bucket["allocations"].append((allocation, invoice))
        return result

    def _effective_type(self, refund: Refund, all_rows: list[Refund], captured: int) -> str:
        if refund.refund_type in {"full", "partial"}:
            return str(refund.refund_type)
        processed = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PENDING
        )
        available = max(0, captured - processed - pending)
        return "full" if _amount(refund.amount_paise) >= available else "partial"

    def _make_record(
        self,
        refund: Refund,
        transaction: Transaction,
        all_rows: list[Refund],
        deductions: dict[str, dict[str, Any]],
        invoice_map: dict[str, dict[str, Any]],
        window: RefundWindow | None = None,
    ) -> dict[str, Any]:
        previous_processed = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PROCESSED
        )
        other_pending = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PENDING
        )
        current_reservation = _amount(refund.amount_paise) if refund.refund_status == RefundStatus.PENDING else 0
        remaining = max(
            0,
            _amount(transaction.amount_paise) - previous_processed - other_pending - current_reservation,
        )
        deduction = deductions.get(
            refund.id,
            {
                "deduction_status": "not_deducted",
                "deducted_amount_paise": 0,
                "remaining_unallocated_paise": 0,
                "allocations": [],
                "settlement_ids": [],
            },
        )
        duration: int | None = None
        if refund.processed_at is not None:
            duration = max(0, int((refund.processed_at - refund.initiated_at).total_seconds()))
        if window is not None and window.date_basis == "processed_at":
            date_value = refund.processed_at
        elif window is not None and window.date_basis == "status_updated_at":
            date_value = refund.status_updated_at or refund.created_at
        else:
            date_value = refund.created_at
        invoice = invoice_map.get(transaction.id, {})
        settlement_refs = sorted(
            {
                str(allocation["settlement"].settlement_reference)
                for allocation in deductions.get(refund.id, {}).get("allocations", [])
            }
        )
        return {
            "refund": refund,
            "transaction": transaction,
            "id": refund.id,
            "merchant_id": refund.merchant_id,
            "transaction_id": refund.transaction_id,
            "refund_reference": refund.refund_reference,
            "payment_id": transaction.payment_id,
            "order_reference": transaction.order_id,
            "customer_reference": transaction.customer_reference,
            "invoice_reference": invoice["references"][0] if invoice.get("references") else None,
            "settlement_references": settlement_refs,
            "amount_paise": _amount(refund.amount_paise),
            "currency": transaction.currency,
            "payment_method": transaction.payment_method,
            "payment_status": transaction.payment_status,
            "refund_status": refund.refund_status,
            "refund_type": refund.refund_type,
            "effective_refund_type": self._effective_type(refund, all_rows, _amount(transaction.amount_paise)),
            "refund_reason": refund.refund_reason,
            "failure_reason": refund.failure_reason,
            "initiated_at": refund.initiated_at,
            "processed_at": refund.processed_at,
            "status_updated_at": refund.status_updated_at,
            "created_at": refund.created_at,
            "data_source": refund.data_source,
            "captured_amount_paise": _amount(transaction.amount_paise),
            "previously_refunded_paise": previous_processed,
            "remaining_refundable_paise": remaining,
            "transaction_processed_refund_paise": previous_processed + (_amount(refund.amount_paise) if refund.refund_status == RefundStatus.PROCESSED else 0),
            "transaction_pending_reservation_paise": other_pending + current_reservation,
            "processing_duration_seconds": duration,
            "deduction_status": deduction["deduction_status"],
            "deducted_amount_paise": _amount(deduction["deducted_amount_paise"]),
            "deduction": deduction,
            "date_value": date_value,
            "captured_at": transaction.captured_at,
            "fee_paise": _amount(transaction.fee_paise),
            "gst_paise": _amount(transaction.gst_paise),
            "net_paise": _amount(transaction.amount_paise) - _amount(transaction.fee_paise) - _amount(transaction.gst_paise),
        }

    def _records_from_pairs(
        self,
        pairs: list[tuple[Refund, Transaction]],
        window: RefundWindow | None = None,
    ) -> list[dict[str, Any]]:
        if not pairs:
            return []
        transaction_ids = sorted({transaction.id for _, transaction in pairs})
        all_refunds = self._all_refunds(transaction_ids)
        deductions = self._settlement_attribution(transaction_ids)
        invoice_map = self._invoice_reference_map(transaction_ids)
        return [
            self._make_record(refund, transaction, all_refunds.get(transaction.id, []), deductions, invoice_map, window)
            for refund, transaction in pairs
        ]

    def _cohort_records(self, query: Any, window: RefundWindow) -> list[dict[str, Any]]:
        rows = self.db.execute(self._base_statement(query, window)).all()
        pairs = [(row.Refund, row.Transaction) for row in rows]
        return self._records_from_pairs(pairs, window)

    def _captured_records(self, window: RefundWindow) -> list[dict[str, Any]]:
        date_column = func.coalesce(Transaction.captured_at, Transaction.created_at)
        rows = self.db.scalars(
            select(Transaction).where(
                Transaction.merchant_id == self.merchant_id,
                Transaction.payment_status.in_(tuple(CAPTURED_STATUSES)),
                date_column >= window.start,
                date_column < window.end,
            )
        ).all()
        return [
            {
                "transaction_id": transaction.id,
                "amount_paise": _amount(transaction.amount_paise),
                "date_value": transaction.captured_at or transaction.created_at,
            }
            for transaction in rows
        ]

    def _summary_values(self, records: list[dict[str, Any]], captured: list[dict[str, Any]], rate_basis: str) -> dict[str, int]:
        processed = [record for record in records if record["refund_status"] == RefundStatus.PROCESSED]
        pending = [record for record in records if record["refund_status"] == RefundStatus.PENDING]
        failed = [record for record in records if record["refund_status"] == RefundStatus.FAILED]
        processed_amount = sum(record["amount_paise"] for record in processed)
        pending_amount = sum(record["amount_paise"] for record in pending)
        failed_amount = sum(record["amount_paise"] for record in failed)
        durations = [record["processing_duration_seconds"] for record in processed if record["processing_duration_seconds"] is not None]
        captured_amount = sum(record["amount_paise"] for record in captured)
        captured_ids = {record["transaction_id"] for record in captured}
        attributable_amount = sum(
            record["transaction_processed_refund_paise"]
            for record in records
            if record["transaction_id"] in captured_ids and record["refund_status"] == RefundStatus.PROCESSED
        )
        seen: set[str] = set()
        attributable_ids = 0
        for record in processed:
            if record["transaction_id"] in captured_ids and record["transaction_id"] not in seen:
                seen.add(record["transaction_id"])
                attributable_ids += 1
        amount_rate = safe_bps(attributable_amount, captured_amount)
        count_rate = safe_bps(attributable_ids, len(captured_ids))
        full_count = sum(1 for record in records if record["effective_refund_type"] == "full")
        partial_count = sum(1 for record in records if record["effective_refund_type"] == "partial")
        deduction_count = sum(1 for record in processed if record["deduction_status"] == "deducted_current")
        unallocated_count = sum(1 for record in processed if record["deducted_amount_paise"] < record["amount_paise"])
        return {
            "processed_refund_amount_paise": processed_amount,
            "processed_refund_count": len(processed),
            "pending_refund_amount_paise": pending_amount,
            "pending_refund_count": len(pending),
            "refund_rate_bps": amount_rate if rate_basis == "amount" else count_rate,
            "amount_refund_rate_bps": amount_rate,
            "count_refund_rate_bps": count_rate,
            "request_count": len(records),
            "failed_refund_count": len(failed),
            "failed_refund_amount_paise": failed_amount,
            "full_refund_count": full_count,
            "partial_refund_count": partial_count,
            "average_processed_refund_amount_paise": processed_amount // len(processed) if processed else 0,
            "average_processing_duration_seconds": sum(durations) // len(durations) if durations else 0,
            "unique_refunded_payment_count": len({record["transaction_id"] for record in processed}),
            "settlement_deduction_count": deduction_count,
            "unallocated_deduction_count": unallocated_count,
            "net_captured_revenue_paise": captured_amount - attributable_amount,
            "captured_revenue_paise": captured_amount,
            "captured_payment_count": len(captured_ids),
        }

    def summary(self, query: Any) -> RefundSummaryOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        captured = self._captured_records(window)
        values = self._summary_values(records, captured, window.rate_basis)
        return RefundSummaryOut(
            cohort=self._cohort(window),
            date_basis=window.date_basis,
            rate_basis=window.rate_basis,
            kpis={
                "processed_refund_amount_paise": values["processed_refund_amount_paise"],
                "processed_refund_count": values["processed_refund_count"],
                "pending_refund_amount_paise": values["pending_refund_amount_paise"],
                "refund_rate_bps": values["refund_rate_bps"],
            },
            metrics=values,
            generated_at=utcnow(),
        )

    def trends(self, query: Any) -> RefundTrendOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        captured = self._captured_records(window)
        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, window.granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, window.granularity)
        points: list[TrendPointOut] = []
        for bucket in buckets:
            end = _next_bucket(bucket, window.granularity)
            bucket_records = [
                record
                for record in records
                if record["date_value"] is not None and bucket <= _normalize_datetime(record["date_value"]) < end
            ]
            bucket_captured = [
                record
                for record in captured
                if record["date_value"] is not None and bucket <= _normalize_datetime(record["date_value"]) < end
            ]
            processed = [record for record in bucket_records if record["refund_status"] == RefundStatus.PROCESSED]
            processed_amount = sum(record["amount_paise"] for record in processed)
            captured_amount = sum(record["amount_paise"] for record in bucket_captured)
            captured_ids = {record["transaction_id"] for record in bucket_captured}
            processed_ids = {record["transaction_id"] for record in processed if record["transaction_id"] in captured_ids}
            durations = [
                record["processing_duration_seconds"]
                for record in processed
                if record["processing_duration_seconds"] is not None
            ]
            amount_rate = safe_bps(processed_amount, captured_amount)
            count_rate = safe_bps(len(processed_ids), len(captured_ids))
            points.append(
                TrendPointOut(
                    start=bucket,
                    label=_bucket_label(bucket, window.granularity),
                    processed_refund_amount_paise=processed_amount,
                    request_count=len(bucket_records),
                    processed_refund_count=len(processed),
                    failed_refund_count=sum(
                        1 for record in bucket_records if record["refund_status"] == RefundStatus.FAILED
                    ),
                    pending_refund_count=sum(
                        1 for record in bucket_records if record["refund_status"] == RefundStatus.PENDING
                    ),
                    refund_rate_bps=amount_rate if window.rate_basis == "amount" else count_rate,
                    amount_refund_rate_bps=amount_rate,
                    count_refund_rate_bps=count_rate,
                    average_processing_duration_seconds=sum(durations) // len(durations) if durations else 0,
                    full_refund_count=sum(
                        1 for record in bucket_records if record["effective_refund_type"] == "full"
                    ),
                    partial_refund_count=sum(
                        1 for record in bucket_records if record["effective_refund_type"] == "partial"
                    ),
                )
            )
        return RefundTrendOut(
            cohort=self._cohort(window),
            date_basis=window.date_basis,
            rate_basis=window.rate_basis,
            granularity=window.granularity,
            points=points,
            generated_at=utcnow(),
        )

    def reasons(self, query: Any) -> RefundReasonOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for record in records:
            key = record["refund_reason"].strip() or UNRECORDED_REASON
            grouped.setdefault(key, []).append(record)
        items: list[ReasonItemOut] = []
        for label, rows in grouped.items():
            methods: dict[str, list[dict[str, Any]]] = {}
            for row in rows:
                method = _status_value(row["payment_method"])
                methods.setdefault(method, []).append(row)
            items.append(
                ReasonItemOut(
                    key=label,
                    label=label,
                    count=len(rows),
                    processed_amount_paise=sum(
                        row["amount_paise"] for row in rows if row["refund_status"] == RefundStatus.PROCESSED
                    ),
                    share_bps=safe_bps(len(rows), len(records)),
                    average_amount_paise=sum(row["amount_paise"] for row in rows) // len(rows),
                    payment_methods=[
                        PaymentMethodShareOut(
                            payment_method=method,
                            count=len(method_rows),
                            amount_paise=sum(row["amount_paise"] for row in method_rows),
                            share_bps=safe_bps(len(method_rows), len(rows)),
                        )
                        for method, method_rows in sorted(methods.items())
                    ],
                )
            )
        items.sort(key=lambda item: (-item.count, item.label))
        return RefundReasonOut(
            cohort=self._cohort(window),
            items=items,
            request_count=len(records),
            note="Reasons are taken from recorded refund records; blank reasons are labelled as unrecorded.",
            generated_at=utcnow(),
        )

    def failures(self, query: Any) -> RefundFailureOut:
        window = self.resolve_window(query)
        records = [
            record
            for record in self._cohort_records(query, window)
            if record["refund_status"] == RefundStatus.FAILED
        ]
        grouped: dict[str, list[dict[str, Any]]] = {}
        for record in records:
            key = (record["failure_reason"] or "").strip() or UNRECORDED_FAILURE
            grouped.setdefault(key, []).append(record)
        items = [
            FailureItemOut(
                key=label,
                label=label,
                count=len(rows),
                amount_paise=sum(row["amount_paise"] for row in rows),
                share_bps=safe_bps(len(rows), len(records)),
            )
            for label, rows in grouped.items()
        ]
        items.sort(key=lambda item: (-item.count, item.label))
        trend_map: dict[datetime, dict[str, int]] = {}
        for record in records:
            if record["date_value"] is None:
                continue
            bucket = _align_bucket(_normalize_datetime(record["date_value"]), window.granularity)
            values = trend_map.setdefault(bucket, {"count": 0, "amount_paise": 0})
            values["count"] += 1
            values["amount_paise"] += record["amount_paise"]
        trend = [
            FailurePointOut(
                start=bucket,
                label=_bucket_label(bucket, window.granularity),
                count=values["count"],
                amount_paise=values["amount_paise"],
            )
            for bucket, values in sorted(trend_map.items())
        ]
        recent = sorted(
            records,
            key=lambda record: (record["status_updated_at"] or record["initiated_at"], record["id"]),
            reverse=True,
        )[:10]
        return RefundFailureOut(
            cohort=self._cohort(window),
            total_failed_count=len(records),
            failed_amount_paise=sum(record["amount_paise"] for record in records),
            items=items,
            trend=trend,
            recent_failed=[
                FailedRefundRowOut(
                    id=record["id"],
                    refund_reference=record["refund_reference"],
                    payment_id=record["payment_id"],
                    order_reference=record["order_reference"],
                    amount_paise=record["amount_paise"],
                    refund_reason=record["refund_reason"],
                    failure_reason=record["failure_reason"] or UNRECORDED_FAILURE,
                    initiated_at=record["initiated_at"],
                    status_updated_at=record["status_updated_at"],
                )
                for record in recent
            ],
            note="Failure reasons are recorded locally; no gateway failure codes are fabricated.",
            generated_at=utcnow(),
        )

    def aging(self, query: Any) -> RefundAgingOut:
        window = self.resolve_window(query)
        records = [
            record
            for record in self._cohort_records(query, window)
            if record["refund_status"] == RefundStatus.PENDING
        ]
        now = utcnow()
        ages = [
            (record, max(0, int((now - record["initiated_at"]).total_seconds())))
            for record in records
        ]
        buckets = []
        for key, label, lower, upper in AGING_BUCKETS:
            matched = [
                (record, age)
                for record, age in ages
                if age >= lower and (upper is None or age < upper)
            ]
            buckets.append(
                AgingBucketOut(
                    key=key,
                    label=label,
                    count=len(matched),
                    amount_paise=sum(record["amount_paise"] for record, _ in matched),
                )
            )
        oldest = max(ages, key=lambda item: (item[1], item[0]["id"]), default=None)
        return RefundAgingOut(
            cohort=self._cohort(window),
            buckets=buckets,
            pending_count=len(records),
            pending_amount_paise=sum(record["amount_paise"] for record in records),
            oldest_refund_id=oldest[0]["id"] if oldest else None,
            oldest_age_seconds=oldest[1] if oldest else 0,
            average_age_seconds=sum(age for _, age in ages) // len(ages) if ages else 0,
            generated_at=now,
        )

    def _sort_value(self, record: dict[str, Any], sort_by: str) -> Any:
        if sort_by not in SORT_COLUMNS:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": sort_by, "allowed": sorted(SORT_COLUMNS)},
            )
        value = record[SORT_COLUMNS[sort_by]]
        if hasattr(value, "value"):
            return str(value.value)
        return value

    def _ordered_records(self, records: list[dict[str, Any]], query: Any) -> list[dict[str, Any]]:
        ordered = sorted(records, key=lambda record: record["id"])
        ordered.sort(
            key=lambda record: (
                self._sort_value(record, query.sort_by) is None,
                self._sort_value(record, query.sort_by),
            ),
            reverse=query.sort_order == "desc",
        )
        return ordered

    def _row_out(self, record: dict[str, Any]) -> RefundRowOut:
        return RefundRowOut.model_validate(
            {key: value for key, value in record.items() if key in RefundRowOut.model_fields}
        )

    def explorer(self, query: Any) -> RefundPageOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        if query.deduction_status is not None:
            records = [record for record in records if record["deduction_status"] == query.deduction_status]
        ordered = self._ordered_records(records, query)
        total = len(ordered)
        start = (query.page - 1) * query.page_size
        page_rows = ordered[start : start + query.page_size]
        return RefundPageOut(
            items=[self._row_out(record) for record in page_rows],
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def export_rows(self, query: Any) -> Response:
        export_query = query.model_copy(update={"page": 1, "page_size": MAX_EXPORT_ROWS + 1})
        window = self.resolve_window(export_query)
        records = self._cohort_records(export_query, window)
        if export_query.deduction_status is not None:
            records = [record for record in records if record["deduction_status"] == export_query.deduction_status]
        ordered = self._ordered_records(records, export_query)
        if len(ordered) > MAX_EXPORT_ROWS:
            raise APIError(
                400,
                "export_too_large",
                "The export exceeds the 20000 row limit. Narrow the filters and retry.",
                {"max_rows": MAX_EXPORT_ROWS},
            )
        header = [
            "refund_id",
            "merchant_id",
            "transaction_id",
            "refund_reference",
            "payment_id",
            "order_reference",
            "customer_reference",
            "invoice_reference",
            "settlement_references",
            "amount_paise",
            "amount_inr",
            "currency",
            "refund_status",
            "refund_type",
            "refund_reason",
            "failure_reason",
            "payment_method",
            "payment_status",
            "captured_amount_paise",
            "previously_refunded_paise",
            "remaining_refundable_paise",
            "processing_duration_seconds",
            "deduction_status",
            "deducted_amount_paise",
            "initiated_at",
            "processed_at",
            "status_updated_at",
            "created_at",
            "data_source",
        ]
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        for record in ordered:
            writer.writerow(
                [
                    _csv_cell(value)
                    for value in [
                        record["id"],
                        record["merchant_id"],
                        record["transaction_id"],
                        record["refund_reference"],
                        record["payment_id"],
                        record["order_reference"],
                        record["customer_reference"],
                        record["invoice_reference"],
                        "|".join(record["settlement_references"]),
                        record["amount_paise"],
                        f"{record['amount_paise'] // 100}.{record['amount_paise'] % 100:02d}",
                        record["currency"],
                        _status_value(record["refund_status"]),
                        record["effective_refund_type"],
                        record["refund_reason"],
                        record["failure_reason"],
                        _status_value(record["payment_method"]),
                        _status_value(record["payment_status"]),
                        record["captured_amount_paise"],
                        record["previously_refunded_paise"],
                        record["remaining_refundable_paise"],
                        record["processing_duration_seconds"],
                        record["deduction_status"],
                        record["deducted_amount_paise"],
                        record["initiated_at"],
                        record["processed_at"],
                        record["status_updated_at"],
                        record["created_at"],
                        _status_value(record["data_source"]),
                    ]
                ]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{_safe_filename("refund_explorer")}.csv"'},
        )

    def _require_refund(self, refund_id: str) -> tuple[Refund, Transaction]:
        row = self.db.execute(
            select(Refund, Transaction)
            .join(
                Transaction,
                sa.and_(
                    Transaction.id == Refund.transaction_id,
                    Transaction.merchant_id == Refund.merchant_id,
                ),
            )
            .where(
                Refund.merchant_id == self.merchant_id,
                sa.or_(Refund.id == refund_id, Refund.refund_reference == refund_id),
            )
        ).first()
        if row is None:
            raise not_found("Refund", refund_id)
        return row.Refund, row.Transaction

    def detail(self, refund_id: str) -> RefundDetailOut:
        refund, transaction = self._require_refund(refund_id)
        record = self._records_from_pairs([(refund, transaction)])[0]
        invoice = record["invoice_reference"]
        customer = self.db.scalar(
            select(Invoice).where(
                Invoice.merchant_id == self.merchant_id,
                Invoice.invoice_number == invoice,
            )
        ) if invoice else None
        associated = len(self._all_refunds([transaction.id]).get(transaction.id, []))
        payload = {key: value for key, value in record.items() if key in RefundDetailOut.model_fields}
        payload.update(
            {
                "customer_context": RefundCustomerContextOut(
                    customer_reference=transaction.customer_reference,
                    email=customer.customer_email if customer else None,
                    gstin=customer.gstin if customer else None,
                    invoice_reference=invoice,
                ),
                "merchant_context": MerchantContextOut(merchant_id=self.merchant_id, currency=transaction.currency),
                "current_refund_status": transaction.payment_status,
                "associated_refund_count": associated,
                "data_freshness_at": utcnow(),
            }
        )
        return RefundDetailOut.model_validate(payload)

    def timeline(self, refund_id: str) -> RefundTimelineOut:
        refund, transaction = self._require_refund(refund_id)
        entity_ids = [refund.id, transaction.id, transaction.payment_id, transaction.order_id]
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_(entity_ids),
            )
            .order_by(sa.desc(FinancialEvent.occurred_at), sa.desc(FinancialEvent.sequence_number))
        ).all()
        items: list[RefundTimelineEntryOut] = []
        seen: set[str] = set()
        for event in events:
            payload = event.payload or {}
            if event.entity_id != refund.id and (
                payload.get("refund_id") != refund.id
                and payload.get("refund_reference") != refund.refund_reference
            ):
                continue
            seen.add(event.event_id)
            items.append(
                RefundTimelineEntryOut(
                    id=event.event_id,
                    event_type=event.event_type,
                    title=event.event_type.replace(".", " ").replace("_", " ").title(),
                    description=json.dumps(payload, sort_keys=True, default=str),
                    occurred_at=event.occurred_at,
                    entity_id=event.entity_id,
                    source="persisted_event",
                    data_source="synthetic",
                    recorded=True,
                )
            )
        anchors = [
            ("created", "Refund record created", refund.created_at),
            ("initiated", "Refund initiated", refund.initiated_at),
            ("status_updated", "Refund status updated", refund.status_updated_at),
            (
                "processed",
                "Refund processed",
                refund.processed_at,
            )
            if refund.refund_status == RefundStatus.PROCESSED
            else (
                "failed",
                "Refund failed",
                refund.status_updated_at,
            )
            if refund.refund_status == RefundStatus.FAILED
            else (
                "status_updated",
                "Refund status updated",
                refund.status_updated_at,
            ),
        ]
        for key, title, moment in anchors:
            if moment is None:
                continue
            anchor_id = f"{refund.id}-recorded-{key}"
            if anchor_id in seen:
                continue
            seen.add(anchor_id)
            items.append(
                RefundTimelineEntryOut(
                    id=anchor_id,
                    event_type=f"refund.{key}",
                    title=title,
                    description="Timestamp recorded on the refund record.",
                    occurred_at=moment,
                    entity_id=refund.id,
                    source="recorded_timestamp",
                    data_source=_status_value(refund.data_source),
                    recorded=True,
                )
            )
        items.sort(
            key=lambda item: (
                item.occurred_at is None,
                -(item.occurred_at.timestamp() if item.occurred_at is not None else 0),
                item.event_type,
                item.id,
            )
        )
        return RefundTimelineOut(
            refund_id=refund.id,
            items=items,
            total=len(items),
            note="Timeline contains persisted financial events and timestamps recorded on financial records only.",
        )

    def financial_impact(self, refund_id: str) -> RefundFinancialImpactOut:
        refund, transaction = self._require_refund(refund_id)
        record = self._records_from_pairs([(refund, transaction)])[0]
        all_rows = self._all_refunds([transaction.id]).get(transaction.id, [])
        processing = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            _amount(row.amount_paise)
            for row in all_rows
            if row.id != refund.id and row.refund_status == RefundStatus.PENDING
        )
        if refund.refund_status == RefundStatus.PENDING:
            pending += _amount(refund.amount_paise)
        captured = _amount(transaction.amount_paise)
        current = _amount(refund.amount_paise)
        remaining = max(0, captured - processing - pending - (current if refund.refund_status == RefundStatus.PROCESSED else 0))
        references = (refund.id, refund.refund_reference)
        adjustments = self.db.scalars(
            select(SettlementAdjustment).where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                SettlementAdjustment.reference.in_(references),
            )
        ).all()
        tax_adjustment_rows = self.db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == self.merchant_id,
                TaxAdjustment.refund_id == refund.id,
            )
        ).all()
        fee_reversal = sum(_amount(adjustment.signed_amount_paise) for adjustment in adjustments) if adjustments else None
        tax_adjustment = (
            sum(_amount(adjustment.total_tax_paise) for adjustment in tax_adjustment_rows)
            if tax_adjustment_rows
            else None
        )
        deduction = _amount(record["deducted_amount_paise"])
        estimated = current if refund.refund_status == RefundStatus.PROCESSED and deduction == 0 else 0
        notes = [
            "Fee reversals and tax adjustments are shown only when matching records exist.",
            "Estimated future deduction is an estimate and is not a recorded settlement transaction.",
        ]
        if tax_adjustment is None:
            notes.append("No recorded tax adjustment exists for this refund; no tax impact is inferred.")
        if record["deduction_status"] != "deducted_current":
            notes.append("No unique settlement refund linkage exists; deduction status is derived from settlement items.")
        return RefundFinancialImpactOut(
            refund_id=refund.id,
            original_captured_paise=captured,
            processing_fee_paise=_amount(transaction.fee_paise),
            processing_gst_paise=_amount(transaction.gst_paise),
            current_refund_amount_paise=current,
            previous_processed_refund_paise=processing,
            current_pending_reservation_paise=pending,
            remaining_refundable_paise=remaining,
            net_captured_paise=captured - processing - current,
            fee_reversal_paise=fee_reversal,
            tax_adjustment_paise=tax_adjustment,
            fee_reversal_available=fee_reversal is not None,
            tax_adjustment_available=tax_adjustment is not None,
            settlement_deduction_paise=deduction,
            estimated_future_deduction_paise=estimated,
            deduction_status=record["deduction_status"],
            notes=notes,
        )

    def settlements(self, refund_id: str) -> RefundSettlementsOut:
        refund, transaction = self._require_refund(refund_id)
        attribution = self._settlement_attribution([transaction.id]).get(refund.id)
        items: list[RefundSettlementOut] = []
        if attribution is not None:
            for allocation in attribution["allocations"]:
                item, settlement = allocation["item"], allocation["settlement"]
                duplicates = self.db.scalar(
                    select(func.count(SettlementItem.id)).where(
                        SettlementItem.merchant_id == self.merchant_id,
                        SettlementItem.settlement_id == settlement.id,
                        SettlementItem.transaction_id == transaction.id,
                    )
                )
                items.append(
                    RefundSettlementOut(
                        settlement_id=settlement.id,
                        settlement_reference=settlement.settlement_reference,
                        settlement_status=settlement.settlement_status,
                        item_id=item.id,
                        payment_allocation_refund_paise=_amount(item.refund_paise),
                        deduction_amount_paise=int(allocation["allocated_paise"]),
                        deduction_timestamp=settlement.updated_at or settlement.settlement_date,
                        remaining_unallocated_paise=int(allocation["item_remaining_unallocated_paise"]),
                        payout_date=settlement.settlement_date,
                        utr_reference=settlement.utr_reference,
                        duplicate_prevention_evidence=bool(duplicates == 1),
                        deduction_status=attribution["deduction_status"],
                        detail_url=f"/api/v1/settlements/{settlement.id}",
                    )
                )
        return RefundSettlementsOut(
            refund_id=refund.id,
            items=items,
            total=len(items),
            deducted_amount_paise=_amount(attribution["deducted_amount_paise"]) if attribution else 0,
            remaining_unallocated_paise=_amount(attribution["remaining_unallocated_paise"]) if attribution else 0,
            note="Deductions are derived from settlement item refund_paise and recorded refund timestamps; no refund-settlement table exists.",
        )

    def invoice(self, refund_id: str) -> RefundInvoiceOut:
        refund, transaction = self._require_refund(refund_id)
        allocations = self.db.scalars(
            select(InvoiceAllocation)
            .where(
                InvoiceAllocation.merchant_id == self.merchant_id,
                InvoiceAllocation.transaction_id == transaction.id,
            )
            .order_by(sa.asc(InvoiceAllocation.created_at), sa.asc(InvoiceAllocation.id))
        ).all()
        if not allocations:
            return RefundInvoiceOut(
                refund_id=refund.id,
                invoice=None,
                allocations=[],
                credits=[],
                note="No invoice is explicitly linked to this payment through an invoice allocation.",
            )
        invoice_ids = sorted({allocation.invoice_id for allocation in allocations})
        invoices = {
            invoice.id: invoice
            for invoice in self.db.scalars(
                select(Invoice).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.id.in_(invoice_ids),
                )
            ).all()
        }
        credits = self.db.scalars(
            select(InvoiceCreditAdjustment)
            .where(
                InvoiceCreditAdjustment.merchant_id == self.merchant_id,
                InvoiceCreditAdjustment.invoice_id.in_(invoice_ids),
            )
            .order_by(sa.asc(InvoiceCreditAdjustment.created_at), sa.asc(InvoiceCreditAdjustment.id))
        ).all()
        processed = sum(
            _amount(row.amount_paise)
            for row in self._all_refunds([transaction.id]).get(transaction.id, [])
            if row.refund_status == RefundStatus.PROCESSED
        )
        amounts = [_amount(allocation.amount_paise) for allocation in allocations]
        allocated_refunds = _allocate_refunds(amounts, processed)
        refunded = sum(allocated_refunds)
        allocation_rows = [
            RefundInvoiceAllocationOut(
                id=allocation.id,
                invoice_id=allocation.invoice_id,
                transaction_id=allocation.transaction_id,
                amount_paise=_amount(allocation.amount_paise),
                refunded_amount_paise=allocated_refunds[index],
                created_at=allocation.created_at,
            )
            for index, allocation in enumerate(allocations)
        ]
        primary = invoices.get(allocations[0].invoice_id)
        link = None
        if primary is not None:
            paid = sum(
                max(0, amount - refunded_for_allocation)
                for amount, refunded_for_allocation in zip(amounts, allocated_refunds)
            )
            credited = sum(
                _amount(credit.amount_paise) for credit in credits if credit.invoice_id == primary.id
            )
            link = RefundInvoiceLinkOut(
                id=primary.id,
                invoice_number=primary.invoice_number,
                customer_reference=primary.customer_reference,
                invoice_status=_status_value(primary.invoice_status),
                total_amount_paise=_amount(primary.total_amount_paise),
                collected_paise=paid,
                credited_paise=credited,
                refunded_amount_paise=refunded,
                outstanding_paise=max(0, _amount(primary.total_amount_paise) - paid - credited),
                issued_at=primary.issued_at,
                due_at=primary.due_at,
                paid_at=primary.paid_at,
            )
        return RefundInvoiceOut(
            refund_id=refund.id,
            invoice=link,
            allocations=allocation_rows,
            credits=[
                RefundCreditOut(
                    id=credit.id,
                    invoice_id=credit.invoice_id,
                    amount_paise=_amount(credit.amount_paise),
                    reason=credit.reason,
                    created_at=credit.created_at,
                    data_source=credit.data_source,
                )
                for credit in credits
            ],
            note="Invoices are linked only by recorded invoice allocations. Processed refunds are allocated to allocations in creation order and never double-counted; refunds do not reopen or rewrite invoices.",
        )

    def evidence(self, refund_id: str) -> list[RefundEvidenceOut]:
        refund, transaction = self._require_refund(refund_id)
        entries: list[dict[str, Any]] = []

        def add(
            evidence_type: str,
            reference: str,
            field: str,
            value: Any,
            timestamp: datetime | None,
            source: str,
            navigation_action: str,
        ) -> None:
            entries.append(
                {
                    "type": evidence_type,
                    "reference": reference,
                    "field": field,
                    "value": value,
                    "timestamp": timestamp,
                    "source": source,
                    "navigation_action": navigation_action,
                }
            )

        for field in (
            "id",
            "refund_reference",
            "amount_paise",
            "refund_status",
            "refund_type",
            "refund_reason",
            "failure_reason",
            "idempotency_key",
            "initiated_at",
            "processed_at",
            "status_updated_at",
            "created_at",
            "data_source",
        ):
            value = getattr(refund, field)
            add(
                "refund",
                refund.id,
                field,
                _status_value(value) if hasattr(value, "value") else value,
                refund.created_at,
                "refunds",
                f"/api/v1/refunds/{refund.id}/detail",
            )
        for field in ("payment_id", "order_id", "customer_reference", "amount_paise", "currency", "payment_method", "payment_status", "captured_at", "fee_paise", "gst_paise"):
            value = getattr(transaction, field)
            add(
                "payment",
                transaction.payment_id,
                field,
                _status_value(value) if hasattr(value, "value") else value,
                transaction.updated_at,
                "transactions",
                f"/api/v1/transactions/{transaction.payment_id}/detail",
            )
        items = self.db.execute(
            select(SettlementItem, Settlement)
            .join(
                Settlement,
                sa.and_(
                    Settlement.id == SettlementItem.settlement_id,
                    Settlement.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.transaction_id == transaction.id,
            )
        ).all()
        for row in items:
            item, settlement = row.SettlementItem, row.Settlement
            add(
                "settlement_item",
                item.id,
                "refund_paise",
                _amount(item.refund_paise),
                item.created_at,
                "settlement_items",
                f"/api/v1/settlements/{settlement.id}",
            )
            add(
                "settlement",
                settlement.settlement_reference,
                "settlement_status",
                _status_value(settlement.settlement_status),
                settlement.updated_at,
                "settlements",
                f"/api/v1/settlements/{settlement.id}",
            )
        for adjustment in self.db.scalars(
            select(SettlementAdjustment).where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                sa.or_(
                    SettlementAdjustment.reference == refund.id,
                    SettlementAdjustment.reference == refund.refund_reference,
                ),
            )
        ).all():
            add(
                "settlement_adjustment",
                adjustment.id,
                "signed_amount_paise",
                _amount(adjustment.signed_amount_paise),
                adjustment.created_at,
                "settlement_adjustments",
                f"/api/v1/settlements/{adjustment.settlement_id}",
            )
        for adjustment in self.db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == self.merchant_id,
                TaxAdjustment.refund_id == refund.id,
            )
        ).all():
            add(
                "tax_adjustment",
                adjustment.id,
                adjustment.adjustment_type,
                _amount(adjustment.total_tax_paise),
                adjustment.created_at,
                "tax_adjustments",
                f"/api/v1/tax/intelligence/records/{adjustment.tax_record_id}/adjustments",
            )
        allocations = self.db.scalars(
            select(InvoiceAllocation).where(
                InvoiceAllocation.merchant_id == self.merchant_id,
                InvoiceAllocation.transaction_id == transaction.id,
            )
        ).all()
        for allocation in allocations:
            add(
                "invoice_allocation",
                allocation.id,
                "amount_paise",
                _amount(allocation.amount_paise),
                allocation.created_at,
                "invoice_allocations",
                f"/api/v1/invoices/{allocation.invoice_id}",
            )
        for credit in self.db.scalars(
            select(InvoiceCreditAdjustment)
            .join(
                Invoice,
                sa.and_(
                    Invoice.id == InvoiceCreditAdjustment.invoice_id,
                    Invoice.merchant_id == InvoiceCreditAdjustment.merchant_id,
                ),
            )
            .where(
                InvoiceCreditAdjustment.merchant_id == self.merchant_id,
                Invoice.invoice_number == record_invoice_number(self.db, self.merchant_id, transaction.id),
            )
        ).all():
            add(
                "invoice_credit",
                credit.id,
                "amount_paise",
                _amount(credit.amount_paise),
                credit.created_at,
                "invoice_credit_adjustments",
                f"/api/v1/invoices/{credit.invoice_id}",
            )
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_((refund.id, transaction.id, transaction.payment_id)),
            )
            .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.sequence_number))
        ).all()
        for event in events:
            if event.entity_id != refund.id and (event.payload or {}).get("refund_id") != refund.id:
                continue
            add(
                "financial_event",
                event.event_id,
                "event_type",
                event.event_type,
                event.occurred_at,
                "financial_events",
                "/api/v1/events/recent",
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
        return [RefundEvidenceOut.model_validate(entry) for entry in entries[:100]]

    def _event_types(self, refund_id: str) -> list[str]:
        return list(
            self.db.scalars(
                select(FinancialEvent.event_type)
                .where(
                    FinancialEvent.merchant_id == self.merchant_id,
                    FinancialEvent.entity_id == refund_id,
                )
                .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.sequence_number))
            ).all()
        )

    def mutation_out(self, refund: Refund, idempotent_replay: bool = False) -> RefundMutationOut:
        transaction = self.db.get(Transaction, refund.transaction_id)
        event_types = self._event_types(refund.id)
        return RefundMutationOut(
            id=refund.id,
            merchant_id=refund.merchant_id,
            transaction_id=refund.transaction_id,
            payment_id=transaction.payment_id if transaction else "",
            refund_reference=refund.refund_reference,
            amount_paise=_amount(refund.amount_paise),
            currency=transaction.currency if transaction else "INR",
            refund_status=refund.refund_status,
            refund_type=refund.refund_type,
            refund_reason=refund.refund_reason,
            failure_reason=refund.failure_reason,
            idempotency_key=refund.idempotency_key,
            payment_status=transaction.payment_status if transaction else PaymentStatus.FAILED,
            initiated_at=refund.initiated_at,
            processed_at=refund.processed_at,
            status_updated_at=refund.status_updated_at,
            created_at=refund.created_at,
            data_source=refund.data_source,
            event_type=event_types[-1] if event_types else f"refund.{_status_value(refund.refund_status)}",
            event_types=event_types,
            idempotent_replay=idempotent_replay,
        )

    def eligibility(self, payment_id: str) -> RefundEligibilityOut:
        transaction = self.db.scalar(
            select(Transaction).where(
                Transaction.merchant_id == self.merchant_id,
                sa.or_(Transaction.payment_id == payment_id, Transaction.id == payment_id),
            )
        )
        if transaction is None:
            raise not_found("Transaction", payment_id)
        refunds = self._all_refunds([transaction.id]).get(transaction.id, [])
        processed = sum(
            _amount(refund.amount_paise)
            for refund in refunds
            if refund.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            _amount(refund.amount_paise)
            for refund in refunds
            if refund.refund_status == RefundStatus.PENDING
        )
        captured = _amount(transaction.amount_paise)
        available = max(0, captured - processed - pending)
        derived_status: RefundStatus | None = None
        for status in (RefundStatus.PROCESSED, RefundStatus.PENDING, RefundStatus.FAILED):
            if any(refund.refund_status == status for refund in refunds):
                derived_status = status
                break
        invoice = self.db.scalar(
            select(Invoice)
            .join(
                InvoiceAllocation,
                sa.and_(
                    InvoiceAllocation.invoice_id == Invoice.id,
                    InvoiceAllocation.merchant_id == Invoice.merchant_id,
                ),
            )
            .where(
                Invoice.merchant_id == self.merchant_id,
                InvoiceAllocation.transaction_id == transaction.id,
            )
            .order_by(sa.asc(InvoiceAllocation.created_at))
        )
        settlement_refs = list(
            self.db.scalars(
                select(Settlement.settlement_reference)
                .join(
                    SettlementItem,
                    sa.and_(
                        SettlementItem.settlement_id == Settlement.id,
                        SettlementItem.merchant_id == Settlement.merchant_id,
                    ),
                )
                .where(
                    Settlement.merchant_id == self.merchant_id,
                    SettlementItem.transaction_id == transaction.id,
                )
                .group_by(Settlement.settlement_reference)
                .order_by(sa.desc(func.max(Settlement.settlement_date)), sa.asc(Settlement.settlement_reference))
            ).all()
        )
        eligible = (
            transaction.payment_status in {PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED}
            and available > 0
        )
        reason = "Payment has refundable captured amount." if eligible else "Payment has no refundable captured amount."
        return RefundEligibilityOut(
            payment_id=transaction.payment_id,
            transaction_id=transaction.id,
            captured_amount_paise=captured,
            processed_refund_amount_paise=processed,
            active_pending_reservation_paise=pending,
            available_refund_amount_paise=available,
            eligible=eligible,
            payment_status=transaction.payment_status,
            refund_status=derived_status,
            currency=transaction.currency,
            related_invoice_reference=invoice.invoice_number if invoice else None,
            settlement_allocations=settlement_refs,
            reason=reason,
        )

    def _request_hash(self, payload: RefundCreateIntelligent) -> str:
        data = payload.model_dump(mode="json", exclude={"idempotency_key"})
        encoded = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def create_refund(self, payload: RefundCreateIntelligent) -> Refund:
        if payload.currency != "INR":
            raise APIError(400, "unsupported_currency", "Only INR refunds are supported.", {"currency": payload.currency})
        if not payload.refund_reason.strip():
            raise APIError(400, "invalid_refund_reason", "A refund reason is required.", {})
        if payload.amount_paise <= 0:
            raise APIError(400, "invalid_refund_amount", "Refund amount must be positive.", {})
        if payload.refund_type not in (None, "full", "partial"):
            raise APIError(400, "invalid_refund_type", "Unsupported refund type.", {"refund_type": payload.refund_type})
        request_hash = self._request_hash(payload)
        idempotency_key = payload.idempotency_key
        if idempotency_key:
            existing = self.db.scalar(
                select(Refund).where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.idempotency_key == idempotency_key,
                )
            )
            if existing is not None:
                if existing.request_hash != request_hash:
                    raise APIError(
                        409,
                        "idempotency_conflict",
                        "The idempotency key was used with a different request payload.",
                        {"idempotency_key": idempotency_key},
                    )
                return existing
        transaction = self.db.scalar(
            select(Transaction)
            .where(
                Transaction.id == payload.transaction_id,
                Transaction.merchant_id == self.merchant_id,
            )
            .with_for_update()
        )
        if transaction is None:
            raise not_found("Transaction", payload.transaction_id)
        if transaction.payment_status not in CAPTURED_STATUSES:
            raise conflict(
                "refund_not_allowed",
                "Only captured transactions can be refunded.",
                {"payment_status": _status_value(transaction.payment_status)},
            )
        refunds = self._all_refunds([transaction.id]).get(transaction.id, [])
        processed = sum(
            _amount(refund.amount_paise)
            for refund in refunds
            if refund.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            _amount(refund.amount_paise)
            for refund in refunds
            if refund.refund_status == RefundStatus.PENDING
        )
        captured_amount = _amount(transaction.amount_paise)
        if payload.amount_paise > captured_amount:
            raise conflict(
                "refund_exceeds_captured_amount",
                "Refunds cannot exceed the captured transaction amount.",
                {
                    "amount_paise": payload.amount_paise,
                    "processed_paise": processed,
                    "pending_paise": pending,
                    "captured_paise": captured_amount,
                },
            )
        available = max(0, captured_amount - processed - pending)
        if payload.amount_paise > available:
            raise conflict(
                "refund_exceeds_available_amount",
                "Refund amount exceeds the available refundable amount.",
                {
                    "amount_paise": payload.amount_paise,
                    "available_paise": available,
                    "processed_paise": processed,
                    "pending_paise": pending,
                },
            )
        refund_type = payload.refund_type or ("full" if payload.amount_paise == available else "partial")
        if refund_type == "full" and payload.amount_paise != available:
            raise conflict(
                "invalid_full_refund_amount",
                "A full refund must equal the full available refundable amount.",
                {"amount_paise": payload.amount_paise, "available_paise": available},
            )
        if refund_type == "partial" and payload.amount_paise >= available:
            raise conflict(
                "invalid_partial_refund_amount",
                "A partial refund must be less than the available refundable amount.",
                {"amount_paise": payload.amount_paise, "available_paise": available},
            )
        legacy = RefundCreate(
            id=payload.id,
            transaction_id=payload.transaction_id,
            refund_reference=payload.refund_reference,
            amount_paise=payload.amount_paise,
            refund_reason=payload.refund_reason,
            refund_status=payload.refund_status,
            initiated_at=payload.initiated_at,
            processed_at=payload.processed_at,
            data_source=DataSource.SYNTHETIC,
        )
        try:
            refund = RefundService(self.db).create(legacy, event_type="refund.created")
            refund.refund_type = refund_type
            refund.idempotency_key = idempotency_key
            refund.request_hash = request_hash
            refund.status_updated_at = refund.initiated_at
            refund.data_source = DataSource.SYNTHETIC
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            if idempotency_key:
                existing = self.db.scalar(
                    select(Refund).where(
                        Refund.merchant_id == self.merchant_id,
                        Refund.idempotency_key == idempotency_key,
                    )
                )
                if existing is not None:
                    if existing.request_hash == request_hash:
                        return existing
                    raise APIError(
                        409,
                        "idempotency_conflict",
                        "The idempotency key was used with a different request payload.",
                        {"idempotency_key": idempotency_key},
                    ) from exc
            raise conflict(
                "duplicate_refund_reference",
                "A refund with this reference already exists.",
                {"refund_reference": payload.refund_reference},
            ) from exc
        return refund

    def _locked_refund(self, refund_id: str) -> tuple[Refund, Transaction]:
        refund = self.db.scalar(
            select(Refund)
            .where(
                Refund.id == refund_id,
                Refund.merchant_id == self.merchant_id,
            )
            .with_for_update()
        )
        if refund is None:
            raise not_found("Refund", refund_id)
        transaction = self.db.scalar(
            select(Transaction)
            .where(
                Transaction.id == refund.transaction_id,
                Transaction.merchant_id == self.merchant_id,
            )
            .with_for_update()
        )
        if transaction is None:
            raise not_found("Transaction", refund.transaction_id)
        if refund.refund_status != RefundStatus.PENDING:
            raise conflict(
                "invalid_refund_transition",
                "Only pending refunds can be transitioned.",
                {"current": _status_value(refund.refund_status), "id": refund.id},
            )
        return refund, transaction

    def process_refund(self, refund_id: str) -> Refund:
        refund, transaction = self._locked_refund(refund_id)
        if RefundStatus.PROCESSED not in REFUND_TRANSITIONS[refund.refund_status]:
            raise conflict(
                "invalid_refund_transition",
                "That refund status transition is not allowed.",
                {"current": _status_value(refund.refund_status), "target": "processed"},
            )
        rows = self._all_refunds([transaction.id]).get(transaction.id, [])
        processed = sum(
            _amount(row.amount_paise)
            for row in rows
            if row.id != refund.id and row.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            _amount(row.amount_paise)
            for row in rows
            if row.id != refund.id and row.refund_status == RefundStatus.PENDING
        )
        available_before = max(0, _amount(transaction.amount_paise) - processed - pending)
        now = utcnow()
        refund.refund_status = RefundStatus.PROCESSED
        refund.processed_at = now
        refund.status_updated_at = now
        refund.failure_reason = None
        if refund.refund_type not in {"full", "partial"}:
            refund.refund_type = "full" if _amount(refund.amount_paise) >= available_before else "partial"
        target = (
            PaymentStatus.REFUNDED
            if processed + _amount(refund.amount_paise) >= _amount(transaction.amount_paise)
            else PaymentStatus.PARTIALLY_REFUNDED
        )
        if target in PAYMENT_TRANSITIONS[transaction.payment_status]:
            transaction.payment_status = target
        self.db.flush()
        create_refund_tax_adjustments(self.db, refund, transaction)
        self.events.record(
            self.db,
            "refund.processed",
            refund.id,
            {
                "refund_id": refund.id,
                "transaction_id": transaction.id,
                "amount_paise": _amount(refund.amount_paise),
                "refund_status": "processed",
                "reason": refund.refund_reason,
                "refund_type": refund.refund_type,
                "payment_status": _status_value(transaction.payment_status),
            },
        )
        return refund

    def fail_refund(self, refund_id: str, request: RefundFailRequest | None = None) -> Refund:
        refund, transaction = self._locked_refund(refund_id)
        if RefundStatus.FAILED not in REFUND_TRANSITIONS[refund.refund_status]:
            raise conflict(
                "invalid_refund_transition",
                "That refund status transition is not allowed.",
                {"current": _status_value(refund.refund_status), "target": "failed"},
            )
        now = utcnow()
        failure_reason = request.failure_reason.strip() if request else UNRECORDED_FAILURE
        refund.refund_status = RefundStatus.FAILED
        refund.status_updated_at = now
        refund.failure_reason = failure_reason or UNRECORDED_FAILURE
        if refund.refund_type not in {"full", "partial"}:
            rows = self._all_refunds([transaction.id]).get(transaction.id, [])
            processed = sum(
                _amount(row.amount_paise)
                for row in rows
                if row.id != refund.id and row.refund_status == RefundStatus.PROCESSED
            )
            pending = sum(
                _amount(row.amount_paise)
                for row in rows
                if row.id != refund.id and row.refund_status == RefundStatus.PENDING
            )
            available = max(0, _amount(transaction.amount_paise) - processed - pending)
            refund.refund_type = "full" if _amount(refund.amount_paise) >= available else "partial"
        self.db.flush()
        payload = {
            "refund_id": refund.id,
            "transaction_id": transaction.id,
            "amount_paise": _amount(refund.amount_paise),
            "refund_status": "failed",
            "failure_reason": refund.failure_reason,
            "reason": refund.refund_reason,
            "refund_type": refund.refund_type,
        }
        self.events.record(self.db, "refund.failed", refund.id, payload)
        self.events.record(
            self.db,
            "refund.reservation_released",
            refund.id,
            {
                "refund_id": refund.id,
                "transaction_id": transaction.id,
                "amount_paise": _amount(refund.amount_paise),
                "failure_reason": refund.failure_reason,
            },
        )
        return refund


def record_invoice_number(db: Session, merchant_id: str, transaction_id: str) -> str | None:
    row = db.execute(
        select(Invoice.invoice_number)
        .join(
            InvoiceAllocation,
            sa.and_(
                InvoiceAllocation.invoice_id == Invoice.id,
                InvoiceAllocation.merchant_id == Invoice.merchant_id,
            ),
        )
        .where(
            Invoice.merchant_id == merchant_id,
            InvoiceAllocation.transaction_id == transaction_id,
        )
        .order_by(sa.asc(InvoiceAllocation.created_at), sa.asc(InvoiceAllocation.id))
    ).first()
    return str(row[0]) if row is not None else None
