from __future__ import annotations

import csv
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
    DataSource,
    PaymentStatus,
    TaxReferenceType,
)
from app.core.errors import APIError
from app.models import (
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    Refund,
    SettlementItem,
    TaxAdjustment,
    TaxRecord,
    Transaction,
)
from app.models.common import new_id
from app.schemas.tax_intelligence import (
    NO_RECONCILIATION_SOURCE_NOTE,
    FilingChecklistItemOut,
    TaxAdjustmentOut,
    TaxAdjustmentsOut,
    TaxAnomaliesOut,
    TaxAnomalyOut,
    TaxBreakdownOut,
    TaxCohortOut,
    TaxEvidenceEntryOut,
    TaxFilingChecklistOut,
    TaxLinkedSourceOut,
    TaxPageOut,
    TaxPeriodBreakdownOut,
    TaxPeriodOut,
    TaxPeriodsOut,
    TaxReconciliationOut,
    TaxReconciliationRowOut,
    TaxRecordDetailOut,
    TaxRecordRowOut,
    TaxReferenceBreakdownOut,
    TaxSummaryOut,
    TaxIntelligenceQuery,
    TaxTimelineEntryOut,
    TaxTimelineOut,
    TaxTrendOut,
    TaxTrendPointOut,
)
from app.services.dashboard import safe_bps
from app.services.financial import not_found, utcnow

IST = ZoneInfo("Asia/Kolkata")
CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
MAX_RANGE_SPAN = timedelta(days=366)
MAX_TREND_POINTS = 400
MAX_EXPORT_ROWS = 20_000
MAX_ANOMALIES = 200
CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
REFERENCE_TYPES = (
    TaxReferenceType.PAYMENT_PROCESSING_FEE,
    TaxReferenceType.MERCHANT_SALE,
    TaxReferenceType.INVOICE,
)
SORT_COLUMNS = {
    "created_at": "created_at",
    "tax_period": "tax_period",
    "reference_type": "reference_type",
    "reference_id": "reference_id",
    "taxable_amount_paise": "taxable_amount_paise",
    "cgst_paise": "cgst_paise",
    "sgst_paise": "sgst_paise",
    "igst_paise": "igst_paise",
    "total_tax_paise": "total_tax_paise",
    "id": "id",
}


@dataclass(frozen=True)
class TaxWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: str
    granularity: str
    timezone: str = "Asia/Kolkata"


def _status_value(value: Any) -> str:
    return getattr(value, "value", str(value))


def _amount(value: Any) -> int:
    return int(value or 0)


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def _evidence_value(value: Any) -> str | int | None:
    if value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return _status_value(value)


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


def _month_start(year: int, month: int) -> datetime:
    return datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)


def _align_bucket(moment: datetime, granularity: str) -> datetime:
    local = _normalize_datetime(moment).astimezone(IST).replace(tzinfo=None)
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


def _period_label(moment: datetime) -> str:
    local = moment.astimezone(IST)
    return f"{local.year:04d}-{local.month:02d}"


def _period_upper_bound(moment: datetime) -> str:
    local = moment.astimezone(IST)
    year, month = _shift_month(local.year, local.month, 1)
    return f"{year:04d}-{month:02d}"


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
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


def _proportional(value: int, numerator: int, denominator: int) -> int:
    if value <= 0 or numerator <= 0 or denominator <= 0:
        return 0
    return (value * numerator * 2 + denominator) // (2 * denominator)


def _sequential_amounts(amounts: list[int], total_refund: int) -> list[int]:
    remaining = max(0, total_refund)
    allocated: list[int] = []
    for amount in amounts:
        share = min(max(0, amount), remaining)
        allocated.append(share)
        remaining -= share
    return allocated


def _signed_components(tax_record: TaxRecord, numerator: int, denominator: int) -> tuple[int, int, int, int, int]:
    taxable = min(tax_record.taxable_amount_paise, _proportional(tax_record.taxable_amount_paise, numerator, denominator))
    cgst = _proportional(tax_record.cgst_paise, numerator, denominator)
    sgst = _proportional(tax_record.sgst_paise, numerator, denominator)
    igst = _proportional(tax_record.igst_paise, numerator, denominator)
    taxable_signed = -taxable
    cgst_signed = -cgst
    sgst_signed = -sgst
    igst_signed = -igst
    return (
        taxable_signed,
        cgst_signed,
        sgst_signed,
        igst_signed,
        cgst_signed + sgst_signed + igst_signed,
    )


def _candidate_adjustment(
    *,
    merchant_id: str,
    transaction: Transaction,
    refund: Refund,
    tax_record: TaxRecord,
    adjustment_type: str,
    allocation_sequence: int,
    numerator: int,
    denominator: int,
    reason: str,
) -> TaxAdjustment:
    taxable, cgst, sgst, igst, total = _signed_components(tax_record, numerator, denominator)
    return TaxAdjustment(
        id=new_id(),
        merchant_id=merchant_id,
        transaction_id=transaction.id,
        refund_id=refund.id,
        tax_record_id=tax_record.id,
        allocation_sequence=allocation_sequence,
        adjustment_type=adjustment_type,
        taxable_amount_paise=taxable,
        cgst_paise=cgst,
        sgst_paise=sgst,
        igst_paise=igst,
        total_tax_paise=total,
        tax_period=tax_record.tax_period,
        reason=reason[:300],
        data_source=DataSource.SYNTHETIC,
    )


def create_refund_tax_adjustments(db: Session, refund: Refund, transaction: Transaction) -> list[TaxAdjustment]:
    refund_amount = _amount(refund.amount_paise)
    if refund_amount <= 0:
        return []
    merchant_id = refund.merchant_id
    allocations = list(
        db.scalars(
            select(InvoiceAllocation)
            .where(
                InvoiceAllocation.merchant_id == merchant_id,
                InvoiceAllocation.transaction_id == transaction.id,
            )
            .order_by(sa.asc(InvoiceAllocation.created_at), sa.asc(InvoiceAllocation.id))
        ).all()
    )
    allocated_amounts = _sequential_amounts([_amount(item.amount_paise) for item in allocations], refund_amount)
    invoice_ids = [allocation.invoice_id for allocation, share in zip(allocations, allocated_amounts) if share > 0]
    invoice_tax_records: dict[str, TaxRecord] = {}
    if invoice_ids:
        invoice_tax_records = {
            record.reference_id: record
            for record in db.scalars(
                select(TaxRecord).where(
                    TaxRecord.merchant_id == merchant_id,
                    TaxRecord.reference_type == TaxReferenceType.INVOICE,
                    TaxRecord.reference_id.in_(set(invoice_ids)),
                )
            ).all()
        }

    candidates: list[TaxAdjustment] = []
    covered = 0
    for sequence, (allocation, share) in enumerate(zip(allocations, allocated_amounts), start=1):
        tax_record = invoice_tax_records.get(allocation.invoice_id)
        if share <= 0 or tax_record is None or tax_record.taxable_amount_paise <= 0:
            continue
        candidates.append(
            _candidate_adjustment(
                merchant_id=merchant_id,
                transaction=transaction,
                refund=refund,
                tax_record=tax_record,
                adjustment_type="refund_invoice",
                allocation_sequence=sequence,
                numerator=share,
                denominator=tax_record.taxable_amount_paise,
                reason=f"Refund {refund.refund_reference} allocated to invoice {allocation.invoice_id}",
            )
        )
        covered += share

    remaining = max(0, refund_amount - covered)
    sale_tax_record = db.scalar(
        select(TaxRecord).where(
            TaxRecord.merchant_id == merchant_id,
            TaxRecord.reference_type == TaxReferenceType.MERCHANT_SALE,
            TaxRecord.reference_id == transaction.id,
        )
    )
    if remaining > 0 and sale_tax_record is not None and sale_tax_record.taxable_amount_paise > 0:
        candidates.append(
            _candidate_adjustment(
                merchant_id=merchant_id,
                transaction=transaction,
                refund=refund,
                tax_record=sale_tax_record,
                adjustment_type="refund_merchant_sale",
                allocation_sequence=len(allocations) + 1,
                numerator=min(remaining, sale_tax_record.taxable_amount_paise),
                denominator=sale_tax_record.taxable_amount_paise,
                reason=f"Unallocated portion of refund {refund.refund_reference}",
            )
        )

    fee_tax_record = db.scalar(
        select(TaxRecord).where(
            TaxRecord.merchant_id == merchant_id,
            TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
            TaxRecord.reference_id == transaction.id,
        )
    )
    captured = _amount(transaction.amount_paise)
    if fee_tax_record is not None and captured > 0:
        candidates.append(
            _candidate_adjustment(
                merchant_id=merchant_id,
                transaction=transaction,
                refund=refund,
                tax_record=fee_tax_record,
                adjustment_type="refund_processing_fee",
                allocation_sequence=1,
                numerator=min(refund_amount, captured),
                denominator=captured,
                reason=f"Processing fee GST reversal for refund {refund.refund_reference}",
            )
        )

    created: list[TaxAdjustment] = []
    for candidate in candidates:
        try:
            with db.begin_nested():
                db.add(candidate)
                db.flush()
            created.append(candidate)
        except IntegrityError:
            existing = db.scalar(
                select(TaxAdjustment).where(
                    TaxAdjustment.merchant_id == merchant_id,
                    TaxAdjustment.refund_id == refund.id,
                    TaxAdjustment.tax_record_id == candidate.tax_record_id,
                    TaxAdjustment.allocation_sequence == candidate.allocation_sequence,
                )
            )
            if existing is not None:
                created.append(existing)
    return created


class TaxIntelligenceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()

    def resolve_window(self, query: Any) -> TaxWindow:
        has_start = query.start_date is not None
        has_end = query.end_date is not None
        has_dates = has_start or has_end
        if query.period is not None:
            if query.range_key is not None or has_dates:
                raise APIError(
                    400,
                    "invalid_period_range",
                    "period cannot be combined with range, start_date or end_date.",
                    {"period": query.period},
                )
            year, month = (int(part) for part in query.period.split("-"))
            start = _month_start(year, month)
            next_year, next_month = _shift_month(year, month, 1)
            return TaxWindow(query.period, f"Tax period {query.period}", start, _month_start(next_year, next_month), "tax_period", query.granularity)
        if query.range_key == "custom" or (query.range_key is None and has_dates):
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
            return TaxWindow("custom", "Custom range", start, end, query.date_basis, query.granularity)
        if query.range_key is not None and has_dates:
            raise APIError(
                400,
                "invalid_range",
                "Named ranges cannot be combined with custom dates.",
                {"range": str(query.range_key)},
            )
        now = utcnow()
        local_today = _ist_midnight(now)
        if query.range_key is None:
            return TaxWindow("30d", "Last 30 days", local_today - timedelta(days=29), now, query.date_basis, query.granularity)
        local = now.astimezone(IST)
        key = str(query.range_key)
        if key == "today":
            start, end, label = local_today, now, "Today"
        elif key == "yesterday":
            start, end, label = local_today - timedelta(days=1), local_today, "Yesterday"
        elif key == "this_month":
            start, end, label = _month_start(local.year, local.month), now, "This month"
        elif key == "last_month":
            year, month = _shift_month(local.year, local.month, -1)
            start, end, label = _month_start(year, month), _month_start(local.year, local.month), "Last month"
        elif key in {"7d", "30d", "90d", "365d"}:
            days = int(key[:-1])
            start, end, label = local_today - timedelta(days=days - 1), now, f"Last {days} days"
        elif key == "12m":
            start, end, label = now - timedelta(days=365), now, "Last 12 months"
        else:
            raise APIError(400, "invalid_range", "Invalid range.", {"range": key})
        return TaxWindow(key, label, start, end, query.date_basis, query.granularity)

    def _cohort(self, window: TaxWindow) -> TaxCohortOut:
        return TaxCohortOut(
            key=window.key,
            label=window.label,
            start=window.start,
            end=window.end,
            timezone=window.timezone,
        )

    def _base_statement(self, query: Any, window: TaxWindow) -> Any:
        stmt = select(TaxRecord).where(TaxRecord.merchant_id == self.merchant_id)
        if window.date_basis == "tax_period":
            stmt = stmt.where(
                TaxRecord.tax_period >= _period_label(window.start),
                TaxRecord.tax_period < _period_upper_bound(window.end),
            )
        else:
            stmt = stmt.where(TaxRecord.created_at >= window.start, TaxRecord.created_at < window.end)
        if query.period is not None:
            stmt = stmt.where(TaxRecord.tax_period == query.period)
        if query.reference_type is not None:
            stmt = stmt.where(TaxRecord.reference_type == query.reference_type)
        if query.reference_id is not None:
            stmt = stmt.where(TaxRecord.reference_id == query.reference_id)
        if query.search is not None:
            pattern = _like(query.search)
            stmt = stmt.where(
                sa.or_(
                    TaxRecord.id.ilike(pattern, escape="\\"),
                    TaxRecord.reference_id.ilike(pattern, escape="\\"),
                    TaxRecord.tax_period.ilike(pattern, escape="\\"),
                )
            )
        if query.min_amount_paise is not None:
            stmt = stmt.where(TaxRecord.total_tax_paise >= query.min_amount_paise)
        if query.max_amount_paise is not None:
            stmt = stmt.where(TaxRecord.total_tax_paise <= query.max_amount_paise)
        return stmt

    def _enrich(self, rows: list[TaxRecord]) -> list[dict[str, Any]]:
        if not rows:
            return []
        transaction_ids = {record.reference_id for record in rows if record.reference_type in {TaxReferenceType.PAYMENT_PROCESSING_FEE, TaxReferenceType.MERCHANT_SALE}}
        invoice_ids = {record.reference_id for record in rows if record.reference_type == TaxReferenceType.INVOICE}
        transactions = {
            transaction.id: transaction
            for transaction in self.db.scalars(
                select(Transaction).where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.id.in_(transaction_ids),
                )
            ).all()
        } if transaction_ids else {}
        invoices = {
            invoice.id: invoice
            for invoice in self.db.scalars(
                select(Invoice).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.id.in_(invoice_ids),
                )
            ).all()
        } if invoice_ids else {}
        adjustment_map: dict[str, list[TaxAdjustment]] = {}
        adjustments = self.db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == self.merchant_id,
                TaxAdjustment.tax_record_id.in_([record.id for record in rows]),
            )
        ).all()
        for adjustment in adjustments:
            adjustment_map.setdefault(adjustment.tax_record_id, []).append(adjustment)
        settlement_gst: dict[str, int] = {}
        if transaction_ids:
            for transaction_id, value in self.db.execute(
                select(SettlementItem.transaction_id, func.coalesce(func.sum(SettlementItem.gst_paise), 0))
                .where(
                    SettlementItem.merchant_id == self.merchant_id,
                    SettlementItem.transaction_id.in_(transaction_ids),
                )
                .group_by(SettlementItem.transaction_id)
            ).all():
                settlement_gst[str(transaction_id)] = _amount(value)

        result: list[dict[str, Any]] = []
        for record in rows:
            transaction = transactions.get(record.reference_id) if record.reference_type in {TaxReferenceType.PAYMENT_PROCESSING_FEE, TaxReferenceType.MERCHANT_SALE} else None
            invoice = invoices.get(record.reference_id) if record.reference_type == TaxReferenceType.INVOICE else None
            if transaction is not None:
                if record.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE:
                    expected = _amount(transaction.gst_paise)
                else:
                    expected = _amount(transaction.amount_paise) * 18 // 100
                source_period = _period_label(transaction.captured_at or transaction.created_at)
                linked_reference = transaction.payment_id
                transaction_gst = _amount(transaction.gst_paise)
            elif invoice is not None:
                expected = _amount(invoice.tax_amount_paise)
                source_period = _period_label(invoice.issued_at)
                linked_reference = invoice.invoice_number
                transaction_gst = 0
            else:
                expected = 0
                source_period = None
                linked_reference = None
                transaction_gst = 0
            row_adjustments = adjustment_map.get(record.id, [])
            signed_adjustment = sum(_amount(item.total_tax_paise) for item in row_adjustments)
            adjusted = _amount(record.total_tax_paise) + signed_adjustment
            difference = adjusted - expected
            status = "missing" if transaction is None and invoice is None else ("matched" if difference == 0 else "variance")
            result.append(
                {
                    "record": record,
                    "transaction": transaction,
                    "invoice": invoice,
                    "adjustments": row_adjustments,
                    "signed_adjustment_paise": signed_adjustment,
                    "adjusted_tax_paise": adjusted,
                    "expected_tax_paise": expected,
                    "transaction_gst_paise": transaction_gst,
                    "settlement_gst_paise": settlement_gst.get(transaction.id, 0) if transaction is not None else 0,
                    "difference_paise": difference,
                    "reconciliation_status": status,
                    "source_period": source_period,
                    "linked_reference": linked_reference,
                }
            )
        return result

    def _cohort_records(self, query: Any, window: TaxWindow) -> list[dict[str, Any]]:
        rows = list(self.db.scalars(self._base_statement(query, window).order_by(sa.asc(TaxRecord.id))).all())
        return self._enrich(rows)

    def _row_out(self, record: dict[str, Any]) -> TaxRecordRowOut:
        tax_record = record["record"]
        return TaxRecordRowOut(
            id=tax_record.id,
            merchant_id=tax_record.merchant_id,
            reference_type=tax_record.reference_type,
            reference_id=tax_record.reference_id,
            taxable_amount_paise=_amount(tax_record.taxable_amount_paise),
            cgst_paise=_amount(tax_record.cgst_paise),
            sgst_paise=_amount(tax_record.sgst_paise),
            igst_paise=_amount(tax_record.igst_paise),
            total_tax_paise=_amount(tax_record.total_tax_paise),
            tax_period=tax_record.tax_period,
            created_at=tax_record.created_at,
            signed_adjustment_paise=record["signed_adjustment_paise"],
            adjusted_tax_paise=record["adjusted_tax_paise"],
            reconciliation_status=record["reconciliation_status"],
            linked_reference=record["linked_reference"],
        )

    def _window_sources(self, window: TaxWindow) -> tuple[list[Transaction], list[Invoice]]:
        transactions = list(
            self.db.scalars(
                select(Transaction).where(
                    Transaction.merchant_id == self.merchant_id,
                    Transaction.payment_status.in_(tuple(CAPTURED_STATUSES)),
                    func.coalesce(Transaction.captured_at, Transaction.created_at) >= window.start,
                    func.coalesce(Transaction.captured_at, Transaction.created_at) < window.end,
                )
            ).all()
        )
        invoices = list(
            self.db.scalars(
                select(Invoice).where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.issued_at >= window.start,
                    Invoice.issued_at < window.end,
                )
            ).all()
        )
        return transactions, invoices

    def summary(self, query: Any) -> TaxSummaryOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        total_tax = sum(_amount(item["record"].total_tax_paise) for item in records)
        taxable = sum(_amount(item["record"].taxable_amount_paise) for item in records)
        cgst = sum(_amount(item["record"].cgst_paise) for item in records)
        sgst = sum(_amount(item["record"].sgst_paise) for item in records)
        igst = sum(_amount(item["record"].igst_paise) for item in records)
        signed = sum(item["signed_adjustment_paise"] for item in records)
        metrics = {
            "record_count": len(records),
            "period_count": len({item["record"].tax_period for item in records}),
            "taxable_amount_paise": taxable,
            "cgst_paise": cgst,
            "sgst_paise": sgst,
            "igst_paise": igst,
            "total_tax_paise": total_tax,
            "signed_adjustment_paise": signed,
            "adjusted_tax_paise": total_tax + signed,
            "fee_record_count": sum(1 for item in records if item["record"].reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE),
            "sale_record_count": sum(1 for item in records if item["record"].reference_type == TaxReferenceType.MERCHANT_SALE),
            "invoice_record_count": sum(1 for item in records if item["record"].reference_type == TaxReferenceType.INVOICE),
            "matched_record_count": sum(1 for item in records if item["reconciliation_status"] == "matched"),
            "variance_record_count": sum(1 for item in records if item["reconciliation_status"] == "variance"),
            "missing_source_record_count": sum(1 for item in records if item["reconciliation_status"] == "missing"),
        }
        return TaxSummaryOut(
            cohort=self._cohort(window),
            period=query.period,
            date_basis=window.date_basis,
            kpis={
                "total_tax_paise": total_tax,
                "taxable_amount_paise": taxable,
                "record_count": len(records),
                "signed_adjustment_paise": signed,
            },
            metrics=metrics,
            note="Figures are derived from tax_records and signed tax_adjustments only. No AI verification is performed.",
            generated_at=utcnow(),
        )

    def trends(self, query: Any) -> TaxTrendOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, window.granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, window.granularity)
        points: list[TaxTrendPointOut] = []
        for bucket in buckets:
            end = _next_bucket(bucket, window.granularity)
            matched = []
            if window.date_basis == "tax_period":
                label = _period_label(bucket)
                matched = [item for item in records if item["record"].tax_period == label]
            else:
                matched = [
                    item
                    for item in records
                    if bucket <= _normalize_datetime(item["record"].created_at) < end
                ]
            points.append(
                TaxTrendPointOut(
                    start=bucket,
                    label=_bucket_label(bucket, window.granularity),
                    taxable_amount_paise=sum(_amount(item["record"].taxable_amount_paise) for item in matched),
                    cgst_paise=sum(_amount(item["record"].cgst_paise) for item in matched),
                    sgst_paise=sum(_amount(item["record"].sgst_paise) for item in matched),
                    igst_paise=sum(_amount(item["record"].igst_paise) for item in matched),
                    total_tax_paise=sum(_amount(item["record"].total_tax_paise) for item in matched),
                    signed_adjustment_paise=sum(item["signed_adjustment_paise"] for item in matched),
                    adjusted_tax_paise=sum(item["adjusted_tax_paise"] for item in matched),
                    record_count=len(matched),
                )
            )
        return TaxTrendOut(
            cohort=self._cohort(window),
            period=query.period,
            date_basis=window.date_basis,
            granularity=window.granularity,
            points=points,
            note="Trend points group persisted tax records; adjustment rows are summed once per tax record.",
            generated_at=utcnow(),
        )

    def breakdown(self, query: Any) -> TaxBreakdownOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        total_tax = sum(_amount(item["record"].total_tax_paise) for item in records)
        grouped: dict[TaxReferenceType, list[dict[str, Any]]] = {}
        periods: dict[str, list[dict[str, Any]]] = {}
        for item in records:
            grouped.setdefault(item["record"].reference_type, []).append(item)
            periods.setdefault(item["record"].tax_period, []).append(item)
        return TaxBreakdownOut(
            cohort=self._cohort(window),
            components={
                "total_tax_paise": total_tax,
                "signed_adjustment_paise": sum(item["signed_adjustment_paise"] for item in records),
                "adjusted_tax_paise": sum(item["adjusted_tax_paise"] for item in records),
            },
            by_reference_type=[
                TaxReferenceBreakdownOut(
                    reference_type=reference_type,
                    record_count=len(items),
                    taxable_amount_paise=sum(_amount(item["record"].taxable_amount_paise) for item in items),
                    cgst_paise=sum(_amount(item["record"].cgst_paise) for item in items),
                    sgst_paise=sum(_amount(item["record"].sgst_paise) for item in items),
                    igst_paise=sum(_amount(item["record"].igst_paise) for item in items),
                    total_tax_paise=sum(_amount(item["record"].total_tax_paise) for item in items),
                    signed_adjustment_paise=sum(item["signed_adjustment_paise"] for item in items),
                    adjusted_tax_paise=sum(item["adjusted_tax_paise"] for item in items),
                    share_bps=safe_bps(sum(_amount(item["record"].total_tax_paise) for item in items), total_tax),
                )
                for reference_type, items in sorted(grouped.items(), key=lambda pair: pair[0].value)
            ],
            by_tax_period=[
                TaxPeriodBreakdownOut(
                    tax_period=tax_period,
                    record_count=len(items),
                    total_tax_paise=sum(_amount(item["record"].total_tax_paise) for item in items),
                    signed_adjustment_paise=sum(item["signed_adjustment_paise"] for item in items),
                    adjusted_tax_paise=sum(item["adjusted_tax_paise"] for item in items),
                )
                for tax_period, items in sorted(periods.items())
            ],
            note="Breakdowns use the same filtered cohort as summary and never infer unrecorded tax.",
            generated_at=utcnow(),
        )

    def periods(self, query: Any) -> TaxPeriodsOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in records:
            grouped.setdefault(item["record"].tax_period, []).append(item)
        items: list[TaxPeriodOut] = []
        for tax_period, rows in sorted(grouped.items()):
            moments = [row["record"].created_at for row in rows]
            items.append(
                TaxPeriodOut(
                    tax_period=tax_period,
                    record_count=len(rows),
                    taxable_amount_paise=sum(_amount(row["record"].taxable_amount_paise) for row in rows),
                    cgst_paise=sum(_amount(row["record"].cgst_paise) for row in rows),
                    sgst_paise=sum(_amount(row["record"].sgst_paise) for row in rows),
                    igst_paise=sum(_amount(row["record"].igst_paise) for row in rows),
                    total_tax_paise=sum(_amount(row["record"].total_tax_paise) for row in rows),
                    signed_adjustment_paise=sum(row["signed_adjustment_paise"] for row in rows),
                    adjusted_tax_paise=sum(row["adjusted_tax_paise"] for row in rows),
                    first_recorded_at=min(moments),
                    last_recorded_at=max(moments),
                )
            )
        return TaxPeriodsOut(
            cohort=self._cohort(window),
            items=items,
            note="Tax periods are taken from persisted tax records and adjustments; no filing calendar is inferred.",
            generated_at=utcnow(),
        )

    def anomalies(self, query: Any) -> TaxAnomaliesOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        items: list[TaxAnomalyOut] = []

        def add(
            anomaly_type: str,
            severity: str,
            reference_type: TaxReferenceType,
            record_id: str | None,
            reference_id: str,
            tax_period: str,
            message: str,
            observed: int,
            expected: int,
        ) -> None:
            items.append(
                TaxAnomalyOut(
                    id=f"tax-anomaly-{anomaly_type}-{record_id or reference_id}-{len(items)}",
                    anomaly_type=anomaly_type,
                    severity=severity,
                    reference_type=reference_type,
                    record_id=record_id,
                    reference_id=reference_id,
                    tax_period=tax_period,
                    message=message,
                    observed_paise=observed,
                    expected_paise=expected,
                    difference_paise=observed - expected,
                    source="deterministic_rule",
                )
            )

        for item in records:
            record = item["record"]
            reference_type = record.reference_type
            if item["reconciliation_status"] == "missing":
                add(
                    "missing_source",
                    "warning",
                    reference_type,
                    record.id,
                    record.reference_id,
                    record.tax_period,
                    "The tax record has no linked transaction or invoice.",
                    0,
                    1,
                )
                continue
            if item["source_period"] is not None and item["source_period"] != record.tax_period:
                add(
                    "tax_period_inconsistent",
                    "warning",
                    reference_type,
                    record.id,
                    record.reference_id,
                    record.tax_period,
                    f"Tax record period {record.tax_period} differs from source period {item['source_period']}.",
                    0,
                    1,
                )
            if item["difference_paise"] != 0:
                add(
                    "gst_variance",
                    "warning",
                    reference_type,
                    record.id,
                    record.reference_id,
                    record.tax_period,
                    "Adjusted declared tax differs from the deterministic source benchmark.",
                    item["adjusted_tax_paise"],
                    item["expected_tax_paise"],
                )
            for adjustment in item["adjustments"]:
                if adjustment.tax_period != record.tax_period:
                    add(
                        "tax_period_inconsistent",
                        "warning",
                        reference_type,
                        record.id,
                        record.reference_id,
                        record.tax_period,
                        f"Adjustment {adjustment.id} belongs to period {adjustment.tax_period}.",
                        0,
                        1,
                    )

        fee_refs = {
            str(value)
            for value in self.db.scalars(
                select(TaxRecord.reference_id).where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
                )
            ).all()
        }
        sale_refs = {
            str(value)
            for value in self.db.scalars(
                select(TaxRecord.reference_id).where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.reference_type == TaxReferenceType.MERCHANT_SALE,
                )
            ).all()
        }
        invoice_refs = {
            str(value)
            for value in self.db.scalars(
                select(TaxRecord.reference_id).where(
                    TaxRecord.merchant_id == self.merchant_id,
                    TaxRecord.reference_type == TaxReferenceType.INVOICE,
                )
            ).all()
        }
        transactions, invoices = self._window_sources(window)
        for transaction in transactions:
            if transaction.id not in fee_refs:
                add(
                    "missing_tax_record",
                    "warning",
                    TaxReferenceType.PAYMENT_PROCESSING_FEE,
                    None,
                    transaction.id,
                    _period_label(transaction.captured_at or transaction.created_at),
                    "No processing-fee tax record is stored for this captured payment.",
                    0,
                    _amount(transaction.gst_paise),
                )
            if transaction.id not in sale_refs:
                add(
                    "missing_tax_record",
                    "warning",
                    TaxReferenceType.MERCHANT_SALE,
                    None,
                    transaction.id,
                    _period_label(transaction.captured_at or transaction.created_at),
                    "No merchant-sale tax record is stored for this captured payment.",
                    0,
                    _amount(transaction.amount_paise) * 18 // 100,
                )
        for invoice in invoices:
            if invoice.id not in invoice_refs:
                add(
                    "missing_tax_record",
                    "warning",
                    TaxReferenceType.INVOICE,
                    None,
                    invoice.id,
                    _period_label(invoice.issued_at),
                    "No invoice tax record is stored for this invoice.",
                    0,
                    _amount(invoice.tax_amount_paise),
                )
        items.sort(key=lambda item: (item.reference_id, item.anomaly_type, item.id))
        return TaxAnomaliesOut(
            cohort=self._cohort(window),
            items=items[:MAX_ANOMALIES],
            total=len(items),
            note="Deterministic rule-based checks over persisted records only. No AI verification or filing claim is made.",
            generated_at=utcnow(),
        )

    def _window_expected_by_type(self, window: TaxWindow) -> dict[TaxReferenceType, int]:
        transactions, invoices = self._window_sources(window)
        return {
            TaxReferenceType.PAYMENT_PROCESSING_FEE: sum(_amount(transaction.gst_paise) for transaction in transactions),
            TaxReferenceType.MERCHANT_SALE: sum(_amount(transaction.amount_paise) * 18 // 100 for transaction in transactions),
            TaxReferenceType.INVOICE: sum(_amount(invoice.tax_amount_paise) for invoice in invoices),
        }

    def reconciliation(self, query: Any) -> TaxReconciliationOut:
        window = self.resolve_window(query)
        records = self._cohort_records(query, window)
        fallback_expected = self._window_expected_by_type(window)
        rows: list[TaxReconciliationRowOut] = []
        requested_type = query.reference_type
        for reference_type in REFERENCE_TYPES:
            if requested_type is not None and reference_type != requested_type:
                continue
            subset = [item for item in records if item["record"].reference_type == reference_type]
            declared = sum(_amount(item["record"].total_tax_paise) for item in subset)
            signed = sum(item["signed_adjustment_paise"] for item in subset)
            if subset:
                expected = sum(item["expected_tax_paise"] for item in subset)
                observed_transaction_gst = sum(item["transaction_gst_paise"] for item in subset)
            else:
                expected = fallback_expected[reference_type]
                observed_transaction_gst = (
                    fallback_expected[TaxReferenceType.PAYMENT_PROCESSING_FEE]
                    if reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE
                    else 0
                )
            difference = declared + signed - expected
            if not subset:
                status: str = "missing" if expected > 0 else "no_records"
            else:
                status = "matched" if difference == 0 else "variance"
            rows.append(
                TaxReconciliationRowOut(
                    reference_type=reference_type,
                    record_count=len(subset),
                    declared_taxable_paise=sum(_amount(item["record"].taxable_amount_paise) for item in subset),
                    declared_tax_paise=declared,
                    transaction_gst_paise=observed_transaction_gst,
                    settlement_gst_paise=sum(item["settlement_gst_paise"] for item in subset),
                    expected_tax_paise=expected,
                    signed_adjustment_paise=signed,
                    adjusted_declared_paise=declared + signed,
                    difference_paise=difference,
                    status=status,
                    note=NO_RECONCILIATION_SOURCE_NOTE if not subset and expected > 0 else "Compared against deterministic source benchmarks and signed adjustments.",
                )
            )
        statuses = {row.status for row in rows}
        if "missing" in statuses:
            overall = "missing"
        elif "variance" in statuses:
            overall = "variance"
        elif "no_records" in statuses:
            overall = "no_records"
        else:
            overall = "matched"
        return TaxReconciliationOut(
            cohort=self._cohort(window),
            rows=rows,
            overall_status=overall,
            note="transaction_gst_paise and settlement_gst_paise are observed columns; expected_tax_paise is the deterministic benchmark for each reference type.",
            generated_at=utcnow(),
        )

    def filing_checklist(self, query: Any) -> TaxFilingChecklistOut:
        window = self.resolve_window(query)
        summary = self.summary(query)
        reconciliation = self.reconciliation(query)
        anomalies = self.anomalies(query)
        sources = [item.reference_id for item in anomalies.items if item.anomaly_type == "missing_tax_record"]
        event_count = (
            int(
                self.db.scalar(
                    select(func.count(FinancialEvent.event_id)).where(
                        FinancialEvent.merchant_id == self.merchant_id,
                        FinancialEvent.entity_id.in_(set(sources)),
                    )
                )
                or 0
            )
            if sources
            else 0
        )
        invoices = self._window_sources(window)[1]
        missing_gstin = sum(1 for invoice in invoices if not (invoice.gstin or "").strip())
        period_anomalies = sum(1 for item in anomalies.items if item.anomaly_type == "tax_period_inconsistent")
        gst_variances = sum(1 for item in anomalies.items if item.anomaly_type == "gst_variance")
        items = [
            FilingChecklistItemOut(
                key="tax_records_present",
                label="Tax records present",
                status="ready" if summary.metrics["record_count"] > 0 else "review",
                detail=f"{summary.metrics['record_count']} persisted tax records in scope.",
                evidence="tax_records",
            ),
            FilingChecklistItemOut(
                key="source_links",
                label="Source links resolved",
                status="review" if summary.metrics["missing_source_record_count"] > 0 else "ready",
                detail=f"{summary.metrics['missing_source_record_count']} tax records lack a linked transaction or invoice.",
                evidence="transactions, invoices",
            ),
            FilingChecklistItemOut(
                key="reconciliation",
                label="Reconciliation status",
                status="ready" if reconciliation.overall_status in {"matched", "no_records"} else "review",
                detail=f"Overall deterministic reconciliation status: {reconciliation.overall_status}.",
                evidence="tax_records, transactions, settlement_items, tax_adjustments",
            ),
            FilingChecklistItemOut(
                key="anomaly_review",
                label="Anomaly review",
                status="ready" if gst_variances == 0 else "review",
                detail=f"{gst_variances} deterministic GST variance findings require review.",
                evidence="tax_records, transactions, invoices",
            ),
            FilingChecklistItemOut(
                key="period_consistency",
                label="Tax period consistency",
                status="ready" if period_anomalies == 0 else "review",
                detail=f"{period_anomalies} tax-period inconsistencies detected.",
                evidence="tax_records, tax_adjustments",
            ),
            FilingChecklistItemOut(
                key="gstin_capture",
                label="Customer GSTIN capture",
                status="unavailable" if not invoices else ("review" if missing_gstin > 0 else "ready"),
                detail=f"{missing_gstin} of {len(invoices)} invoices in scope lack a GSTIN.",
                evidence="invoices",
            ),
            FilingChecklistItemOut(
                key="event_continuity",
                label="Event evidence continuity",
                status="review" if sources and event_count == 0 else "ready",
                detail=f"{event_count} persisted events reference missing tax-record sources." if sources else "No missing-source findings.",
                evidence="financial_events",
            ),
            FilingChecklistItemOut(
                key="filing_submission",
                label="Filing submission",
                status="unavailable",
                detail="This prototype does not prepare or submit GST returns.",
                evidence="none",
            ),
        ]
        return TaxFilingChecklistOut(
            cohort=self._cohort(window),
            period=query.period,
            items=items,
            ready_count=sum(1 for item in items if item.status == "ready"),
            review_count=sum(1 for item in items if item.status == "review"),
            note="Synthetic readiness checklist for local review. This is not a GST filing product and performs no filing action.",
            generated_at=utcnow(),
        )

    def _sort_value(self, item: dict[str, Any], sort_by: str) -> Any:
        if sort_by not in SORT_COLUMNS:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": sort_by, "allowed": sorted(SORT_COLUMNS)},
            )
        record = item["record"]
        value = getattr(record, SORT_COLUMNS[sort_by])
        return value.value if hasattr(value, "value") else value

    def _ordered_records(self, records: list[dict[str, Any]], query: Any) -> list[dict[str, Any]]:
        ordered = sorted(records, key=lambda item: item["record"].id)
        ordered.sort(
            key=lambda item: (
                self._sort_value(item, query.sort_by) is None,
                self._sort_value(item, query.sort_by),
            ),
            reverse=query.sort_order == "desc",
        )
        return ordered

    def explorer(self, query: Any) -> TaxPageOut:
        window = self.resolve_window(query)
        records = self._ordered_records(self._cohort_records(query, window), query)
        total = len(records)
        start = (query.page - 1) * query.page_size
        return TaxPageOut(
            items=[self._row_out(item) for item in records[start : start + query.page_size]],
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def export_rows(self, query: Any) -> Response:
        export_query = query.model_copy(update={"page": 1, "page_size": MAX_EXPORT_ROWS + 1})
        window = self.resolve_window(export_query)
        records = self._ordered_records(self._cohort_records(export_query, window), export_query)
        if len(records) > MAX_EXPORT_ROWS:
            raise APIError(
                400,
                "export_too_large",
                "The export exceeds the 20000 row limit. Narrow the filters and retry.",
                {"max_rows": MAX_EXPORT_ROWS},
            )
        header = [
            "id",
            "merchant_id",
            "reference_type",
            "reference_id",
            "linked_reference",
            "tax_period",
            "taxable_amount_paise",
            "cgst_paise",
            "sgst_paise",
            "igst_paise",
            "total_tax_paise",
            "signed_adjustment_paise",
            "adjusted_tax_paise",
            "transaction_gst_paise",
            "settlement_gst_paise",
            "expected_tax_paise",
            "difference_paise",
            "reconciliation_status",
            "created_at",
        ]
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        for item in records:
            record = item["record"]
            writer.writerow(
                [
                    _csv_cell(value)
                    for value in [
                        record.id,
                        record.merchant_id,
                        _status_value(record.reference_type),
                        record.reference_id,
                        item["linked_reference"],
                        record.tax_period,
                        _amount(record.taxable_amount_paise),
                        _amount(record.cgst_paise),
                        _amount(record.sgst_paise),
                        _amount(record.igst_paise),
                        _amount(record.total_tax_paise),
                        item["signed_adjustment_paise"],
                        item["adjusted_tax_paise"],
                        item["transaction_gst_paise"],
                        item["settlement_gst_paise"],
                        item["expected_tax_paise"],
                        item["difference_paise"],
                        item["reconciliation_status"],
                        record.created_at,
                    ]
                ]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{_safe_filename("tax_intelligence_explorer")}.csv"'},
        )

    def _require_record(self, record_id: str) -> dict[str, Any]:
        record = self.db.scalar(
            select(TaxRecord).where(
                TaxRecord.merchant_id == self.merchant_id,
                TaxRecord.id == record_id,
            )
        )
        if record is None:
            raise not_found("TaxRecord", record_id)
        return self._enrich([record])[0]

    def _linked_source(self, item: dict[str, Any]) -> TaxLinkedSourceOut:
        record = item["record"]
        transaction = item["transaction"]
        invoice = item["invoice"]
        if transaction is not None:
            fields: dict[str, str | int | None] = {
                "transaction_id": transaction.id,
                "payment_id": transaction.payment_id,
                "order_id": transaction.order_id,
                "customer_reference": transaction.customer_reference,
                "amount_paise": _amount(transaction.amount_paise),
                "fee_paise": _amount(transaction.fee_paise),
                "gst_paise": _amount(transaction.gst_paise),
                "payment_status": _status_value(transaction.payment_status),
                "captured_at": _iso(transaction.captured_at),
            }
            return TaxLinkedSourceOut(
                reference_type=record.reference_type,
                reference_id=record.reference_id,
                source_kind="transaction",
                source_id=transaction.id,
                display_reference=transaction.payment_id,
                fields=fields,
                navigation_action=f"/api/v1/transactions/{transaction.payment_id}/detail",
                note="Linked by tax_records.reference_id to a persisted transaction.",
            )
        if invoice is not None:
            fields = {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "customer_reference": invoice.customer_reference,
                "gstin": invoice.gstin,
                "subtotal_paise": _amount(invoice.subtotal_paise),
                "tax_amount_paise": _amount(invoice.tax_amount_paise),
                "total_amount_paise": _amount(invoice.total_amount_paise),
                "issued_at": _iso(invoice.issued_at),
                "paid_at": _iso(invoice.paid_at),
            }
            return TaxLinkedSourceOut(
                reference_type=record.reference_type,
                reference_id=record.reference_id,
                source_kind="invoice",
                source_id=invoice.id,
                display_reference=invoice.invoice_number,
                fields=fields,
                navigation_action=f"/api/v1/invoices/{invoice.id}/detail",
                note="Linked by tax_records.reference_id to a persisted invoice.",
            )
        return TaxLinkedSourceOut(
            reference_type=record.reference_type,
            reference_id=record.reference_id,
            source_kind="unavailable",
            source_id=None,
            display_reference=None,
            fields={},
            navigation_action=None,
            note=NO_RECONCILIATION_SOURCE_NOTE,
        )

    def detail(self, record_id: str) -> TaxRecordDetailOut:
        item = self._require_record(record_id)
        record = item["record"]
        payload = self._row_out(item).model_dump()
        payload.update(
            {
                "linked_source": self._linked_source(item),
                "anomaly_count": sum(
                    1
                    for anomaly in self.anomalies(
                        TaxIntelligenceQuery(period=record.tax_period, reference_id=record.reference_id)
                    ).items
                    if anomaly.record_id == record.id
                ),
                "adjustment_count": len(item["adjustments"]),
                "note": "Detail is derived from persisted tax records and signed adjustments; no AI verification is claimed.",
                "data_freshness_at": utcnow(),
            }
        )
        return TaxRecordDetailOut.model_validate(payload)

    def evidence(self, record_id: str) -> list[TaxEvidenceEntryOut]:
        item = self._require_record(record_id)
        record = item["record"]
        entries: list[dict[str, Any]] = []

        def add(
            evidence_type: str,
            reference: str,
            field: str,
            value: str | int | None,
            timestamp: datetime | None,
            source: str,
            navigation_action: str,
        ) -> None:
            entries.append(
                {
                    "type": evidence_type,
                    "reference": reference,
                    "field": field,
                    "value": _evidence_value(value),
                    "timestamp": timestamp,
                    "source": source,
                    "navigation_action": navigation_action,
                }
            )

        for field in (
            "id",
            "reference_type",
            "reference_id",
            "taxable_amount_paise",
            "cgst_paise",
            "sgst_paise",
            "igst_paise",
            "total_tax_paise",
            "tax_period",
            "created_at",
        ):
            value = getattr(record, field)
            add(
                "tax_record",
                record.id,
                field,
                _status_value(value) if hasattr(value, "value") else value,
                record.created_at,
                "tax_records",
                f"/api/v1/tax/intelligence/records/{record.id}/detail",
            )
        linked = self._linked_source(item)
        for field, value in linked.fields.items():
            add(
                linked.source_kind,
                linked.source_id or record.reference_id,
                field,
                value,
                record.created_at,
                "source_records",
                linked.navigation_action or f"/api/v1/tax/intelligence/records/{record.id}/linked-source",
            )
        for adjustment in item["adjustments"]:
            for field in (
                "id",
                "adjustment_type",
                "refund_id",
                "allocation_sequence",
                "taxable_amount_paise",
                "cgst_paise",
                "sgst_paise",
                "igst_paise",
                "total_tax_paise",
                "tax_period",
            ):
                value = getattr(adjustment, field)
                add(
                    "tax_adjustment",
                    adjustment.id,
                    field,
                    value,
                    adjustment.created_at,
                    "tax_adjustments",
                    f"/api/v1/tax/intelligence/records/{record.id}/adjustments",
                )
        entity_ids = {record.id, record.reference_id}
        if item["transaction"] is not None:
            entity_ids.update({item["transaction"].id, item["transaction"].payment_id})
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_(entity_ids),
            )
            .order_by(sa.desc(FinancialEvent.occurred_at), sa.desc(FinancialEvent.sequence_number))
        ).all()
        for event in events:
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
        return [TaxEvidenceEntryOut.model_validate(entry) for entry in entries[:100]]

    def linked_source(self, record_id: str) -> TaxLinkedSourceOut:
        return self._linked_source(self._require_record(record_id))

    def timeline(self, record_id: str) -> TaxTimelineOut:
        item = self._require_record(record_id)
        record = item["record"]
        entity_ids = {record.id, record.reference_id}
        if item["transaction"] is not None:
            entity_ids.update({item["transaction"].id, item["transaction"].payment_id})
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_(entity_ids),
            )
            .order_by(sa.desc(FinancialEvent.occurred_at), sa.desc(FinancialEvent.sequence_number))
        ).all()
        items: list[TaxTimelineEntryOut] = []
        seen: set[str] = set()
        for event in events:
            payload_text = json.dumps(event.payload or {}, sort_keys=True, default=str)
            if event.entity_id not in entity_ids and record.reference_id not in payload_text and record.id not in payload_text:
                continue
            if event.event_id in seen:
                continue
            seen.add(event.event_id)
            items.append(
                TaxTimelineEntryOut(
                    id=event.event_id,
                    event_type=event.event_type,
                    title=event.event_type.replace(".", " ").replace("_", " ").title(),
                    description=payload_text,
                    occurred_at=event.occurred_at,
                    entity_id=event.entity_id,
                    source="persisted_event",
                )
            )
        return TaxTimelineOut(
            record_id=record.id,
            items=items,
            total=len(items),
            note="Timeline contains committed financial events and persisted record identifiers only.",
        )

    def adjustments(self, record_id: str) -> TaxAdjustmentsOut:
        item = self._require_record(record_id)
        rows = sorted(item["adjustments"], key=lambda row: (row.created_at, row.id))
        return TaxAdjustmentsOut(
            record_id=item["record"].id,
            items=[TaxAdjustmentOut.model_validate(row) for row in rows],
            total=len(rows),
            signed_total_paise=sum(_amount(row.total_tax_paise) for row in rows),
            note="Signed tax adjustments are recorded once per refund allocation and never inferred from matching reference IDs.",
        )
