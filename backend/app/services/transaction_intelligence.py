from __future__ import annotations

import csv
import io
import math
import re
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
from app.core.enums import (
    PaymentMethod,
    PaymentStatus,
    ReconciliationStatus,
    RefundStatus,
    SettlementStatus,
)
from app.core.errors import APIError
from app.models import (
    Alert,
    FinancialEvent,
    Invoice,
    Refund,
    ReconciliationItem,
    Settlement,
    SettlementItem,
    Transaction,
)
from app.schemas.financial import Page
from app.schemas.transaction_intelligence import (
    FAILURE_CATEGORY,
    BreakdownItemOut,
    BreakdownOut,
    DetailOut,
    EvidenceOut,
    ExplorerItemOut,
    FailuresOut,
    FailureCategoryOut,
    InvoiceLinkOut,
    InvoiceOut,
    MetricItemOut,
    PaymentMethodItemOut,
    PaymentMethodsOut,
    RefundRowOut,
    RefundsOut,
    SelectedRangeOut,
    SettlementAllocationOut,
    SettlementsOut,
    SummaryOut,
    TimelineEntryOut,
    TransactionIntelligenceQuery,
    TrendPointOut,
    TrendsOut,
)
from app.services.dashboard import average_order_value, change_bps, safe_bps
from app.services.financial import not_found, utcnow

IST = ZoneInfo("Asia/Kolkata")
CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
PENDING_STATUSES = {PaymentStatus.CREATED, PaymentStatus.AUTHORIZED}
MAX_EXPORT_ROWS = 20_000
MAX_RANGE_SPAN = timedelta(days=366)
MAX_TREND_POINTS = 400
CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
FAILURE_NOTE = "Failure reasons are not persisted in the database; only the Failed status is recorded."
SETTLEMENT_NOTE = (
    "Settlement adjustments are recorded at settlement level and cannot be attributed to an individual transaction."
)
INVOICE_NOTE = (
    "Invoices are linked only through a matching customer_reference; no payment-specific invoice field is persisted."
)


@dataclass(frozen=True)
class ExplorerWindow:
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
    return datetime(value.year, value.month, value.day, tzinfo=IST).astimezone(timezone.utc)


def _ist_midnight(moment: datetime) -> datetime:
    local = moment.astimezone(IST)
    return datetime(local.year, local.month, local.day, tzinfo=IST)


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
        day = local.date() - timedelta(days=local.weekday())
        aligned = datetime.combine(day, time.min)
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


def _inr(paise: int) -> str:
    amount = int(paise)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
    return cleaned or "export"


class TransactionIntelligenceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()

    def resolve_window(self, query: TransactionIntelligenceQuery) -> ExplorerWindow:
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
            return ExplorerWindow(
                "custom",
                "Custom range",
                start,
                end,
                query.date_basis,
                query.granularity,
            )

        if query.range_key is None:
            local_today = _ist_midnight(now)
            return ExplorerWindow(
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
        return ExplorerWindow(key, label, start, end, query.date_basis, query.granularity)

    def _discrepancy_transaction_ids(self) -> Any:
        reconciliation_exists = (
            select(ReconciliationItem.id)
            .where(
                ReconciliationItem.merchant_id == self.merchant_id,
                ReconciliationItem.settlement_id == Settlement.id,
                ReconciliationItem.reconciliation_status.in_(
                    (ReconciliationStatus.DISCREPANCY, ReconciliationStatus.MISSING)
                ),
            )
            .exists()
        )
        return (
            select(SettlementItem.transaction_id)
            .join(
                Settlement,
                sa.and_(
                    Settlement.id == SettlementItem.settlement_id,
                    Settlement.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                sa.or_(
                    sa.and_(
                        Settlement.settlement_status == SettlementStatus.COMPLETED,
                        Settlement.actual_payout_paise != Settlement.expected_payout_paise,
                    ),
                    reconciliation_exists,
                ),
            )
            .distinct()
        )

    def _apply_filters(
        self,
        stmt: Any,
        query: TransactionIntelligenceQuery,
        date_column: Any,
        window: ExplorerWindow,
    ) -> Any:
        stmt = stmt.where(
            Transaction.merchant_id == self.merchant_id,
            date_column >= window.start,
            date_column < window.end,
        )
        if query.search:
            escaped = query.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                sa.or_(
                    Transaction.id.ilike(pattern, escape="\\"),
                    Transaction.payment_id.ilike(pattern, escape="\\"),
                    Transaction.order_id.ilike(pattern, escape="\\"),
                    Transaction.customer_reference.ilike(pattern, escape="\\"),
                )
            )
        for field, value in (
            (Transaction.payment_id, query.payment_id),
            (Transaction.order_id, query.order_id),
            (Transaction.customer_reference, query.customer_reference),
        ):
            if value:
                stmt = stmt.where(field == value)
        if query.invoice_reference:
            escaped = query.invoice_reference.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            invoice_exists = (
                select(Invoice.id)
                .where(
                    Invoice.merchant_id == self.merchant_id,
                    Invoice.customer_reference == Transaction.customer_reference,
                    Invoice.invoice_number.ilike(pattern, escape="\\"),
                )
                .exists()
            )
            stmt = stmt.where(invoice_exists)
        if query.settlement_reference:
            escaped = query.settlement_reference.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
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
                    SettlementItem.transaction_id == Transaction.id,
                    Settlement.settlement_reference.ilike(pattern, escape="\\"),
                )
                .exists()
            )
            stmt = stmt.where(settlement_exists)
        if query.payment_method is not None:
            stmt = stmt.where(Transaction.payment_method == query.payment_method)
        if query.status is not None:
            stmt = stmt.where(Transaction.payment_status == query.status)
        if query.refund_status is not None:
            refund_exists = (
                select(Refund.id)
                .where(
                    Refund.merchant_id == self.merchant_id,
                    Refund.transaction_id == Transaction.id,
                    Refund.refund_status == query.refund_status,
                )
                .exists()
            )
            stmt = stmt.where(refund_exists)
        if query.settlement_status is not None:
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
                    SettlementItem.transaction_id == Transaction.id,
                    Settlement.settlement_status == query.settlement_status,
                )
                .exists()
            )
            stmt = stmt.where(settlement_exists)
        if query.min_amount_paise is not None:
            stmt = stmt.where(Transaction.amount_paise >= query.min_amount_paise)
        if query.max_amount_paise is not None:
            stmt = stmt.where(Transaction.amount_paise <= query.max_amount_paise)
        if query.failure_category is not None:
            if query.failure_category != FAILURE_CATEGORY:
                raise APIError(
                    400,
                    "invalid_failure_category",
                    "Unsupported failure category.",
                    {"failure_category": query.failure_category, "allowed": [FAILURE_CATEGORY]},
                )
            stmt = stmt.where(Transaction.payment_status == PaymentStatus.FAILED)
        if query.discrepancy == "associated":
            stmt = stmt.where(Transaction.id.in_(self._discrepancy_transaction_ids()))
        elif query.discrepancy == "none":
            stmt = stmt.where(Transaction.id.notin_(self._discrepancy_transaction_ids()))
        return stmt

    def _filtered_statement(
        self,
        query: TransactionIntelligenceQuery,
        window: ExplorerWindow,
    ) -> Any:
        date_column = getattr(Transaction, window.date_basis)
        return self._apply_filters(select(Transaction), query, date_column, window)

    def _sort_column(self, sort_by: str) -> Any:
        columns = {
            "created_at": Transaction.created_at,
            "updated_at": Transaction.updated_at,
            "captured_at": Transaction.captured_at,
            "amount_paise": Transaction.amount_paise,
            "fee_paise": Transaction.fee_paise,
            "payment_id": Transaction.payment_id,
            "id": Transaction.id,
        }
        if sort_by not in columns:
            raise APIError(
                400,
                "invalid_sort_field",
                "The requested sort field is not supported.",
                {"sort_by": sort_by, "allowed": sorted(columns)},
            )
        return columns[sort_by]

    def _ordered_statement(self, stmt: Any, query: TransactionIntelligenceQuery) -> Any:
        direction = sa.asc if query.sort_order == "asc" else sa.desc
        return stmt.order_by(direction(self._sort_column(query.sort_by)), sa.asc(Transaction.id))

    def _transaction_rows(
        self,
        query: TransactionIntelligenceQuery,
        window: ExplorerWindow,
        *,
        page: int | None = None,
        page_size: int | None = None,
    ) -> tuple[list[Transaction], int]:
        stmt = self._filtered_statement(query, window)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        if page is not None and page_size is not None:
            stmt = self._ordered_statement(stmt, query).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt).all()), total

    def _records(self, transactions: list[Transaction]) -> list[dict[str, Any]]:
        if not transactions:
            return []
        ids = [transaction.id for transaction in transactions]
        refund_rows = self.db.scalars(
            select(Refund)
            .where(Refund.merchant_id == self.merchant_id, Refund.transaction_id.in_(ids))
            .order_by(sa.asc(Refund.created_at), sa.asc(Refund.id))
        ).all()
        refunds: dict[str, list[Refund]] = {}
        for refund in refund_rows:
            refunds.setdefault(refund.transaction_id, []).append(refund)

        item_rows = self.db.execute(
            select(SettlementItem, Settlement)
            .join(
                Settlement,
                sa.and_(
                    Settlement.id == SettlementItem.settlement_id,
                    Settlement.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(SettlementItem.merchant_id == self.merchant_id, SettlementItem.transaction_id.in_(ids))
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).all()
        items: dict[str, list[tuple[SettlementItem, Settlement]]] = {}
        for item, settlement in item_rows:
            items.setdefault(item.transaction_id, []).append((item, settlement))
        all_settlement_ids = {settlement.id for _, settlement in item_rows}
        discrepancy_settlements: dict[str, bool] = {}
        if all_settlement_ids:
            discrepancy_ids = set(
                self.db.scalars(
                    select(ReconciliationItem.settlement_id)
                    .where(
                        ReconciliationItem.merchant_id == self.merchant_id,
                        ReconciliationItem.settlement_id.in_(all_settlement_ids),
                        ReconciliationItem.reconciliation_status.in_(
                            (ReconciliationStatus.DISCREPANCY, ReconciliationStatus.MISSING)
                        ),
                    )
                    .distinct()
                ).all()
            )
            discrepancy_settlements = {
                settlement_id: settlement_id in discrepancy_ids for settlement_id in all_settlement_ids
            }

        references = list({transaction.customer_reference for transaction in transactions})
        invoice_rows = self.db.scalars(
            select(Invoice)
            .where(Invoice.merchant_id == self.merchant_id, Invoice.customer_reference.in_(references))
            .order_by(sa.desc(Invoice.issued_at), sa.asc(Invoice.id))
        ).all()
        invoices: dict[str, Invoice] = {}
        for invoice in invoice_rows:
            invoices.setdefault(invoice.customer_reference, invoice)

        records: list[dict[str, Any]] = []
        for transaction in transactions:
            transaction_refunds = refunds.get(transaction.id, [])
            processed = [
                refund for refund in transaction_refunds if refund.refund_status == RefundStatus.PROCESSED
            ]
            pending = [refund for refund in transaction_refunds if refund.refund_status == RefundStatus.PENDING]
            failed = [refund for refund in transaction_refunds if refund.refund_status == RefundStatus.FAILED]
            processed_paise = sum(int(refund.amount_paise) for refund in processed)
            pending_paise = sum(int(refund.amount_paise) for refund in pending)
            if processed:
                derived_refund_status: RefundStatus | None = RefundStatus.PROCESSED
            elif pending:
                derived_refund_status = RefundStatus.PENDING
            elif failed:
                derived_refund_status = RefundStatus.FAILED
            else:
                derived_refund_status = None

            transaction_items = items.get(transaction.id, [])
            allocated = sum(int(item.amount_paise) for item, _ in transaction_items)
            item_fees = sum(int(item.fee_paise) for item, _ in transaction_items)
            item_gst = sum(int(item.gst_paise) for item, _ in transaction_items)
            item_refunds = sum(int(item.refund_paise) for item, _ in transaction_items)
            item_net = sum(int(item.net_amount_paise) for item, _ in transaction_items)
            settlement_ids: list[str] = []
            settlement_references: list[str] = []
            settlement_statuses: list[str] = []
            discrepancy_associated = False
            for _, settlement in transaction_items:
                if settlement.id not in settlement_ids:
                    settlement_ids.append(settlement.id)
                    settlement_references.append(settlement.settlement_reference)
                    settlement_statuses.append(_status_value(settlement.settlement_status))
                if settlement.settlement_status == SettlementStatus.COMPLETED and (
                    settlement.actual_payout_paise != settlement.expected_payout_paise
                ):
                    discrepancy_associated = True
            if not discrepancy_associated and settlement_ids:
                discrepancy_associated = any(
                    discrepancy_settlements.get(settlement_id, False)
                    for settlement_id in settlement_ids
                )

            if allocated <= 0:
                allocation_status: Literal["unallocated", "partial", "allocated"] = "unallocated"
            elif allocated >= transaction.amount_paise:
                allocation_status = "allocated"
            else:
                allocation_status = "partial"

            net_paise = transaction.amount_paise - transaction.fee_paise - transaction.gst_paise
            failed = transaction.payment_status == PaymentStatus.FAILED
            invoice = invoices.get(transaction.customer_reference)
            records.append(
                {
                    "id": transaction.id,
                    "merchant_id": transaction.merchant_id,
                    "payment_id": transaction.payment_id,
                    "order_id": transaction.order_id,
                    "customer_reference": transaction.customer_reference,
                    "amount_paise": transaction.amount_paise,
                    "currency": transaction.currency,
                    "payment_method": transaction.payment_method,
                    "payment_status": transaction.payment_status,
                    "fee_paise": transaction.fee_paise,
                    "gst_paise": transaction.gst_paise,
                    "captured_at": transaction.captured_at,
                    "created_at": transaction.created_at,
                    "updated_at": transaction.updated_at,
                    "data_source": transaction.data_source,
                    "net_paise": net_paise,
                    "refund_amount_paise": processed_paise,
                    "refund_status": derived_refund_status,
                    "settlement_allocation_status": allocation_status,
                    "settlement_statuses": settlement_statuses,
                    "settlement_references": settlement_references,
                    "allocated_amount_paise": allocated,
                    "invoice_reference": invoice.invoice_number if invoice else None,
                    "failure_reason": None,
                    "failure_category": FAILURE_CATEGORY if failed else None,
                    "net_contribution_paise": net_paise - processed_paise,
                    "discrepancy_associated": discrepancy_associated,
                    "processed_refund_count": len(processed),
                    "pending_refund_paise": pending_paise,
                    "item_refunds_paise": item_refunds,
                    "item_fees_paise": item_fees,
                    "item_gst_paise": item_gst,
                    "item_net_paise": item_net,
                }
            )
        return records

    def _lightweight_explorer_item(self, transaction: Transaction) -> ExplorerItemOut:
        net_paise = int(transaction.amount_paise) - int(transaction.fee_paise) - int(transaction.gst_paise)
        failed = transaction.payment_status == PaymentStatus.FAILED
        return ExplorerItemOut(
            id=transaction.id,
            merchant_id=transaction.merchant_id,
            payment_id=transaction.payment_id,
            order_id=transaction.order_id,
            customer_reference=transaction.customer_reference,
            amount_paise=int(transaction.amount_paise),
            currency=transaction.currency,
            payment_method=transaction.payment_method,
            payment_status=transaction.payment_status,
            fee_paise=int(transaction.fee_paise),
            gst_paise=int(transaction.gst_paise),
            captured_at=transaction.captured_at,
            created_at=transaction.created_at,
            updated_at=transaction.updated_at,
            data_source=transaction.data_source,
            net_paise=net_paise,
            refund_amount_paise=0,
            refund_status=None,
            settlement_allocation_status="unallocated",
            settlement_statuses=[],
            settlement_references=[],
            allocated_amount_paise=0,
            invoice_reference=None,
            failure_reason=None,
            failure_category=FAILURE_CATEGORY if failed else None,
            net_contribution_paise=net_paise,
            discrepancy_associated=False,
        )

    def _summary_rows(
        self,
        query: TransactionIntelligenceQuery,
        window: ExplorerWindow,
    ) -> list[dict[str, Any]]:
        transactions, _ = self._transaction_rows(query, window)
        if not transactions:
            return []
        ids = [transaction.id for transaction in transactions]
        refund_buckets: dict[str, dict[str, int]] = {}
        for transaction_id, refund_status, count, amount in self.db.execute(
            select(
                Refund.transaction_id,
                Refund.refund_status,
                func.count(Refund.id),
                func.coalesce(func.sum(Refund.amount_paise), 0),
            )
            .where(Refund.merchant_id == self.merchant_id, Refund.transaction_id.in_(ids))
            .group_by(Refund.transaction_id, Refund.refund_status)
        ).all():
            bucket = refund_buckets.setdefault(
                str(transaction_id),
                {"processed_count": 0, "processed_paise": 0, "pending_count": 0, "pending_paise": 0, "failed_count": 0},
            )
            status = _status_value(refund_status)
            if status == "processed":
                bucket["processed_count"] = int(count)
                bucket["processed_paise"] = int(amount)
            elif status == "pending":
                bucket["pending_count"] = int(count)
                bucket["pending_paise"] = int(amount)
            elif status == "failed":
                bucket["failed_count"] = int(count)

        settlement_buckets: dict[str, dict[str, Any]] = {}
        for transaction_id, settlement_status, allocated in self.db.execute(
            select(
                SettlementItem.transaction_id,
                Settlement.settlement_status,
                func.coalesce(func.sum(SettlementItem.amount_paise), 0),
            )
            .join(
                Settlement,
                sa.and_(
                    Settlement.id == SettlementItem.settlement_id,
                    Settlement.merchant_id == SettlementItem.merchant_id,
                ),
            )
            .where(SettlementItem.merchant_id == self.merchant_id, SettlementItem.transaction_id.in_(ids))
            .group_by(SettlementItem.transaction_id, Settlement.settlement_status)
        ).all():
            bucket = settlement_buckets.setdefault(str(transaction_id), {"allocated": 0, "statuses": []})
            bucket["allocated"] += int(allocated)
            status = _status_value(settlement_status)
            if status not in bucket["statuses"]:
                bucket["statuses"].append(status)

        reconciliation_exists = (
            select(ReconciliationItem.id)
            .where(
                ReconciliationItem.merchant_id == self.merchant_id,
                ReconciliationItem.settlement_id == Settlement.id,
                ReconciliationItem.reconciliation_status.in_(
                    (ReconciliationStatus.DISCREPANCY, ReconciliationStatus.MISSING)
                ),
            )
            .exists()
        )
        discrepancy_ids = {
            str(transaction_id)
            for transaction_id in self.db.scalars(
                select(SettlementItem.transaction_id)
                .join(
                    Settlement,
                    sa.and_(
                        Settlement.id == SettlementItem.settlement_id,
                        Settlement.merchant_id == SettlementItem.merchant_id,
                    ),
                )
                .where(
                    SettlementItem.merchant_id == self.merchant_id,
                    SettlementItem.transaction_id.in_(ids),
                    sa.or_(
                        sa.and_(
                            Settlement.settlement_status == SettlementStatus.COMPLETED,
                            Settlement.actual_payout_paise != Settlement.expected_payout_paise,
                        ),
                        reconciliation_exists,
                    ),
                )
                .distinct()
            ).all()
        }

        rows: list[dict[str, Any]] = []
        for transaction in transactions:
            refunds = refund_buckets.get(transaction.id, {})
            settlement = settlement_buckets.get(transaction.id, {"allocated": 0, "statuses": []})
            processed = int(refunds.get("processed_count", 0))
            pending = int(refunds.get("pending_count", 0))
            failed_refunds = int(refunds.get("failed_count", 0))
            refund_status = "processed" if processed else "pending" if pending else "failed" if failed_refunds else "none"
            rows.append(
                {
                    "id": transaction.id,
                    "payment_id": transaction.payment_id,
                    "payment_status": transaction.payment_status,
                    "payment_method": transaction.payment_method,
                    "amount_paise": int(transaction.amount_paise),
                    "fee_paise": int(transaction.fee_paise),
                    "gst_paise": int(transaction.gst_paise),
                    "created_at": transaction.created_at,
                    "updated_at": transaction.updated_at,
                    "captured_at": transaction.captured_at,
                    "refund_amount_paise": int(refunds.get("processed_paise", 0)),
                    "processed_refund_count": processed,
                    "pending_refund_paise": int(refunds.get("pending_paise", 0)),
                    "refund_status": refund_status,
                    "allocated_amount_paise": int(settlement["allocated"]),
                    "settlement_statuses": list(settlement["statuses"]),
                    "discrepancy_associated": transaction.id in discrepancy_ids,
                }
            )
        return rows

    def _metric_values(self, records: list[dict[str, Any]]) -> dict[str, int]:
        captured = [item for item in records if item["payment_status"] in CAPTURED_STATUSES]
        failed = [item for item in records if item["payment_status"] == PaymentStatus.FAILED]
        pending = [item for item in records if item["payment_status"] in PENDING_STATUSES]
        total = len(records)
        gross = sum(int(item["amount_paise"]) for item in captured)
        captured_count = len(captured)
        failed_count = len(failed)
        processed_refund = sum(int(item["refund_amount_paise"]) for item in records)
        fees = sum(int(item["fee_paise"]) for item in records)
        gst = sum(int(item["gst_paise"]) for item in records)
        return {
            "total_transactions": total,
            "successful_payments": captured_count,
            "failed_payments": failed_count,
            "pending_payments": len(pending),
            "gross_captured_paise": gross,
            "captured_count": captured_count,
            "failed_count": failed_count,
            "pending_count": len(pending),
            "success_rate_bps": safe_bps(captured_count, total),
            "failure_rate_bps": safe_bps(failed_count, total),
            "average_captured_paise": average_order_value(gross, captured_count),
            "refunded_count": sum(int(item["processed_refund_count"]) for item in records),
            "processed_refund_paise": processed_refund,
            "processing_fees_paise": fees,
            "processing_gst_paise": gst,
            "expected_net_contribution_paise": gross - processed_refund - fees - gst,
            "unsettled_payment_paise": sum(
                max(0, int(item["amount_paise"]) - int(item["allocated_amount_paise"]))
                for item in captured
            ),
        }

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

    def _breakdown(
        self,
        key: str,
        label: str,
        count: int,
        amount_paise: int,
        denominator: int,
    ) -> BreakdownItemOut:
        return BreakdownItemOut(
            key=key,
            label=label,
            count=int(count),
            amount_paise=int(amount_paise),
            percentage_bps=safe_bps(count, denominator),
        )

    def _selected_range(self, window: ExplorerWindow) -> SelectedRangeOut:
        return SelectedRangeOut(
            key=window.key,
            label=window.label,
            start=window.start,
            end=window.end,
            date_basis=window.date_basis,
            granularity=window.granularity,
            timezone=window.timezone,
        )

    @staticmethod
    def _primary_settlement_status(statuses: list[str]) -> str:
        for status in ("completed", "processing", "pending", "failed"):
            if status in statuses:
                return status
        return "none"

    @staticmethod
    def _primary_refund_status(item: dict[str, Any]) -> str:
        value = item["refund_status"]
        return _status_value(value) if value is not None else "none"

    @staticmethod
    def _event_title(event_type: str) -> str:
        return event_type.replace(".", " ").replace("_", " ").title()

    def summary(self, query: TransactionIntelligenceQuery) -> SummaryOut:
        window = self.resolve_window(query)
        records = self._summary_rows(query, window)
        previous_window = replace(
            window,
            key="previous",
            label="Previous period",
            start=window.start - (window.end - window.start),
            end=window.start,
        )
        previous_records = self._summary_rows(query, previous_window)
        current = self._metric_values(records)
        previous = self._metric_values(previous_records)
        total = len(records)

        kpi_specs = (
            ("total_transactions", "Total transactions", "count", "All transactions in the selected range"),
            ("successful_payments", "Successful payments", "count", "Captured, refunded and partially refunded"),
            ("failed_payments", "Failed payments", "count", "Transactions recorded with Failed status"),
            ("pending_payments", "Pending payments", "count", "Created or authorized transactions"),
        )
        kpis = {
            key: self._metric_item(key, label, current[key], previous[key], unit, caption)
            for key, label, unit, caption in kpi_specs
        }
        metric_specs = (
            ("gross_captured_paise", "Gross captured", "paise", "Captured transaction amount"),
            ("captured_count", "Captured count", "count", "Transactions in a captured state"),
            ("failed_count", "Failed count", "count", "Transactions with Failed status"),
            ("pending_count", "Pending count", "count", "Transactions awaiting capture"),
            ("success_rate_bps", "Success rate", "bps", "Captured transactions divided by all transactions"),
            ("failure_rate_bps", "Failure rate", "bps", "Failed transactions divided by all transactions"),
            ("average_captured_paise", "Average captured", "paise", "Gross captured divided by captured count"),
            ("refunded_count", "Refunded count", "count", "Processed refund records"),
            ("processed_refund_paise", "Processed refunds", "paise", "Sum of processed refund amounts"),
            ("processing_fees_paise", "Processing fees", "paise", "Recorded transaction processing fees"),
            ("processing_gst_paise", "Processing GST", "paise", "Recorded GST on processing fees"),
            (
                "expected_net_contribution_paise",
                "Expected net contribution",
                "paise",
                "Gross captured less refunds, fees and GST",
            ),
            ("unsettled_payment_paise", "Unsettled payments", "paise", "Captured amount without settlement allocation"),
        )
        metrics = {
            key: self._metric_item(key, label, current[key], previous[key], unit, caption)
            for key, label, unit, caption in metric_specs
        }

        status_breakdown = [
            self._breakdown(
                _status_value(status),
                _status_value(status),
                sum(1 for item in records if item["payment_status"] == status),
                sum(int(item["amount_paise"]) for item in records if item["payment_status"] == status),
                total,
            )
            for status in PaymentStatus
        ]
        method_breakdown = [
            self._breakdown(
                _status_value(method),
                _status_value(method),
                sum(1 for item in records if item["payment_method"] == method),
                sum(int(item["amount_paise"]) for item in records if item["payment_method"] == method),
                total,
            )
            for method in PaymentMethod
        ]
        refund_breakdown = [
            self._breakdown(
                status,
                status.title(),
                sum(1 for item in records if self._primary_refund_status(item) == status),
                sum(
                    int(item["refund_amount_paise"])
                    for item in records
                    if self._primary_refund_status(item) == status
                ),
                total,
            )
            for status in ("processed", "pending", "failed", "none")
        ]
        settlement_breakdown = [
            self._breakdown(
                status,
                status.title() if status != "none" else "No settlement",
                sum(1 for item in records if self._primary_settlement_status(item["settlement_statuses"]) == status),
                sum(
                    int(item["amount_paise"])
                    for item in records
                    if self._primary_settlement_status(item["settlement_statuses"]) == status
                ),
                total,
            )
            for status in ("completed", "processing", "pending", "failed", "none")
        ]
        return SummaryOut(
            selected_range=self._selected_range(window),
            kpis=kpis,
            metrics=metrics,
            status_breakdown=status_breakdown,
            payment_method_breakdown=method_breakdown,
            refund_status_breakdown=refund_breakdown,
            settlement_status_breakdown=settlement_breakdown,
            generated_at=utcnow(),
        )

    def trends(self, query: TransactionIntelligenceQuery) -> TrendsOut:
        window = self.resolve_window(query)
        date_column = getattr(Transaction, window.date_basis)
        refund_agg = (
            select(
                Refund.transaction_id.label("transaction_id"),
                func.coalesce(func.sum(Refund.amount_paise), 0).label("refund_paise"),
            )
            .where(
                Refund.merchant_id == self.merchant_id,
                Refund.refund_status == RefundStatus.PROCESSED,
                Refund.processed_at >= window.start - MAX_RANGE_SPAN,
                Refund.processed_at < window.end + timedelta(days=1),
            )
            .group_by(Refund.transaction_id)
            .subquery("transaction_refund_agg")
        )
        bucket = func.date_trunc(
            sa.literal(query.granularity),
            func.timezone("Asia/Kolkata", date_column),
        ).label("bucket")
        captured_amount = case(
            (Transaction.payment_status.in_(CAPTURED_STATUSES), Transaction.amount_paise),
            else_=0,
        )
        successful_count = case(
            (Transaction.payment_status.in_(CAPTURED_STATUSES), 1),
            else_=0,
        )
        failed_count = case((Transaction.payment_status == PaymentStatus.FAILED, 1), else_=0)
        stmt = (
            select(
                bucket,
                func.count(Transaction.id).label("transaction_count"),
                func.coalesce(func.sum(successful_count), 0).label("successful_count"),
                func.coalesce(func.sum(failed_count), 0).label("failed_count"),
                func.coalesce(func.sum(captured_amount), 0).label("captured_amount_paise"),
                func.coalesce(func.sum(Transaction.fee_paise), 0).label("processing_fees_paise"),
                func.coalesce(func.sum(Transaction.gst_paise), 0).label("processing_gst_paise"),
                func.coalesce(func.sum(refund_agg.c.refund_paise), 0).label("refund_amount_paise"),
            )
            .select_from(
                sa.outerjoin(
                    Transaction,
                    refund_agg,
                    refund_agg.c.transaction_id == Transaction.id,
                )
            )
        )
        stmt = self._apply_filters(stmt, query, date_column, window)
        rows = self.db.execute(stmt.group_by(bucket).order_by(sa.asc(bucket))).all()

        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, query.granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, query.granularity)
        if not buckets:
            buckets = [_align_bucket(window.start, query.granularity)]
        grouped: dict[datetime, dict[str, int]] = {}
        for row in rows:
            values = row._mapping
            raw_bucket = values["bucket"]
            if isinstance(raw_bucket, datetime):
                key = raw_bucket.replace(tzinfo=None)
            else:
                key = datetime.fromisoformat(str(raw_bucket))
            grouped[key] = {
                "transaction_count": int(values["transaction_count"]),
                "successful_count": int(values["successful_count"]),
                "failed_count": int(values["failed_count"]),
                "captured_amount_paise": int(values["captured_amount_paise"]),
                "processing_fees_paise": int(values["processing_fees_paise"]),
                "processing_gst_paise": int(values["processing_gst_paise"]),
                "refund_amount_paise": int(values["refund_amount_paise"]),
            }

        points: list[TrendPointOut] = []
        for bucket_start in buckets:
            local_key = bucket_start.astimezone(IST).replace(tzinfo=None)
            values = grouped.get(
                local_key,
                {
                    "transaction_count": 0,
                    "successful_count": 0,
                    "failed_count": 0,
                    "captured_amount_paise": 0,
                    "processing_fees_paise": 0,
                    "processing_gst_paise": 0,
                    "refund_amount_paise": 0,
                },
            )
            count = values["transaction_count"]
            captured_count = values["successful_count"]
            failed = values["failed_count"]
            points.append(
                TrendPointOut(
                    start=bucket_start,
                    label=_bucket_label(bucket_start, query.granularity),
                    transaction_count=count,
                    successful_count=captured_count,
                    failed_count=failed,
                    captured_amount_paise=values["captured_amount_paise"],
                    success_rate_bps=safe_bps(captured_count, count),
                    failure_rate_bps=safe_bps(failed, count),
                    average_captured_paise=average_order_value(values["captured_amount_paise"], captured_count),
                    processing_fees_paise=values["processing_fees_paise"],
                    processing_gst_paise=values["processing_gst_paise"],
                    refund_amount_paise=values["refund_amount_paise"],
                )
            )
        return TrendsOut(
            selected_range=self._selected_range(window),
            granularity=query.granularity,
            points=points,
        )

    def payment_methods(self, query: TransactionIntelligenceQuery) -> PaymentMethodsOut:
        window = self.resolve_window(query)
        records = self._summary_rows(query, window)
        total = len(records)
        items: list[PaymentMethodItemOut] = []
        for method in PaymentMethod:
            matching = [item for item in records if item["payment_method"] == method]
            successful = [item for item in matching if item["payment_status"] in CAPTURED_STATUSES]
            failed = [item for item in matching if item["payment_status"] == PaymentStatus.FAILED]
            gross = sum(int(item["amount_paise"]) for item in successful)
            items.append(
                PaymentMethodItemOut(
                    key=_status_value(method),
                    label=_status_value(method),
                    transaction_count=len(matching),
                    captured_amount_paise=gross,
                    successful_count=len(successful),
                    failed_count=len(failed),
                    success_rate_bps=safe_bps(len(successful), len(matching)),
                    average_captured_paise=average_order_value(gross, len(successful)),
                    processing_fees_paise=sum(int(item["fee_paise"]) for item in matching),
                    processing_gst_paise=sum(int(item["gst_paise"]) for item in matching),
                    percentage_bps=safe_bps(len(matching), total),
                )
            )
        return PaymentMethodsOut(items=items)

    def failures(self, query: TransactionIntelligenceQuery) -> FailuresOut:
        window = self.resolve_window(query)
        records = self._summary_rows(query, window)
        failed = [item for item in records if item["payment_status"] == PaymentStatus.FAILED]
        failed_count = len(failed)
        total_count = len(records)
        categories: list[FailureCategoryOut] = []
        if failed_count:
            categories.append(
                FailureCategoryOut(
                    key="failure_reason_not_recorded",
                    label=FAILURE_CATEGORY,
                    count=failed_count,
                    percentage_bps=10_000,
                )
            )
        by_method = [
            FailureCategoryOut(
                key=_status_value(method),
                label=_status_value(method),
                count=sum(1 for item in failed if item["payment_method"] == method),
                percentage_bps=safe_bps(
                    sum(1 for item in failed if item["payment_method"] == method),
                    failed_count,
                ),
            )
            for method in PaymentMethod
        ]
        date_column = getattr(Transaction, window.date_basis)
        recent_stmt = (
            self._apply_filters(select(Transaction), query, date_column, window)
            .where(Transaction.payment_status == PaymentStatus.FAILED)
            .order_by(sa.desc(date_column), sa.asc(Transaction.id))
            .limit(5)
        )
        recent_transactions = list(self.db.scalars(recent_stmt).all())
        return FailuresOut(
            total_failed_count=failed_count,
            failure_rate_bps=safe_bps(failed_count, total_count),
            categories=categories,
            by_payment_method=by_method,
            recent_failed=[self._lightweight_explorer_item(item) for item in recent_transactions],
            note=FAILURE_NOTE,
        )

    def explorer(self, query: TransactionIntelligenceQuery) -> Page[ExplorerItemOut]:
        window = self.resolve_window(query)
        transactions, total = self._transaction_rows(query, window, page=query.page, page_size=query.page_size)
        items = [ExplorerItemOut.model_validate(item) for item in self._records(transactions)]
        return Page[ExplorerItemOut](
            items=items,
            total=total,
            page=query.page,
            page_size=query.page_size,
            total_pages=math.ceil(total / query.page_size) if total else 0,
        )

    def _require_transaction(self, payment_id: str) -> Transaction:
        transaction = self.db.scalar(
            select(Transaction).where(
                Transaction.merchant_id == self.merchant_id,
                Transaction.payment_id == payment_id,
            )
        )
        if transaction is None:
            raise not_found("Payment", payment_id)
        return transaction

    def detail(self, payment_id: str) -> DetailOut:
        transaction = self._require_transaction(payment_id)
        record = self._records([transaction])[0]
        return DetailOut.model_validate(
            {
                **record,
                "authorized_at": None,
                "failed_at": None,
                "data_freshness_at": utcnow(),
            }
        )

    def timeline(self, payment_id: str) -> list[TimelineEntryOut]:
        transaction = self._require_transaction(payment_id)
        entries: dict[str, dict[str, Any]] = {}
        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_((transaction.id, transaction.payment_id, transaction.order_id)),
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
                "data_source": _status_value(event.payload.get("data_source") or transaction.data_source),
            }
        recorded = (
            ("created", "payment.created", "Payment record created", transaction.created_at),
            (
                "captured",
                "payment.captured",
                "Payment captured",
                transaction.captured_at,
            ),
            ("updated", "payment.updated", "Payment record updated", transaction.updated_at),
        )
        for suffix, event_type, title, moment in recorded:
            if moment is None:
                continue
            entries[f"recorded:{transaction.id}:{suffix}"] = {
                "id": f"recorded:{transaction.id}:{suffix}",
                "event_type": event_type,
                "title": title,
                "description": f"Authoritative {suffix} timestamp on the transaction record",
                "occurred_at": moment,
                "entity_id": transaction.id,
                "source": "recorded_timestamp",
                "data_source": _status_value(transaction.data_source),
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

    def _item_totals(self, transaction_id: str) -> dict[str, int]:
        rows = self.db.execute(
            select(SettlementItem)
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.transaction_id == transaction_id,
            )
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).scalars().all()
        return {
            "allocated": sum(int(item.amount_paise) for item in rows),
            "fee": sum(int(item.fee_paise) for item in rows),
            "gst": sum(int(item.gst_paise) for item in rows),
            "refund": sum(int(item.refund_paise) for item in rows),
            "net": sum(int(item.net_amount_paise) for item in rows),
        }

    def breakdown(self, payment_id: str) -> BreakdownOut:
        transaction = self._require_transaction(payment_id)
        refund_rows = self.db.scalars(
            select(Refund).where(
                Refund.merchant_id == self.merchant_id,
                Refund.transaction_id == transaction.id,
            )
        ).all()
        processed = sum(
            int(refund.amount_paise)
            for refund in refund_rows
            if refund.refund_status == RefundStatus.PROCESSED
        )
        pending = sum(
            int(refund.amount_paise)
            for refund in refund_rows
            if refund.refund_status == RefundStatus.PENDING
        )
        totals = self._item_totals(transaction.id)
        gross = (
            transaction.amount_paise
            if transaction.payment_status in CAPTURED_STATUSES
            else 0
        )
        signed_adjustment = 0
        expected_net = gross - transaction.fee_paise - transaction.gst_paise - processed + signed_adjustment
        notes = [
            FAILURE_NOTE if transaction.payment_status == PaymentStatus.FAILED else "No failure reason is persisted.",
            SETTLEMENT_NOTE,
            "Settlement deductions are read from recorded settlement item allocations.",
        ]
        return BreakdownOut(
            gross_captured_paise=gross,
            processing_fees_paise=transaction.fee_paise,
            processing_gst_paise=transaction.gst_paise,
            processed_refund_paise=processed,
            pending_refund_paise=pending,
            eligible_settlement_refund_deduction_paise=totals["refund"],
            signed_adjustment_paise=signed_adjustment,
            expected_net_contribution_paise=expected_net,
            total_allocated_settlement_contribution_paise=totals["net"],
            remaining_unallocated_paise=expected_net - totals["net"],
            notes=notes,
        )

    def settlements(self, payment_id: str) -> SettlementsOut:
        transaction = self._require_transaction(payment_id)
        rows = self.db.execute(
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
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).all()
        items = [
            SettlementAllocationOut(
                settlement_id=settlement.id,
                settlement_reference=settlement.settlement_reference,
                item_id=item.id,
                allocated_amount_paise=item.amount_paise,
                fee_paise=item.fee_paise,
                gst_paise=item.gst_paise,
                refund_paise=item.refund_paise,
                net_contribution_paise=item.net_amount_paise,
                created_at=item.created_at,
                settlement_status=settlement.settlement_status,
                settlement_date=settlement.settlement_date,
                actual_payout_paise=(
                    settlement.actual_payout_paise
                    if settlement.settlement_status == SettlementStatus.COMPLETED
                    else None
                ),
                utr_reference=settlement.utr_reference,
                detail_url=f"/settlements/{settlement.id}/detail",
            )
            for item, settlement in rows
        ]
        return SettlementsOut(items=items, total=len(items), note=SETTLEMENT_NOTE)

    def refunds(self, payment_id: str) -> RefundsOut:
        transaction = self._require_transaction(payment_id)
        refund_rows = self.db.scalars(
            select(Refund)
            .where(Refund.merchant_id == self.merchant_id, Refund.transaction_id == transaction.id)
            .order_by(sa.asc(Refund.initiated_at), sa.asc(Refund.id))
        ).all()
        totals = self._item_totals(transaction.id)
        remaining = totals["refund"]
        deduction: dict[str, int] = {}
        for refund in sorted(
            (item for item in refund_rows if item.refund_status == RefundStatus.PROCESSED),
            key=lambda item: (item.processed_at or item.initiated_at, item.id),
        ):
            allocated = min(int(refund.amount_paise), remaining)
            deduction[refund.id] = allocated
            remaining -= allocated
        items = [
            RefundRowOut(
                id=refund.id,
                refund_reference=refund.refund_reference,
                amount_paise=refund.amount_paise,
                refund_status=refund.refund_status,
                refund_reason=refund.refund_reason,
                initiated_at=refund.initiated_at,
                processed_at=refund.processed_at,
                settlement_deduction_paise=deduction.get(refund.id, 0),
                data_source=refund.data_source,
            )
            for refund in refund_rows
        ]
        processed = sum(int(item.amount_paise) for item in items if item.refund_status == RefundStatus.PROCESSED)
        pending = sum(int(item.amount_paise) for item in items if item.refund_status == RefundStatus.PENDING)
        return RefundsOut(
            items=items,
            total=len(items),
            processed_refund_paise=processed,
            pending_refund_paise=pending,
            remaining_refundable_paise=max(0, transaction.amount_paise - processed - pending),
        )

    def invoice(self, payment_id: str) -> InvoiceOut:
        transaction = self._require_transaction(payment_id)
        invoice = self.db.scalar(
            select(Invoice)
            .where(
                Invoice.merchant_id == self.merchant_id,
                Invoice.customer_reference == transaction.customer_reference,
            )
            .order_by(sa.desc(Invoice.issued_at), sa.asc(Invoice.id))
        )
        if invoice is None:
            return InvoiceOut(invoice=None, note=INVOICE_NOTE)
        return InvoiceOut(
            invoice=InvoiceLinkOut(
                id=invoice.id,
                invoice_number=invoice.invoice_number,
                customer_reference=invoice.customer_reference,
                subtotal_paise=invoice.subtotal_paise,
                tax_amount_paise=invoice.tax_amount_paise,
                total_amount_paise=invoice.total_amount_paise,
                invoice_status=_status_value(invoice.invoice_status),
                issued_at=invoice.issued_at,
                due_at=invoice.due_at,
                paid_at=invoice.paid_at,
                data_source=invoice.data_source,
                payment_contribution_paise=transaction.amount_paise,
                remaining_paise=max(0, invoice.total_amount_paise - transaction.amount_paise),
            ),
            note=INVOICE_NOTE,
        )

    def evidence(self, payment_id: str) -> list[EvidenceOut]:
        transaction = self._require_transaction(payment_id)
        detail_href = f"/transactions/{transaction.payment_id}/detail"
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

        for field in (
            "payment_id",
            "order_id",
            "customer_reference",
            "amount_paise",
            "currency",
            "payment_method",
            "payment_status",
            "fee_paise",
            "gst_paise",
            "captured_at",
            "created_at",
            "updated_at",
            "data_source",
        ):
            value = getattr(transaction, field)
            add(
                "transaction",
                transaction.payment_id,
                field,
                _status_value(value) if hasattr(value, "value") else value,
                transaction.updated_at,
                "transactions",
                detail_href,
            )

        events = self.db.scalars(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == self.merchant_id,
                FinancialEvent.entity_id.in_((transaction.id, transaction.payment_id, transaction.order_id)),
            )
            .order_by(sa.asc(FinancialEvent.occurred_at), sa.asc(FinancialEvent.event_id))
        ).all()
        for event in events:
            add(
                "financial_event",
                event.event_id,
                event.event_type,
                _status_value(event.payload.get("data_source") or transaction.data_source),
                event.occurred_at,
                "financial_events",
                "/events/recent",
            )

        refunds = self.db.scalars(
            select(Refund)
            .where(Refund.merchant_id == self.merchant_id, Refund.transaction_id == transaction.id)
            .order_by(sa.asc(Refund.created_at), sa.asc(Refund.id))
        ).all()
        for refund in refunds:
            href = f"/api/v1/refunds/{refund.id}"
            add("refund", refund.refund_reference, "amount_paise", refund.amount_paise, refund.created_at, "refunds", href)
            add(
                "refund",
                refund.refund_reference,
                "refund_status",
                _status_value(refund.refund_status),
                refund.processed_at or refund.created_at,
                "refunds",
                href,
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
            .where(SettlementItem.merchant_id == self.merchant_id, SettlementItem.transaction_id == transaction.id)
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        ).all()
        for item, settlement in items:
            href = f"/settlements/{settlement.id}/detail"
            for field in ("amount_paise", "fee_paise", "gst_paise", "refund_paise", "net_amount_paise"):
                add(
                    "settlement_allocation",
                    settlement.settlement_reference,
                    field,
                    int(getattr(item, field)),
                    item.created_at,
                    "settlement_items",
                    href,
                )

        invoice = self.db.scalar(
            select(Invoice)
            .where(
                Invoice.merchant_id == self.merchant_id,
                Invoice.customer_reference == transaction.customer_reference,
            )
            .order_by(sa.desc(Invoice.issued_at), sa.asc(Invoice.id))
        )
        if invoice is not None:
            href = f"/api/v1/invoices/{invoice.id}"
            add(
                "invoice",
                invoice.invoice_number,
                "total_amount_paise",
                invoice.total_amount_paise,
                invoice.issued_at,
                "invoices",
                href,
            )
            add(
                "invoice",
                invoice.invoice_number,
                "invoice_status",
                _status_value(invoice.invoice_status),
                invoice.updated_at,
                "invoices",
                href,
            )

        alerts = self.db.scalars(
            select(Alert)
            .where(
                Alert.merchant_id == self.merchant_id,
                Alert.entity_id.in_((transaction.id, transaction.payment_id, transaction.order_id)),
            )
            .order_by(sa.asc(Alert.created_at), sa.asc(Alert.id))
        ).all()
        for alert in alerts:
            add(
                "alert",
                alert.id,
                _status_value(alert.alert_type),
                alert.title,
                alert.created_at,
                "alerts",
                f"/api/v1/alerts/{alert.id}",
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

    def export(self, query: TransactionIntelligenceQuery) -> Response:
        window = self.resolve_window(query)
        transactions, _ = self._transaction_rows(query, window, page=1, page_size=MAX_EXPORT_ROWS + 1)
        if len(transactions) > MAX_EXPORT_ROWS:
            raise APIError(
                400,
                "export_too_large",
                "The export exceeds the 20000 row limit. Narrow the filters and retry.",
                {"max_rows": MAX_EXPORT_ROWS},
            )
        records = self._records(transactions)
        header = [
            "transaction_id",
            "payment_id",
            "order_id",
            "customer_reference",
            "merchant_id",
            "payment_status",
            "refund_status",
            "payment_method",
            "currency",
            "amount_paise",
            "amount_inr",
            "net_paise",
            "net_inr",
            "fee_paise",
            "fee_inr",
            "gst_paise",
            "gst_inr",
            "refund_amount_paise",
            "refund_amount_inr",
            "net_contribution_paise",
            "net_contribution_inr",
            "allocated_amount_paise",
            "settlement_statuses",
            "settlement_references",
            "invoice_reference",
            "failure_reason",
            "failure_category",
            "discrepancy_associated",
            "captured_at",
            "created_at",
            "updated_at",
            "data_source",
        ]
        rows: list[list[Any]] = [header]
        for item in records:
            rows.append(
                [
                    item["id"],
                    item["payment_id"],
                    item["order_id"],
                    item["customer_reference"],
                    item["merchant_id"],
                    _status_value(item["payment_status"]),
                    _status_value(item["refund_status"]) if item["refund_status"] is not None else None,
                    _status_value(item["payment_method"]),
                    item["currency"],
                    item["amount_paise"],
                    _inr(item["amount_paise"]),
                    item["net_paise"],
                    _inr(item["net_paise"]),
                    item["fee_paise"],
                    _inr(item["fee_paise"]),
                    item["gst_paise"],
                    _inr(item["gst_paise"]),
                    item["refund_amount_paise"],
                    _inr(item["refund_amount_paise"]),
                    item["net_contribution_paise"],
                    _inr(item["net_contribution_paise"]),
                    item["allocated_amount_paise"],
                    "|".join(item["settlement_statuses"]),
                    "|".join(item["settlement_references"]),
                    item["invoice_reference"],
                    item["failure_reason"],
                    item["failure_category"],
                    item["discrepancy_associated"],
                    item["captured_at"],
                    item["created_at"],
                    item["updated_at"],
                    _status_value(item["data_source"]),
                ]
            )
        return self._csv_response(rows, "transactions_export")
