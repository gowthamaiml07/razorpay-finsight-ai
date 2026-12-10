from __future__ import annotations

import csv
import io
from pathlib import Path
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import Response
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import DataSource, InvoiceStatus, PaymentStatus, RefundStatus, TaxReferenceType
from app.core.errors import APIError
from app.models import (
    Invoice,
    InvoiceCreditAdjustment,
    InvoiceItem,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxAdjustment,
    TaxRecord,
    TaxReviewNote,
    TaxReviewReminder,
    Transaction,
)
from app.models.common import new_id
from app.schemas.tax_compliance import (
    TaxComplianceCohortOut,
    TaxComplianceEnvelopeOut,
    TaxComplianceQuery,
    TaxReviewNoteOut,
    TaxReviewNoteUpsertIn,
    TaxReviewReminderCreateIn,
    TaxReviewReminderOut,
    TaxReviewReminderPatchIn,
)
from app.services.dashboard import safe_bps
from app.services.financial import not_found, utcnow
from app.services.tax_intelligence import (
    IST,
    MAX_RANGE_SPAN,
    _csv_cell,
    _date_end,
    _date_start,
    _ist_midnight,
    _like,
    _period_label,
    _safe_filename,
)

CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
ELIGIBLE_INVOICE_STATUSES = {InvoiceStatus.SENT, InvoiceStatus.PAID, InvoiceStatus.OVERDUE}
MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50
PDF_DISCLAIMER = "Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice."
FY_PATTERN = re.compile(r"^(\d{4})(?:-(\d{2}))?$")


@dataclass(frozen=True)
class ComplianceWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: str
    granularity: str
    financial_year: str | None
    quarter: str | None
    period: str | None
    description: str
    window_source: str


def _status_value(value: Any) -> str:
    return getattr(value, "value", str(value))


def _amount(value: Any) -> int:
    return int(value or 0)


def _normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _fy_start(year: int) -> datetime:
    return datetime(year, 4, 1, tzinfo=IST).astimezone(timezone.utc)


def _fy_end(year: int) -> datetime:
    return datetime(year + 1, 4, 1, tzinfo=IST).astimezone(timezone.utc)


def _normalize_fy(value: str) -> str:
    match = FY_PATTERN.match(value.strip())
    if not match:
        raise APIError(400, "invalid_financial_year", "Financial year must be YYYY or YYYY-YY.", {"financial_year": value})
    year = int(match.group(1))
    short = match.group(2)
    expected = (year + 1) % 100
    if short is not None and int(short) != expected:
        raise APIError(400, "invalid_financial_year", "Financial year short year must match start year + 1.", {"financial_year": value})
    return f"{year:04d}-{expected:02d}"


def _fy_label(year: int) -> str:
    return f"{year:04d}-{((year + 1) % 100):02d}"


def _fy_from_period(period: str) -> str:
    year, month = (int(part) for part in period.split("-"))
    start_year = year if month >= 4 else year - 1
    return _fy_label(start_year)


def _quarter_bounds(financial_year: str, quarter: str) -> tuple[datetime, datetime]:
    start_year = int(financial_year[:4])
    mapping = {
        "Q1": (datetime(start_year, 4, 1, tzinfo=IST), datetime(start_year, 7, 1, tzinfo=IST)),
        "Q2": (datetime(start_year, 7, 1, tzinfo=IST), datetime(start_year, 10, 1, tzinfo=IST)),
        "Q3": (datetime(start_year, 10, 1, tzinfo=IST), datetime(start_year + 1, 1, 1, tzinfo=IST)),
        "Q4": (datetime(start_year + 1, 1, 1, tzinfo=IST), datetime(start_year + 1, 4, 1, tzinfo=IST)),
    }
    start, end = mapping[quarter]
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _period_bounds(period: str) -> tuple[datetime, datetime]:
    year, month = (int(part) for part in period.split("-"))
    start = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)
    next_year = year + (1 if month == 12 else 0)
    next_month = 1 if month == 12 else month + 1
    end = datetime(next_year, next_month, 1, tzinfo=IST).astimezone(timezone.utc)
    return start, end


def _month_shift(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _default_granularity(start: datetime, end: datetime, requested: str) -> str:
    if requested:
        return requested
    days = max(1, (end - start).days)
    if days > 200:
        return "month"
    if days > 45:
        return "week"
    return "day"


class TaxComplianceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()

    def _clamp_page(self, query: TaxComplianceQuery) -> tuple[int, int]:
        page_size = min(max(1, query.page_size or DEFAULT_PAGE_SIZE), MAX_PAGE_SIZE)
        page = max(1, query.page or 1)
        return page, page_size

    def _envelope(self, cohort: TaxComplianceCohortOut, note: str, metrics: dict[str, Any], items: list[dict[str, Any]], previous_metrics: dict[str, Any] | None = None) -> TaxComplianceEnvelopeOut:
        return TaxComplianceEnvelopeOut(
            cohort=cohort,
            generated_at=utcnow(),
            note=note,
            metrics=metrics,
            items=items,
            previous_metrics=previous_metrics,
        )

    def _cohort_out(self, window: ComplianceWindow) -> TaxComplianceCohortOut:
        return TaxComplianceCohortOut(
            key=window.key,
            label=window.label,
            start=window.start,
            end=window.end,
            financial_year=window.financial_year,
            quarter=window.quarter,
            period=window.period,
            date_basis=window.date_basis,
            window_source=window.window_source,
            start_inclusive=window.start,
            end_exclusive=window.end,
            description=window.description,
        )

    def _resolve_window(self, query: TaxComplianceQuery, *, default_date_basis: str, source_label: str, natural_basis: str) -> ComplianceWindow:
        fy = _normalize_fy(query.financial_year) if query.financial_year else None
        quarter = query.quarter
        period = query.period
        range_key = query.range_key
        has_custom = query.start_date is not None or query.end_date is not None

        if quarter and not fy:
            raise APIError(400, "invalid_query", "quarter requires financial_year.", {"quarter": quarter})
        if (fy or quarter or period) and (range_key or has_custom):
            raise APIError(400, "invalid_query", "financial_year/quarter/period cannot be combined with range or custom dates.", {})
        if period and fy and _fy_from_period(period) != fy:
            raise APIError(400, "invalid_query", "period is outside the requested financial_year.", {"period": period, "financial_year": fy})
        if period and quarter:
            period_start, _ = _period_bounds(period)
            q_start, q_end = _quarter_bounds(fy or _fy_from_period(period), quarter)
            if not (q_start <= period_start < q_end):
                raise APIError(400, "invalid_query", "period is outside the requested quarter.", {"period": period, "quarter": quarter})

        date_basis = query.date_basis or default_date_basis
        if fy or quarter or period:
            if query.date_basis in {None, "", "created_at"}:
                date_basis = "tax_period" if default_date_basis == "tax_period" else natural_basis
            if period:
                start, end = _period_bounds(period)
                fy = fy or _fy_from_period(period)
                label = f"Tax period {period}"
                key = period
                source = "period"
            elif quarter:
                start, end = _quarter_bounds(fy, quarter)
                label = f"{fy} {quarter}"
                key = f"{fy}-{quarter}"
                source = "quarter"
            else:
                start_year = int(fy[:4])
                start, end = _fy_start(start_year), _fy_end(start_year)
                label = f"Financial year {fy}"
                key = fy
                source = "financial_year"
        elif range_key == "custom" or has_custom:
            if query.start_date is None or query.end_date is None:
                raise APIError(400, "invalid_range", "Custom ranges require both start_date and end_date.", {"range": "custom"})
            start = _date_start(query.start_date)
            end = _date_end(query.end_date)
            if start >= end:
                raise APIError(400, "invalid_range", "start_date must be before end_date.", {})
            if end - start > MAX_RANGE_SPAN:
                raise APIError(400, "invalid_range", "Date range cannot exceed 366 days.", {"span_days": (end - start).days})
            label = "Custom range"
            key = "custom"
            source = "custom_range"
        else:
            now = utcnow()
            local_today = _ist_midnight(now)
            key = range_key or "30d"
            local = now.astimezone(IST)
            if key == "today":
                start, end, label = local_today, now, "Today"
            elif key == "yesterday":
                start, end, label = local_today - timedelta(days=1), local_today, "Yesterday"
            elif key == "this_month":
                start, end, label = datetime(local.year, local.month, 1, tzinfo=IST).astimezone(timezone.utc), now, "This month"
            elif key == "last_month":
                y, m = _month_shift(local.year, local.month, -1)
                start, end, label = datetime(y, m, 1, tzinfo=IST).astimezone(timezone.utc), datetime(local.year, local.month, 1, tzinfo=IST).astimezone(timezone.utc), "Last month"
            elif key in {"7d", "30d", "90d", "365d"}:
                days = int(key[:-1])
                start, end, label = local_today - timedelta(days=days - 1), now, f"Last {days} days"
            elif key == "12m":
                start, end, label = now - timedelta(days=365), now, "Last 12 months"
            else:
                raise APIError(400, "invalid_range", "Invalid range.", {"range": key})
            source = "range"

        granularity = query.granularity or _default_granularity(start, end, "day")
        if granularity not in {"day", "week", "month", "quarter", "year"}:
            granularity = "day"
        desc = f"{source_label} filtered by {date_basis} [{start.isoformat()} to {end.isoformat()}) in Asia/Kolkata."
        return ComplianceWindow(
            key=key,
            label=label,
            start=start,
            end=end,
            date_basis=date_basis,
            granularity=granularity,
            financial_year=fy,
            quarter=quarter,
            period=period,
            description=desc,
            window_source=source,
        )

    def _previous_window(self, window: ComplianceWindow) -> ComplianceWindow:
        delta = window.end - window.start
        return ComplianceWindow(
            key=f"{window.key}:previous",
            label=f"Previous {window.label}",
            start=window.start - delta,
            end=window.start,
            date_basis=window.date_basis,
            granularity=window.granularity,
            financial_year=window.financial_year,
            quarter=window.quarter,
            period=window.period,
            description=window.description,
            window_source=window.window_source,
        )

    def _date_filter(self, column: Any, window: ComplianceWindow):
        if window.date_basis == "tax_period":
            return sa.and_(TaxRecord.tax_period >= _period_label(window.start), TaxRecord.tax_period < _period_label(window.end))
        return sa.and_(column >= window.start, column < window.end)

    def _period_filter_for_column(self, column: Any, window: ComplianceWindow):
        return sa.and_(column >= window.start, column < window.end)

    def _paginate(self, stmt: Any, query: TaxComplianceQuery):
        page, page_size = self._clamp_page(query)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.execute(stmt.limit(page_size).offset((page - 1) * page_size)).mappings().all()
        return rows, {"page": page, "page_size": page_size, "total": total}

    def financial_years(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        now = utcnow()
        current_fy = _fy_from_period(_period_label(now))
        window = self._resolve_window(query, default_date_basis="tax_period", source_label="Financial years", natural_basis="tax_period")
        period_bounds = self.db.execute(
            select(func.min(TaxRecord.tax_period), func.max(TaxRecord.tax_period)).where(TaxRecord.merchant_id == self.merchant_id)
        ).one()
        min_period, max_period = period_bounds[0], period_bounds[1]
        years: set[int] = set()
        if min_period and max_period:
            start_year = int(_fy_from_period(min_period)[:4])
            end_year = int(_fy_from_period(max_period)[:4])
            for y in range(start_year, end_year + 1):
                years.add(y)
        years.add(int(current_fy[:4]))
        items = []
        for y in sorted(years):
            start, end = _fy_start(y), _fy_end(y)
            items.append({"key": _fy_label(y), "label": f"FY {_fy_label(y)}", "start": start.isoformat(), "end": end.isoformat()})
        metrics = {"financial_year_count": len(items), "current_financial_year": current_fy}
        return self._envelope(self._cohort_out(window), "Financial years derived from persisted tax records and source dates.", metrics, items, metrics)

    def _processing_fees_stmt(self, window: ComplianceWindow, query: TaxComplianceQuery, dimension: str):
        period_expr = func.to_char(func.timezone("Asia/Kolkata", func.coalesce(Transaction.captured_at, Transaction.created_at)), "YYYY-MM")
        dim_map = {
            "payment_method": (func.coalesce(Transaction.payment_method.cast(sa.String), "unknown"), func.coalesce(Transaction.payment_method.cast(sa.String), "unknown")),
            "settlement": (func.coalesce(SettlementItem.settlement_id, "unsettled"), func.coalesce(Settlement.settlement_reference, SettlementItem.settlement_id, "Unsettled")),
            "tax_period": (period_expr, period_expr),
        }
        key_expr, label_expr = dim_map.get(dimension, dim_map["payment_method"])
        stmt = (
            select(
                sa.literal(dimension).label("dimension"),
                key_expr.label("key"),
                label_expr.label("label"),
                func.coalesce(func.sum(TaxRecord.taxable_amount_paise), 0).label("fee_paise"),
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0).label("gst_paise"),
                (func.coalesce(func.sum(TaxRecord.taxable_amount_paise), 0) + func.coalesce(func.sum(TaxRecord.total_tax_paise), 0)).label("combined_paise"),
                func.count(TaxRecord.id).label("record_count"),
                func.count(sa.distinct(case((TaxRecord.taxable_amount_paise > 0, TaxRecord.id)))).label("records_with_fee"),
                func.count(sa.distinct(case((TaxRecord.total_tax_paise > 0, TaxRecord.id)))).label("records_with_gst"),
            )
            .select_from(TaxRecord.__table__.join(Transaction.__table__, sa.and_(Transaction.id == TaxRecord.reference_id, Transaction.merchant_id == TaxRecord.merchant_id)))
            .outerjoin(SettlementItem.__table__, sa.and_(SettlementItem.transaction_id == Transaction.id, SettlementItem.merchant_id == Transaction.merchant_id))
            .outerjoin(Settlement.__table__, sa.and_(Settlement.id == SettlementItem.settlement_id, Settlement.merchant_id == SettlementItem.merchant_id))
            .where(
                TaxRecord.merchant_id == self.merchant_id,
                TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
                Transaction.payment_status.in_(CAPTURED_STATUSES),
                self._period_filter_for_column(func.coalesce(Transaction.captured_at, Transaction.created_at), window),
            )
            .group_by("dimension", "key", "label")
        )
        if query.payment_method:
            stmt = stmt.where(Transaction.payment_method.cast(sa.String) == query.payment_method)
        if query.settlement_id:
            stmt = stmt.where(SettlementItem.settlement_id == query.settlement_id)
        if query.reference_id:
            stmt = stmt.where(TaxRecord.reference_id == query.reference_id)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Transaction.id.ilike(pattern, escape="\\"), Transaction.payment_id.ilike(pattern, escape="\\"), Settlement.settlement_reference.ilike(pattern, escape="\\")))
        return stmt

    def processing_fees(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Processing fees", natural_basis="captured_at")
        prev = self._previous_window(window)
        dimension = "settlement" if query.settlement_id else ("tax_period" if query.granularity in {"month", "quarter", "year"} else "payment_method")
        stmt = self._processing_fees_stmt(window, query, dimension)
        rows, page_meta = self._paginate(stmt.order_by(sa.desc("gst_paise"), sa.desc("fee_paise"), sa.asc("key")), query)
        metrics_stmt = (
            select(
                func.count(TaxRecord.id).label("record_count"),
                func.coalesce(func.sum(TaxRecord.taxable_amount_paise), 0).label("fee_paise"),
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0).label("gst_paise"),
                func.count(sa.distinct(case((TaxRecord.taxable_amount_paise > 0, TaxRecord.id)))).label("records_with_fee"),
                func.count(sa.distinct(case((TaxRecord.total_tax_paise > 0, TaxRecord.id)))).label("records_with_gst"),
                func.count(sa.distinct(SettlementItem.settlement_id)).label("settlement_count"),
            )
            .select_from(TaxRecord.__table__.join(Transaction.__table__, sa.and_(Transaction.id == TaxRecord.reference_id, Transaction.merchant_id == TaxRecord.merchant_id)))
            .outerjoin(SettlementItem.__table__, sa.and_(SettlementItem.transaction_id == Transaction.id, SettlementItem.merchant_id == Transaction.merchant_id))
            .where(
                TaxRecord.merchant_id == self.merchant_id,
                TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
                Transaction.payment_status.in_(CAPTURED_STATUSES),
                self._period_filter_for_column(func.coalesce(Transaction.captured_at, Transaction.created_at), window),
            )
        )
        if query.payment_method:
            metrics_stmt = metrics_stmt.where(Transaction.payment_method.cast(sa.String) == query.payment_method)
        if query.settlement_id:
            metrics_stmt = metrics_stmt.where(SettlementItem.settlement_id == query.settlement_id)
        if query.reference_id:
            metrics_stmt = metrics_stmt.where(TaxRecord.reference_id == query.reference_id)
        if query.search:
            pattern = _like(query.search)
            metrics_stmt = metrics_stmt.where(sa.or_(Transaction.id.ilike(pattern, escape="\\"), Transaction.payment_id.ilike(pattern, escape="\\")))
        m = self.db.execute(metrics_stmt).mappings().one()
        prev_m = self.db.execute(metrics_stmt.where(self._period_filter_for_column(func.coalesce(Transaction.captured_at, Transaction.created_at), prev))).mappings().one()

        def to_metrics(row):
            fee = _amount(row["fee_paise"])
            gst = _amount(row["gst_paise"])
            count = _amount(row["record_count"])
            return {
                "record_count": count,
                "fee_paise": fee,
                "gst_paise": gst,
                "combined_paise": fee + gst,
                "records_with_fee": _amount(row["records_with_fee"]),
                "records_with_gst": _amount(row["records_with_gst"]),
                "average_fee_paise": (fee // count) if count else 0,
                "average_gst_paise": (gst // count) if count else 0,
                "effective_fee_rate_bps": safe_bps(fee, fee + gst) if (fee + gst) else 0,
                "effective_tax_rate_bps": safe_bps(gst, fee),
                "settlement_count": _amount(row.get("settlement_count", 0)),
            }

        items = []
        for row in rows:
            fee = _amount(row["fee_paise"])
            gst = _amount(row["gst_paise"])
            count = _amount(row["record_count"])
            key = str(row["key"])
            source_path = "/transactions"
            if row["dimension"] == "settlement":
                source_path = f"/settlements/{key}" if key != "unsettled" else "/settlements"
            items.append({
                "dimension": row["dimension"],
                "key": key,
                "label": str(row["label"]),
                "fee_paise": fee,
                "gst_paise": gst,
                "combined_paise": fee + gst,
                "record_count": count,
                "records_with_fee": _amount(row["records_with_fee"]),
                "records_with_gst": _amount(row["records_with_gst"]),
                "average_fee_paise": (fee // count) if count else 0,
                "effective_fee_rate_bps": safe_bps(fee, fee + gst) if (fee + gst) else 0,
                "effective_tax_rate_bps": safe_bps(gst, fee),
                "source_path": source_path,
            })
        metrics = to_metrics(m)
        metrics.update(page_meta)
        return self._envelope(self._cohort_out(window), "Processing fee and GST derived from persisted tax records joined to captured transactions.", metrics, items, to_metrics(prev_m))

    def invoice_gst(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Invoice GST", natural_basis="issued_at")
        prev = self._previous_window(window)
        eligible = sa.and_(Invoice.merchant_id == self.merchant_id, Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES), self._period_filter_for_column(Invoice.issued_at, window))
        excluded = sa.and_(Invoice.merchant_id == self.merchant_id, ~Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES), self._period_filter_for_column(Invoice.issued_at, window))
        rate_stats = (
            select(
                InvoiceItem.invoice_id.label("invoice_id"),
                func.count(InvoiceItem.id).label("item_count"),
                func.count(sa.distinct(InvoiceItem.tax_rate_bps)).label("distinct_rate_count"),
                func.max(InvoiceItem.tax_rate_bps).label("recorded_rate_bps"),
            )
            .where(InvoiceItem.merchant_id == self.merchant_id)
            .group_by(InvoiceItem.invoice_id)
            .subquery()
        )
        taxable_expr = (func.coalesce(Invoice.subtotal_paise, 0) - func.coalesce(Invoice.discount_paise, 0))
        stmt = (
            select(
                Invoice.id.label("invoice_id"),
                Invoice.invoice_number,
                Invoice.customer_reference,
                Invoice.invoice_status.cast(sa.String).label("invoice_status"),
                Invoice.issued_at,
                taxable_expr.label("taxable_value_paise"),
                Invoice.tax_amount_paise.label("tax_amount_paise"),
                case((rate_stats.c.distinct_rate_count == 1, rate_stats.c.recorded_rate_bps), else_=sa.null()).label("recorded_rate_bps"),
                case((func.coalesce(rate_stats.c.item_count, 0) > 0, True), else_=False).label("component_breakdown_available"),
                sa.literal("/invoices/").op("||")(Invoice.id).label("source_path"),
            )
            .select_from(Invoice.__table__.outerjoin(rate_stats, rate_stats.c.invoice_id == Invoice.id))
            .where(eligible)
        )
        if query.invoice_status:
            stmt = stmt.where(Invoice.invoice_status.cast(sa.String) == query.invoice_status)
        if query.reference_id:
            stmt = stmt.where(Invoice.id == query.reference_id)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Invoice.id.ilike(pattern, escape="\\"), Invoice.invoice_number.ilike(pattern, escape="\\"), Invoice.customer_reference.ilike(pattern, escape="\\")))
        rows, page_meta = self._paginate(stmt.order_by(sa.desc(Invoice.issued_at), sa.desc(Invoice.id)), query)
        metrics = self.db.execute(
            select(
                func.count(Invoice.id).label("eligible_invoice_count"),
                func.coalesce(func.sum(taxable_expr), 0).label("taxable_value_paise"),
                func.coalesce(func.sum(Invoice.tax_amount_paise), 0).label("recorded_gst_paise"),
                func.coalesce(func.sum(Invoice.total_amount_paise), 0).label("gross_invoice_value_paise"),
                func.coalesce(func.sum(Invoice.discount_paise), 0).label("discount_paise"),
                func.count(case((Invoice.tax_amount_paise > 0, Invoice.id))).label("records_with_tax"),
            ).where(eligible)
        ).mappings().one()
        excluded_count = int(self.db.scalar(select(func.count(Invoice.id)).where(excluded)) or 0)
        rate_count = int(self.db.scalar(select(func.count(sa.distinct(Invoice.id))).select_from(Invoice.__table__.join(InvoiceItem.__table__, sa.and_(InvoiceItem.invoice_id == Invoice.id, InvoiceItem.merchant_id == Invoice.merchant_id))).where(eligible, InvoiceItem.tax_rate_bps >= 0)) or 0)
        component_count = int(self.db.scalar(select(func.count(sa.distinct(InvoiceItem.invoice_id))).where(InvoiceItem.merchant_id == self.merchant_id, InvoiceItem.invoice_id.in_(select(Invoice.id).where(eligible)))) or 0)
        prev_metrics_row = self.db.execute(
            select(func.count(Invoice.id).label("eligible_invoice_count"), func.coalesce(func.sum(taxable_expr), 0).label("taxable_value_paise"), func.coalesce(func.sum(Invoice.tax_amount_paise), 0).label("recorded_gst_paise"))
            .where(Invoice.merchant_id == self.merchant_id, Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES), self._period_filter_for_column(Invoice.issued_at, prev))
        ).mappings().one()
        items = []
        for row in rows:
            items.append({
                "invoice_id": row["invoice_id"],
                "invoice_number": row["invoice_number"],
                "customer_reference": row["customer_reference"],
                "invoice_status": str(row["invoice_status"]),
                "issued_at": row["issued_at"].isoformat() if row["issued_at"] else None,
                "taxable_value_paise": _amount(row["taxable_value_paise"]),
                "tax_amount_paise": _amount(row["tax_amount_paise"]),
                "recorded_rate_bps": int(row["recorded_rate_bps"]) if row["recorded_rate_bps"] is not None else None,
                "component_breakdown_available": bool(row["component_breakdown_available"]),
                "source_path": row["source_path"],
            })
        eligible_count = _amount(metrics["eligible_invoice_count"])
        m = {
            "eligible_invoice_count": eligible_count,
            "excluded_invoice_count": excluded_count,
            "taxable_value_paise": _amount(metrics["taxable_value_paise"]),
            "recorded_gst_paise": _amount(metrics["recorded_gst_paise"]),
            "gross_invoice_value_paise": _amount(metrics["gross_invoice_value_paise"]),
            "discount_paise": _amount(metrics["discount_paise"]),
            "average_gst_paise": (_amount(metrics["recorded_gst_paise"]) // eligible_count) if eligible_count else 0,
            "records_with_tax": _amount(metrics["records_with_tax"]),
            "records_with_rate": rate_count,
            "records_with_component_breakdown": component_count,
        }
        m.update(page_meta)
        pm = {
            "eligible_invoice_count": _amount(prev_metrics_row["eligible_invoice_count"]),
            "taxable_value_paise": _amount(prev_metrics_row["taxable_value_paise"]),
            "recorded_gst_paise": _amount(prev_metrics_row["recorded_gst_paise"]),
        }
        return self._envelope(self._cohort_out(window), "Invoice GST uses issued sent/paid/overdue invoices only; draft and cancelled invoices are excluded.", m, items, pm)

    def gst_components(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="tax_period", source_label="GST components", natural_basis="tax_period")
        prev = self._previous_window(window)
        base = (
            select(
                TaxRecord.reference_type.cast(sa.String).label("reference_type"),
                TaxRecord.tax_period.label("tax_period"),
                func.coalesce(func.sum(TaxRecord.taxable_amount_paise), 0).label("taxable_amount_paise"),
                func.coalesce(func.sum(TaxRecord.cgst_paise), 0).label("cgst_paise"),
                func.coalesce(func.sum(TaxRecord.sgst_paise), 0).label("sgst_paise"),
                func.coalesce(func.sum(TaxRecord.igst_paise), 0).label("igst_paise"),
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0).label("total_tax_paise"),
                func.count(TaxRecord.id).label("record_count"),
            )
            .where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window))
            .group_by(TaxRecord.reference_type, TaxRecord.tax_period)
        )
        if query.reference_type:
            base = base.where(TaxRecord.reference_type == query.reference_type)
        if query.period:
            base = base.where(TaxRecord.tax_period == query.period)
        rows, page_meta = self._paginate(base.order_by(TaxRecord.tax_period.desc(), TaxRecord.reference_type.asc()), query)
        metric_row = self.db.execute(
            select(
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0).label("total_tax_paise"),
                func.coalesce(func.sum(TaxRecord.cgst_paise), 0).label("cgst_paise"),
                func.coalesce(func.sum(TaxRecord.sgst_paise), 0).label("sgst_paise"),
                func.coalesce(func.sum(TaxRecord.igst_paise), 0).label("igst_paise"),
                func.count(case((sa.or_(TaxRecord.cgst_paise > 0, TaxRecord.sgst_paise > 0, TaxRecord.igst_paise > 0), TaxRecord.id))).label("records_with_components"),
                func.count(case((sa.and_(TaxRecord.cgst_paise == 0, TaxRecord.sgst_paise == 0, TaxRecord.igst_paise == 0, TaxRecord.total_tax_paise > 0), TaxRecord.id))).label("records_without_components"),
            ).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window))
        ).mappings().one()
        prev_row = self.db.execute(
            select(func.coalesce(func.sum(TaxRecord.total_tax_paise), 0).label("total_tax_paise")).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, prev))
        ).mappings().one()
        total = _amount(metric_row["total_tax_paise"])
        generic = max(0, total - _amount(metric_row["cgst_paise"]) - _amount(metric_row["sgst_paise"]) - _amount(metric_row["igst_paise"]))
        items = []
        for row in rows:
            ref_type = str(row["reference_type"])
            source_type = "invoice" if ref_type == TaxReferenceType.INVOICE.value else "transaction"
            items.append({
                "reference_type": ref_type,
                "taxable_amount_paise": _amount(row["taxable_amount_paise"]),
                "cgst_paise": _amount(row["cgst_paise"]),
                "sgst_paise": _amount(row["sgst_paise"]),
                "igst_paise": _amount(row["igst_paise"]),
                "total_tax_paise": _amount(row["total_tax_paise"]),
                "record_count": _amount(row["record_count"]),
                "source_type": source_type,
                "tax_period": row["tax_period"],
            })
        metrics = {
            "total_tax_paise": total,
            "cgst_paise": _amount(metric_row["cgst_paise"]),
            "sgst_paise": _amount(metric_row["sgst_paise"]),
            "igst_paise": _amount(metric_row["igst_paise"]),
            "generic_gst_paise": generic,
            "records_with_components": _amount(metric_row["records_with_components"]),
            "records_without_components": _amount(metric_row["records_without_components"]),
        }
        metrics.update(page_meta)
        return self._envelope(self._cohort_out(window), "Component breakdown uses persisted tax records only; generic GST is not split into CGST/SGST.", metrics, items, {"total_tax_paise": _amount(prev_row["total_tax_paise"])})

    def gst_rates(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="GST rates", natural_basis="issued_at")
        prev = self._previous_window(window)
        taxable_expr = case((InvoiceItem.total_amount_paise > InvoiceItem.tax_amount_paise, InvoiceItem.total_amount_paise - InvoiceItem.tax_amount_paise), else_=0)
        bucket_expr = case((InvoiceItem.tax_rate_bps == 0, "zero"), (InvoiceItem.tax_rate_bps > 0, InvoiceItem.tax_rate_bps.cast(sa.String)), else_="missing")
        stmt = (
            select(
                bucket_expr.label("bucket"),
                func.coalesce(func.sum(taxable_expr), 0).label("taxable_amount_paise"),
                func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0).label("tax_amount_paise"),
                func.count(InvoiceItem.id).label("record_count"),
            )
            .select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id)))
            .where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))
            .group_by("bucket")
        )
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Invoice.invoice_number.ilike(pattern, escape="\\"), Invoice.customer_reference.ilike(pattern, escape="\\")))
        rows, page_meta = self._paginate(stmt.order_by(sa.desc("tax_amount_paise")), query)
        totals = self.db.execute(select(func.coalesce(func.sum(taxable_expr), 0), func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0), func.count(InvoiceItem.id)).select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id))).where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))).one()
        prev_totals = self.db.execute(select(func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0)).select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id))).where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, prev), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))).scalar()
        total_tax = _amount(totals[1])
        items = []
        missing_count = 0
        recorded_count = 0
        for row in rows:
            bucket = str(row["bucket"])
            if bucket == "missing":
                rate_bps = None
                label = "Missing rate"
                missing_count += _amount(row["record_count"])
            elif bucket == "zero":
                rate_bps = 0
                label = "0%"
                recorded_count += _amount(row["record_count"])
            else:
                rate_bps = int(bucket)
                label = f"{rate_bps / 100:.2f}%".rstrip("0").rstrip(".") + "%"
                recorded_count += _amount(row["record_count"])
            tax_paise = _amount(row["tax_amount_paise"])
            items.append({
                "rate_bps": rate_bps,
                "label": label,
                "taxable_amount_paise": _amount(row["taxable_amount_paise"]),
                "tax_amount_paise": tax_paise,
                "record_count": _amount(row["record_count"]),
                "share_bps": safe_bps(tax_paise, total_tax),
                "source_path": "/invoices",
            })
        metrics = {
            "rate_bucket_count": len(items),
            "recorded_rate_count": recorded_count,
            "missing_rate_count": missing_count,
            "taxable_value_paise": _amount(totals[0]),
            "tax_paise": total_tax,
        }
        metrics.update(page_meta)
        return self._envelope(self._cohort_out(window), "GST rates are derived from invoice line items; missing rates are reported explicitly and not inferred.", metrics, items, {"tax_paise": _amount(prev_totals)})

    def settlement_deductions(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Settlement deductions", natural_basis="settlement_date")
        prev = self._previous_window(window)
        item_agg = (
            select(
                SettlementItem.settlement_id.label("settlement_id"),
                func.coalesce(func.sum(SettlementItem.gst_paise), 0).label("declared_item_gst_paise"),
            )
            .where(SettlementItem.merchant_id == self.merchant_id)
            .group_by(SettlementItem.settlement_id)
            .subquery()
        )
        adj_agg = (
            select(
                SettlementAdjustment.settlement_id.label("settlement_id"),
                func.coalesce(func.sum(SettlementAdjustment.signed_amount_paise), 0).label("signed_adjustment_paise"),
            )
            .where(SettlementAdjustment.merchant_id == self.merchant_id)
            .group_by(SettlementAdjustment.settlement_id)
            .subquery()
        )
        stmt = (
            select(
                Settlement.id.label("settlement_id"),
                Settlement.settlement_reference,
                Settlement.settlement_date,
                Settlement.settlement_status.cast(sa.String).label("status"),
                Settlement.gross_amount_paise,
                Settlement.fee_amount_paise,
                Settlement.gst_amount_paise,
                func.coalesce(item_agg.c.declared_item_gst_paise, 0).label("declared_item_gst_paise"),
                Settlement.refund_amount_paise,
                func.coalesce(adj_agg.c.signed_adjustment_paise, 0).label("signed_adjustment_paise"),
                Settlement.expected_payout_paise,
                Settlement.actual_payout_paise,
            )
            .select_from(Settlement.__table__.outerjoin(item_agg, item_agg.c.settlement_id == Settlement.id).outerjoin(adj_agg, adj_agg.c.settlement_id == Settlement.id))
            .where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, window))
        )
        if query.settlement_id:
            stmt = stmt.where(Settlement.id == query.settlement_id)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Settlement.id.ilike(pattern, escape="\\"), Settlement.settlement_reference.ilike(pattern, escape="\\")))
        rows, page_meta = self._paginate(stmt.order_by(sa.desc(Settlement.settlement_date), sa.desc(Settlement.id)), query)
        metrics = self.db.execute(
            select(
                func.count(Settlement.id),
                func.coalesce(func.sum(Settlement.gross_amount_paise), 0),
                func.coalesce(func.sum(Settlement.fee_amount_paise), 0),
                func.coalesce(func.sum(Settlement.gst_amount_paise), 0),
                func.coalesce(func.sum(Settlement.refund_amount_paise), 0),
                func.coalesce(func.sum(Settlement.expected_payout_paise), 0),
                func.coalesce(func.sum(Settlement.actual_payout_paise), 0),
                func.coalesce(func.sum(func.coalesce(item_agg.c.declared_item_gst_paise, 0)), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.signed_adjustment_paise, 0)), 0),
            ).select_from(Settlement.__table__.outerjoin(item_agg, item_agg.c.settlement_id == Settlement.id).outerjoin(adj_agg, adj_agg.c.settlement_id == Settlement.id)).where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, window))
        ).one()
        prev_metrics = self.db.execute(
            select(func.coalesce(func.sum(Settlement.gst_amount_paise), 0), func.coalesce(func.sum(Settlement.expected_payout_paise), 0), func.coalesce(func.sum(Settlement.actual_payout_paise), 0)).where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, prev))
        ).one()
        items = []
        for row in rows:
            header_gst = _amount(row["gst_amount_paise"])
            item_gst = _amount(row["declared_item_gst_paise"])
            items.append({
                "settlement_id": row["settlement_id"],
                "settlement_reference": row["settlement_reference"],
                "settlement_date": row["settlement_date"].isoformat() if row["settlement_date"] else None,
                "status": str(row["status"]),
                "gross_amount_paise": _amount(row["gross_amount_paise"]),
                "fee_paise": _amount(row["fee_amount_paise"]),
                "gst_paise": header_gst,
                "declared_item_gst_paise": item_gst,
                "unallocated_gst_paise": header_gst - item_gst,
                "refund_paise": _amount(row["refund_amount_paise"]),
                "expected_payout_paise": _amount(row["expected_payout_paise"]),
                "actual_payout_paise": _amount(row["actual_payout_paise"]),
                "source_path": f"/settlements/{row['settlement_id']}",
            })
        header_gst = _amount(metrics[3])
        item_gst = _amount(metrics[7])
        m = {
            "settlement_count": _amount(metrics[0]),
            "gross_amount_paise": _amount(metrics[1]),
            "fee_paise": _amount(metrics[2]),
            "gst_paise": header_gst,
            "refund_paise": _amount(metrics[4]),
            "signed_adjustment_paise": _amount(metrics[8]),
            "expected_payout_paise": _amount(metrics[5]),
            "actual_payout_paise": _amount(metrics[6]),
            "declared_item_gst_paise": item_gst,
            "unallocated_gst_paise": header_gst - item_gst,
        }
        m.update(page_meta)
        return self._envelope(self._cohort_out(window), "Settlement.gst_amount_paise is authoritative; settlement item GST is evidence only and never added again.", m, items, {"gst_paise": _amount(prev_metrics[0]), "expected_payout_paise": _amount(prev_metrics[1]), "actual_payout_paise": _amount(prev_metrics[2])})

    def refund_adjustments(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Refund adjustments", natural_basis="processed_at")
        prev = self._previous_window(window)
        adj_agg = (
            select(
                TaxAdjustment.refund_id.label("refund_id"),
                func.count(TaxAdjustment.id).label("adjustment_count"),
                func.coalesce(func.sum(case((TaxAdjustment.adjustment_type == "refund_processing_fee", TaxAdjustment.total_tax_paise), else_=0)), 0).label("fee_reversal_paise"),
                func.coalesce(func.sum(case((TaxAdjustment.adjustment_type == "refund_merchant_sale", TaxAdjustment.total_tax_paise), else_=0)), 0).label("sale_reversal_paise"),
                func.coalesce(func.sum(case((TaxAdjustment.adjustment_type == "refund_invoice", TaxAdjustment.total_tax_paise), else_=0)), 0).label("invoice_reversal_paise"),
                func.coalesce(func.sum(TaxAdjustment.total_tax_paise), 0).label("signed_total_paise"),
            )
            .where(TaxAdjustment.merchant_id == self.merchant_id)
            .group_by(TaxAdjustment.refund_id)
            .subquery()
        )
        stmt = (
            select(
                Refund.id.label("refund_id"),
                Refund.refund_reference,
                Refund.amount_paise.label("refund_amount_paise"),
                Refund.processed_at,
                Refund.transaction_id,
                Transaction.payment_id,
                func.coalesce(adj_agg.c.adjustment_count, 0).label("adjustment_count"),
                func.coalesce(adj_agg.c.fee_reversal_paise, 0).label("fee_reversal_paise"),
                func.coalesce(adj_agg.c.sale_reversal_paise, 0).label("sale_reversal_paise"),
                func.coalesce(adj_agg.c.invoice_reversal_paise, 0).label("invoice_reversal_paise"),
                func.coalesce(adj_agg.c.signed_total_paise, 0).label("signed_total_paise"),
            )
            .select_from(Refund.__table__.join(Transaction.__table__, sa.and_(Transaction.id == Refund.transaction_id, Transaction.merchant_id == Refund.merchant_id)).outerjoin(adj_agg, adj_agg.c.refund_id == Refund.id))
            .where(Refund.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, window))
        )
        if query.refund_id:
            stmt = stmt.where(Refund.id == query.refund_id)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Refund.id.ilike(pattern, escape="\\"), Refund.refund_reference.ilike(pattern, escape="\\"), Transaction.payment_id.ilike(pattern, escape="\\")))
        rows, page_meta = self._paginate(stmt.order_by(sa.desc(Refund.processed_at), sa.desc(Refund.id)), query)
        metrics = self.db.execute(
            select(
                func.count(Refund.id),
                func.coalesce(func.sum(Refund.amount_paise), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.adjustment_count, 0)), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.fee_reversal_paise, 0)), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.sale_reversal_paise, 0)), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.invoice_reversal_paise, 0)), 0),
                func.coalesce(func.sum(func.coalesce(adj_agg.c.signed_total_paise, 0)), 0),
                func.count(case((func.coalesce(adj_agg.c.adjustment_count, 0) == 0, Refund.id))),
            ).select_from(Refund.__table__.outerjoin(adj_agg, adj_agg.c.refund_id == Refund.id)).where(Refund.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, window))
        ).one()
        prev_total = self.db.execute(select(func.coalesce(func.sum(TaxAdjustment.total_tax_paise), 0)).select_from(TaxAdjustment.__table__.join(Refund.__table__, sa.and_(Refund.id == TaxAdjustment.refund_id, Refund.merchant_id == TaxAdjustment.merchant_id))).where(TaxAdjustment.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, prev))).scalar()
        items = []
        for row in rows:
            fee_rev = _amount(row["fee_reversal_paise"])
            sale_rev = _amount(row["sale_reversal_paise"])
            invoice_rev = _amount(row["invoice_reversal_paise"])
            items.append({
                "refund_id": row["refund_id"],
                "refund_reference": row["refund_reference"],
                "refund_amount_paise": _amount(row["refund_amount_paise"]),
                "processed_at": row["processed_at"].isoformat() if row["processed_at"] else None,
                "transaction_id": row["transaction_id"],
                "payment_id": row["payment_id"],
                "adjustment_count": _amount(row["adjustment_count"]),
                "fee_reversal_paise": fee_rev,
                "gst_reversal_paise": fee_rev + sale_rev + invoice_rev,
                "sale_reversal_paise": sale_rev,
                "invoice_reversal_paise": invoice_rev,
                "signed_total_paise": _amount(row["signed_total_paise"]),
                "source_path": f"/refunds/{row['refund_id']}",
            })
        m = {
            "processed_refund_count": _amount(metrics[0]),
            "refund_amount_paise": _amount(metrics[1]),
            "adjustment_count": _amount(metrics[2]),
            "fee_reversal_paise": _amount(metrics[3]),
            "gst_reversal_paise": _amount(metrics[3]) + _amount(metrics[4]) + _amount(metrics[5]),
            "sale_reversal_paise": _amount(metrics[4]),
            "invoice_reversal_paise": _amount(metrics[5]),
            "refunds_without_adjustment": _amount(metrics[7]),
            "signed_total_paise": _amount(metrics[6]),
        }
        m.update(page_meta)
        return self._envelope(self._cohort_out(window), "Refund adjustments are signed and counted once per persisted tax adjustment allocation.", m, items, {"signed_total_paise": _amount(prev_total)})

    def credit_adjustments(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Credit adjustments", natural_basis="created_at")
        prev = self._previous_window(window)
        stmt = (
            select(
                InvoiceCreditAdjustment.id.label("adjustment_id"),
                InvoiceCreditAdjustment.invoice_id,
                Invoice.invoice_number,
                Invoice.customer_reference,
                InvoiceCreditAdjustment.amount_paise,
                InvoiceCreditAdjustment.reason,
                InvoiceCreditAdjustment.created_at,
            )
            .select_from(InvoiceCreditAdjustment.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceCreditAdjustment.invoice_id, Invoice.merchant_id == InvoiceCreditAdjustment.merchant_id)))
            .where(InvoiceCreditAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(InvoiceCreditAdjustment.created_at, window))
        )
        if query.reference_id:
            stmt = stmt.where(InvoiceCreditAdjustment.invoice_id == query.reference_id)
        if query.search:
            pattern = _like(query.search)
            stmt = stmt.where(sa.or_(Invoice.invoice_number.ilike(pattern, escape="\\"), Invoice.customer_reference.ilike(pattern, escape="\\"), InvoiceCreditAdjustment.reason.ilike(pattern, escape="\\")))
        rows, page_meta = self._paginate(stmt.order_by(sa.desc(InvoiceCreditAdjustment.created_at), sa.desc(InvoiceCreditAdjustment.id)), query)
        metrics = self.db.execute(select(func.count(InvoiceCreditAdjustment.id), func.coalesce(func.sum(InvoiceCreditAdjustment.amount_paise), 0), func.count(sa.distinct(InvoiceCreditAdjustment.invoice_id))).where(InvoiceCreditAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(InvoiceCreditAdjustment.created_at, window))).one()
        prev_metrics = self.db.execute(select(func.coalesce(func.sum(InvoiceCreditAdjustment.amount_paise), 0)).where(InvoiceCreditAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(InvoiceCreditAdjustment.created_at, prev))).scalar()
        items = [{
            "adjustment_id": row["adjustment_id"],
            "invoice_id": row["invoice_id"],
            "invoice_number": row["invoice_number"],
            "customer_reference": row["customer_reference"],
            "amount_paise": _amount(row["amount_paise"]),
            "reason": row["reason"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "source_path": f"/invoices/{row['invoice_id']}",
        } for row in rows]
        m = {"adjustment_count": _amount(metrics[0]), "credit_amount_paise": _amount(metrics[1]), "invoice_count": _amount(metrics[2]), "tax_effect_inferred": False}
        m.update(page_meta)
        return self._envelope(self._cohort_out(window), "Invoice credit adjustments are read-only; no tax effect is inferred or mutated.", m, items, {"credit_amount_paise": _amount(prev_metrics)})

    def reconciliation_v2(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="tax_period", source_label="Reconciliation v2", natural_basis="tax_period")
        prev = self._previous_window(window)
        checks = []
        def add_check(check, status, record_count, recorded_paise, expected_paise, evidence, record_ids, note, source_path):
            checks.append({
                "check": check,
                "status": status,
                "record_count": int(record_count or 0),
                "recorded_paise": int(recorded_paise or 0),
                "expected_paise": int(expected_paise or 0),
                "difference_paise": int(recorded_paise or 0) - int(expected_paise or 0),
                "evidence": evidence,
                "record_ids": list(record_ids)[:20],
                "note": note,
                "source_path": source_path,
            })

        inv_sum = self.db.execute(
            select(Invoice.id, Invoice.tax_amount_paise, func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0).label("item_tax"))
            .select_from(Invoice.__table__.outerjoin(InvoiceItem.__table__, sa.and_(InvoiceItem.invoice_id == Invoice.id, InvoiceItem.merchant_id == Invoice.merchant_id)))
            .where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))
            .group_by(Invoice.id, Invoice.tax_amount_paise)
            .having(func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0) != Invoice.tax_amount_paise)
        ).all()
        add_check("invoice_tax_header_vs_item_sum", "difference_detected" if inv_sum else "matched", len(inv_sum), sum(_amount(r[1]) for r in inv_sum), sum(_amount(r[2]) for r in inv_sum), "invoices.tax_amount_paise vs sum(invoice_items.tax_amount_paise)", [r[0] for r in inv_sum], "Issued invoice header tax must equal sum of item tax.", "/invoices")

        rate_rows = self.db.execute(
            select(InvoiceItem.id, InvoiceItem.tax_amount_paise, InvoiceItem.tax_rate_bps, InvoiceItem.total_amount_paise, InvoiceItem.invoice_id)
            .select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id)))
            .where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))
        ).all()
        rate_mismatch = []
        for row in rate_rows:
            taxable = max(0, _amount(row[3]) - _amount(row[1]))
            expected = (taxable * _amount(row[2]) + 5000) // 10000
            if expected != _amount(row[1]):
                rate_mismatch.append((row[0], _amount(row[1]), expected))
        add_check("recorded_rate_expected_tax_vs_recorded_tax", "difference_detected" if rate_mismatch else "matched", len(rate_mismatch), sum(r[1] for r in rate_mismatch), sum(r[2] for r in rate_mismatch), "integer half-up: (taxable*rate_bps+5000)//10000", [r[0] for r in rate_mismatch], "Expected tax computed from recorded rate and taxable amount using integer half-up.", "/invoices")

        fee_rows = self.db.execute(
            select(TaxRecord.id, TaxRecord.total_tax_paise, func.coalesce(func.sum(SettlementItem.gst_paise), 0))
            .select_from(TaxRecord.__table__.outerjoin(SettlementItem.__table__, sa.and_(SettlementItem.transaction_id == TaxRecord.reference_id, SettlementItem.merchant_id == TaxRecord.merchant_id)))
            .where(TaxRecord.merchant_id == self.merchant_id, TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE, self._date_filter(TaxRecord.created_at, window))
            .group_by(TaxRecord.id, TaxRecord.total_tax_paise)
            .having(func.coalesce(func.sum(SettlementItem.gst_paise), 0) != TaxRecord.total_tax_paise)
        ).all()
        add_check("fee_gst_vs_settlement_item_gst", "difference_detected" if fee_rows else "matched", len(fee_rows), sum(_amount(r[1]) for r in fee_rows), sum(_amount(r[2]) for r in fee_rows), "tax_records.processing_fee vs settlement_items.gst_paise", [r[0] for r in fee_rows], "Processing fee GST should match allocated settlement item GST evidence.", "/settlements")

        st_rows = self.db.execute(
            select(Settlement.id, Settlement.gst_amount_paise, func.coalesce(func.sum(SettlementItem.gst_paise), 0))
            .select_from(Settlement.__table__.outerjoin(SettlementItem.__table__, sa.and_(SettlementItem.settlement_id == Settlement.id, SettlementItem.merchant_id == Settlement.merchant_id)))
            .where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, window))
            .group_by(Settlement.id, Settlement.gst_amount_paise)
            .having(func.coalesce(func.sum(SettlementItem.gst_paise), 0) != Settlement.gst_amount_paise)
        ).all()
        add_check("settlement_header_gst_vs_item_gst", "requires_review" if st_rows else "matched", len(st_rows), sum(_amount(r[1]) for r in st_rows), sum(_amount(r[2]) for r in st_rows), "settlements.gst_amount_paise authoritative; items evidence", [r[0] for r in st_rows], "Settlement header GST is authoritative; differences require review and must not double-count.", "/settlements")

        refund_missing = self.db.execute(
            select(Refund.id)
            .select_from(Refund.__table__.outerjoin(TaxAdjustment.__table__, sa.and_(TaxAdjustment.refund_id == Refund.id, TaxAdjustment.merchant_id == Refund.merchant_id)))
            .where(Refund.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, window))
            .group_by(Refund.id)
            .having(func.count(TaxAdjustment.id) == 0)
        ).all()
        add_check("refund_processed_without_signed_tax_adjustment", "missing_evidence" if refund_missing else "matched", len(refund_missing), len(refund_missing), 0, "processed refunds without tax_adjustments", [r[0] for r in refund_missing], "Processed refunds should have signed tax adjustment evidence when applicable.", "/refunds")

        dup_rows = self.db.execute(
            select(TaxRecord.reference_type.cast(sa.String), TaxRecord.reference_id, func.count(TaxRecord.id), func.array_agg(TaxRecord.id))
            .where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window))
            .group_by(TaxRecord.reference_type, TaxRecord.reference_id)
            .having(func.count(TaxRecord.id) > 1)
        ).all()
        dup_ids = []
        for r in dup_rows:
            dup_ids.extend(list(r[3] or []))
        add_check("duplicate_tax_reference", "difference_detected" if dup_rows else "matched", len(dup_rows), sum(_amount(r[2]) for r in dup_rows), len(dup_rows), "tax_records unique by merchant/reference_type/reference_id", dup_ids, "Duplicate tax references indicate data inconsistency.", "/tax/intelligence/explorer")

        invalid_rows = self.db.execute(
            select(TaxRecord.id).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window), sa.or_(TaxRecord.cgst_paise < 0, TaxRecord.sgst_paise < 0, TaxRecord.igst_paise < 0, TaxRecord.total_tax_paise != TaxRecord.cgst_paise + TaxRecord.sgst_paise + TaxRecord.igst_paise))
        ).all()
        add_check("invalid_gst_components_or_tax_totals", "difference_detected" if invalid_rows else "matched", len(invalid_rows), len(invalid_rows), 0, "component signs and total equality", [r[0] for r in invalid_rows], "GST components must be non-negative and sum to total tax.", "/tax/intelligence/explorer")

        missing_source = self.db.execute(
            select(TaxRecord.id)
            .select_from(TaxRecord.__table__.outerjoin(Transaction.__table__, sa.and_(Transaction.id == TaxRecord.reference_id, Transaction.merchant_id == TaxRecord.merchant_id, TaxRecord.reference_type.in_([TaxReferenceType.PAYMENT_PROCESSING_FEE, TaxReferenceType.MERCHANT_SALE]))).outerjoin(Invoice.__table__, sa.and_(Invoice.id == TaxRecord.reference_id, Invoice.merchant_id == TaxRecord.merchant_id, TaxRecord.reference_type == TaxReferenceType.INVOICE)))
            .where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window), sa.or_(sa.and_(TaxRecord.reference_type.in_([TaxReferenceType.PAYMENT_PROCESSING_FEE, TaxReferenceType.MERCHANT_SALE]), Transaction.id.is_(None)), sa.and_(TaxRecord.reference_type == TaxReferenceType.INVOICE, Invoice.id.is_(None))))
        ).all()
        add_check("tax_record_without_linked_source", "missing_evidence" if missing_source else "matched", len(missing_source), len(missing_source), 0, "tax_records reference_id linked to source table", [r[0] for r in missing_source], "Every tax record should link to a persisted transaction or invoice.", "/tax/intelligence/explorer")

        status_counts = {s: 0 for s in ["matched", "difference_detected", "missing_evidence", "not_applicable", "requires_review"]}
        for c in checks:
            status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1
        overall = "matched"
        for s in ["missing_evidence", "difference_detected", "requires_review"]:
            if status_counts.get(s, 0):
                overall = s
                break
        metrics = {"check_count": len(checks), **{f"{k}_count": v for k, v in status_counts.items()}, "overall_status": overall}
        metrics.update(self._paginate(select(sa.literal(1)).where(sa.false()), query)[1]) if False else None
        page, page_size = self._clamp_page(query)
        total = len(checks)
        start = (page - 1) * page_size
        items = checks[start:start + page_size]
        metrics["page"] = page
        metrics["page_size"] = page_size
        metrics["total"] = total
        prev_metrics = {"overall_status": self.reconciliation_v2(TaxComplianceQuery(**{**query.model_dump(), "range_key": prev.key if False else query.range_key, "start_date": prev.start.date() if query.start_date else None, "end_date": prev.end.date() if query.end_date else None, "financial_year": query.financial_year, "quarter": query.quarter, "period": query.period})).metrics.get("overall_status", "unknown")} if False else None
        return self._envelope(self._cohort_out(window), "Deterministic reconciliation checks over persisted tax, source, settlement and refund data.", metrics, items, None)

    def data_quality(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Data quality", natural_basis="issued_at")
        checks = []
        def add(check, category, status, applicable, satisfied, observed, expected, detail, note, source_path):
            checks.append({
                "check": check,
                "category": category,
                "status": status,
                "applicable": bool(applicable),
                "satisfied": bool(satisfied),
                "observed_count": int(observed),
                "expected_count": int(expected),
                "detail": detail,
                "note": note,
                "source_path": source_path,
            })
        inv_scope = select(Invoice.id).where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window), Invoice.invoice_status.in_(ELIGIBLE_INVOICE_STATUSES))
        inv_total = int(self.db.scalar(select(func.count()).select_from(inv_scope.subquery())) or 0)
        missing_gstin = int(self.db.scalar(select(func.count(Invoice.id)).where(Invoice.id.in_(inv_scope), sa.or_(Invoice.gstin.is_(None), func.trim(Invoice.gstin) == ""))) or 0)
        add("missing_invoice_gstin", "invoice", "missing_evidence" if missing_gstin else "satisfied", inv_total > 0, missing_gstin == 0 and inv_total > 0, missing_gstin, inv_total, "Invoices missing GSTIN.", "GSTIN capture is expected for GST evidence; missing values require review.", "/invoices")

        rate_missing = int(self.db.scalar(select(func.count(InvoiceItem.id)).select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id))).where(Invoice.merchant_id == self.merchant_id, Invoice.id.in_(inv_scope), InvoiceItem.tax_rate_bps.is_(None))) or 0)
        rate_total = int(self.db.scalar(select(func.count(InvoiceItem.id)).select_from(InvoiceItem.__table__.join(Invoice.__table__, sa.and_(Invoice.id == InvoiceItem.invoice_id, Invoice.merchant_id == InvoiceItem.merchant_id))).where(Invoice.merchant_id == self.merchant_id, Invoice.id.in_(inv_scope))) or 0)
        add("missing_invoice_rate_bps", "invoice", "missing_evidence" if rate_missing else ("satisfied" if rate_total else "not_applicable"), rate_total > 0, rate_missing == 0 and rate_total > 0, rate_missing, rate_total, "Invoice line items missing tax rate.", "Missing rate is reported; no rate is inferred.", "/invoices")

        missing_taxable = int(self.db.scalar(select(func.count(TaxRecord.id)).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window), sa.or_(TaxRecord.taxable_amount_paise.is_(None), TaxRecord.taxable_amount_paise < 0))) or 0)
        tax_total = int(self.db.scalar(select(func.count(TaxRecord.id)).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window))) or 0)
        add("missing_taxable_amounts", "tax_record", "missing_evidence" if missing_taxable else ("satisfied" if tax_total else "not_applicable"), tax_total > 0, missing_taxable == 0 and tax_total > 0, missing_taxable, tax_total, "Tax records with missing/invalid taxable amounts.", "Taxable amount should be present and non-negative.", "/tax/intelligence/explorer")

        no_component = int(self.db.scalar(select(func.count(TaxRecord.id)).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window), TaxRecord.cgst_paise == 0, TaxRecord.sgst_paise == 0, TaxRecord.igst_paise == 0, TaxRecord.total_tax_paise > 0)) or 0)
        add("missing_component_breakdown", "tax_record", "missing_evidence" if no_component else ("satisfied" if tax_total else "not_applicable"), tax_total > 0, no_component == 0 and tax_total > 0, no_component, tax_total, "Tax records with total GST but no component split.", "Generic GST is allowed but must be reported as missing component breakdown.", "/tax/intelligence/explorer")

        dup_inv = self.db.execute(select(Invoice.invoice_number, func.count(Invoice.id)).where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window)).group_by(Invoice.invoice_number).having(func.count(Invoice.id) > 1)).all()
        dup_count = sum(int(r[1]) for r in dup_inv)
        add("duplicate_invoice_numbers", "invoice", "data_inconsistency" if dup_inv else ("satisfied" if inv_total else "not_applicable"), inv_total > 0, len(dup_inv) == 0 and inv_total > 0, dup_count, inv_total, "Duplicate invoice numbers in scope.", "Invoice numbers should be unique per merchant.", "/invoices")

        item_tax_sub = (
            select(InvoiceItem.invoice_id.label("invoice_id"), func.coalesce(func.sum(InvoiceItem.tax_amount_paise), 0).label("item_tax"))
            .where(InvoiceItem.merchant_id == self.merchant_id)
            .group_by(InvoiceItem.invoice_id)
            .subquery()
        )
        inconsistent_inv = int(
            self.db.scalar(
                select(func.count(Invoice.id))
                .select_from(Invoice.__table__.outerjoin(item_tax_sub, item_tax_sub.c.invoice_id == Invoice.id))
                .where(
                    Invoice.merchant_id == self.merchant_id,
                    self._period_filter_for_column(Invoice.issued_at, window),
                    func.coalesce(item_tax_sub.c.item_tax, 0) != Invoice.tax_amount_paise,
                )
            )
            or 0
        )
        add("inconsistent_invoice_tax_totals", "invoice", "data_inconsistency" if inconsistent_inv else ("satisfied" if inv_total else "not_applicable"), inv_total > 0, inconsistent_inv == 0 and inv_total > 0, inconsistent_inv, inv_total, "Invoice header tax differs from item sum.", "Header and item totals must reconcile.", "/invoices")

        negative_tax = int(self.db.scalar(select(func.count(TaxRecord.id)).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window), sa.or_(TaxRecord.cgst_paise < 0, TaxRecord.sgst_paise < 0, TaxRecord.igst_paise < 0, TaxRecord.total_tax_paise < 0, TaxRecord.taxable_amount_paise < 0))) or 0)
        add("negative_tax_values", "tax_record", "data_inconsistency" if negative_tax else ("satisfied" if tax_total else "not_applicable"), tax_total > 0, negative_tax == 0 and tax_total > 0, negative_tax, tax_total, "Tax records with negative component values.", "Persisted tax records must be non-negative; reversals belong in tax_adjustments.", "/tax/intelligence/explorer")

        missing_adj_ref = int(self.db.scalar(select(func.count(TaxAdjustment.id)).where(TaxAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(TaxAdjustment.created_at, window), sa.or_(TaxAdjustment.refund_id.is_(None), TaxAdjustment.transaction_id.is_(None), TaxAdjustment.tax_record_id.is_(None)))) or 0)
        adj_total = int(self.db.scalar(select(func.count(TaxAdjustment.id)).where(TaxAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(TaxAdjustment.created_at, window))) or 0)
        add("missing_adjustment_refs", "adjustment", "missing_evidence" if missing_adj_ref else ("satisfied" if adj_total else "not_applicable"), adj_total > 0, missing_adj_ref == 0 and adj_total > 0, missing_adj_ref, adj_total, "Tax adjustments missing required references.", "Adjustments must reference refund, transaction and tax record.", "/refunds")

        st_scope = select(Settlement.id, Settlement.gst_amount_paise).where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, window))
        st_total = int(self.db.scalar(select(func.count()).select_from(st_scope.subquery())) or 0)
        st_item_sub = (
            select(SettlementItem.settlement_id.label("settlement_id"), func.coalesce(func.sum(SettlementItem.gst_paise), 0).label("item_gst"))
            .where(SettlementItem.merchant_id == self.merchant_id)
            .group_by(SettlementItem.settlement_id)
            .subquery()
        )
        unreconciled_st = int(
            self.db.scalar(
                select(func.count(Settlement.id))
                .select_from(Settlement.__table__.outerjoin(st_item_sub, st_item_sub.c.settlement_id == Settlement.id))
                .where(
                    Settlement.merchant_id == self.merchant_id,
                    self._period_filter_for_column(Settlement.settlement_date, window),
                    func.coalesce(st_item_sub.c.item_gst, 0) != Settlement.gst_amount_paise,
                )
            )
            or 0
        )
        add("unreconciled_settlement_tax_deductions", "settlement", "review_required" if unreconciled_st else ("satisfied" if st_total else "not_applicable"), st_total > 0, unreconciled_st == 0 and st_total > 0, unreconciled_st, st_total, "Settlement header GST differs from item GST evidence.", "Header GST is authoritative; differences require review, not double counting.", "/settlements")

        add("missing_place_of_supply", "invoice", "informational", False, False, 0, inv_total, "Place of supply is not modeled in this dataset.", "Informational/unavailable. Do not assume place of supply or split CGST/SGST for IGST.", "/invoices")

        applicable = [c for c in checks if c["applicable"]]
        satisfied = [c for c in applicable if c["satisfied"]]
        readiness_bps = safe_bps(len(satisfied), len(applicable))
        metrics = {
            "check_count": len(checks),
            "applicable_check_count": len(applicable),
            "satisfied_check_count": len(satisfied),
            "inconsistency_count": sum(1 for c in checks if c["status"] == "data_inconsistency"),
            "missing_evidence_count": sum(1 for c in checks if c["status"] == "missing_evidence"),
            "informational_count": sum(1 for c in checks if c["status"] == "informational"),
            "readiness_bps": readiness_bps,
        }
        page, page_size = self._clamp_page(query)
        metrics["page"] = page
        metrics["page_size"] = page_size
        metrics["total"] = len(checks)
        items = checks[(page - 1) * page_size:(page - 1) * page_size + page_size]
        return self._envelope(self._cohort_out(window), "Data quality checks are deterministic and report evidence gaps without inferring missing tax data.", metrics, items, None)

    def insights(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="tax_period", source_label="Insights", natural_basis="tax_period")
        prev = self._previous_window(window)
        cur = self.summary_like_metrics(window)
        old = self.summary_like_metrics(prev)
        insights = []
        def add(rule, title, description, severity, recorded, previous, count, evidence, action, source_path):
            change = safe_bps(recorded - previous, abs(previous) if previous else (recorded or 1))
            insights.append({
                "id": f"insight-{rule}",
                "title": title,
                "description": description,
                "severity": severity,
                "rule": rule,
                "recorded_paise": int(recorded),
                "previous_paise": int(previous),
                "change_bps": int(change),
                "count": int(count),
                "evidence": evidence,
                "action": action,
                "source_path": source_path,
                "navigation": source_path,
            })
        if cur["total_tax_paise"] != old["total_tax_paise"]:
            add("total_tax_change", "Total tax changed vs previous window", "Deterministic comparison of total tax over equal-length windows.", "attention" if cur["total_tax_paise"] > old["total_tax_paise"] else "positive", cur["total_tax_paise"], old["total_tax_paise"], cur["record_count"], "tax_records.total_tax_paise", "Review tax period and reconciliation checks.", "/tax/intelligence/summary")
        if cur["adjustment_count"] != old["adjustment_count"] or cur["signed_adjustment_paise"] != old["signed_adjustment_paise"]:
            add("adjustment_change", "Signed tax adjustments changed", "Refund-driven signed tax adjustments compared to previous window.", "attention" if cur["signed_adjustment_paise"] < old["signed_adjustment_paise"] else "positive", cur["signed_adjustment_paise"], old["signed_adjustment_paise"], cur["adjustment_count"], "tax_adjustments.total_tax_paise", "Inspect refund adjustments and evidence.", "/tax/intelligence/refund-adjustments")
        if cur["missing_evidence_count"] > 0:
            add("missing_evidence", "Missing evidence requires review", "Records with missing source links or adjustment evidence were detected.", "attention", cur["missing_evidence_count"], old["missing_evidence_count"], cur["missing_evidence_count"], "reconciliation/data quality checks", "Open reconciliation and data quality.", "/tax/intelligence/reconciliation-v2")
        metrics = {
            "insight_count": len(insights),
            "positive_count": sum(1 for i in insights if i["severity"] == "positive"),
            "attention_count": sum(1 for i in insights if i["severity"] == "attention"),
        }
        page, page_size = self._clamp_page(query)
        metrics.update({"page": page, "page_size": page_size, "total": len(insights)})
        items = insights[(page - 1) * page_size:(page - 1) * page_size + page_size]
        return self._envelope(self._cohort_out(window), "Deterministic insights based on persisted records; Gemini not configured.", metrics, items, old)

    def summary_like_metrics(self, window: ComplianceWindow) -> dict[str, int]:
        tax = self.db.execute(select(func.coalesce(func.sum(TaxRecord.total_tax_paise), 0), func.count(TaxRecord.id)).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window))).one()
        adj = self.db.execute(select(func.coalesce(func.sum(TaxAdjustment.total_tax_paise), 0), func.count(TaxAdjustment.id)).where(TaxAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(TaxAdjustment.created_at, window))).one()
        missing_ref = self.db.execute(select(func.count(Refund.id)).select_from(Refund.__table__.outerjoin(TaxAdjustment.__table__, sa.and_(TaxAdjustment.refund_id == Refund.id, TaxAdjustment.merchant_id == Refund.merchant_id))).where(Refund.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, window)).group_by(Refund.id).having(func.count(TaxAdjustment.id) == 0)).all()
        return {
            "total_tax_paise": _amount(tax[0]),
            "record_count": _amount(tax[1]),
            "signed_adjustment_paise": _amount(adj[0]),
            "adjustment_count": _amount(adj[1]),
            "missing_evidence_count": len(missing_ref),
        }

    def evidence(self, query: TaxComplianceQuery) -> TaxComplianceEnvelopeOut:
        window = self._resolve_window(query, default_date_basis="created_at", source_label="Evidence", natural_basis="created_at")
        page, page_size = self._clamp_page(query)
        offset = (page - 1) * page_size
        q = (query.search or "").strip().lower()
        def qfilter(*vals):
            if not q:
                return True
            return any(q in str(v or "").lower() for v in vals)
        rows = []
        for r in self.db.execute(select(TaxRecord.id, TaxRecord.reference_type, TaxRecord.reference_id, TaxRecord.total_tax_paise, TaxRecord.created_at).where(TaxRecord.merchant_id == self.merchant_id, self._date_filter(TaxRecord.created_at, window)).order_by(TaxRecord.created_at.desc()).limit(500)).all():
            item = {"id": r[0], "type": "tax_record", "reference": r[2], "field": "total_tax_paise", "value": _amount(r[3]), "timestamp": r[4].isoformat() if r[4] else None, "source": "tax_records", "navigation_action": f"/tax/records/{r[0]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(Transaction.id, Transaction.payment_id, Transaction.gst_paise, func.coalesce(Transaction.captured_at, Transaction.created_at)).where(Transaction.merchant_id == self.merchant_id, self._period_filter_for_column(func.coalesce(Transaction.captured_at, Transaction.created_at), window)).order_by(func.coalesce(Transaction.captured_at, Transaction.created_at).desc()).limit(500)).all():
            item = {"id": r[0], "type": "transaction", "reference": r[1] or r[0], "field": "gst_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "transactions", "navigation_action": f"/transactions/{r[0]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(Invoice.id, Invoice.invoice_number, Invoice.tax_amount_paise, Invoice.issued_at).where(Invoice.merchant_id == self.merchant_id, self._period_filter_for_column(Invoice.issued_at, window)).order_by(Invoice.issued_at.desc()).limit(500)).all():
            item = {"id": r[0], "type": "invoice", "reference": r[1], "field": "tax_amount_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "invoices", "navigation_action": f"/invoices/{r[0]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(Settlement.id, Settlement.settlement_reference, Settlement.gst_amount_paise, Settlement.settlement_date).where(Settlement.merchant_id == self.merchant_id, self._period_filter_for_column(Settlement.settlement_date, window)).order_by(Settlement.settlement_date.desc()).limit(500)).all():
            item = {"id": r[0], "type": "settlement", "reference": r[1], "field": "gst_amount_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "settlements", "navigation_action": f"/settlements/{r[0]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(TaxAdjustment.id, TaxAdjustment.refund_id, TaxAdjustment.total_tax_paise, TaxAdjustment.created_at).where(TaxAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(TaxAdjustment.created_at, window)).order_by(TaxAdjustment.created_at.desc()).limit(500)).all():
            item = {"id": r[0], "type": "tax_adjustment", "reference": r[1], "field": "total_tax_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "tax_adjustments", "navigation_action": f"/refunds/{r[1]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(Refund.id, Refund.refund_reference, Refund.amount_paise, Refund.processed_at).where(Refund.merchant_id == self.merchant_id, Refund.refund_status == RefundStatus.PROCESSED, self._period_filter_for_column(Refund.processed_at, window)).order_by(Refund.processed_at.desc()).limit(500)).all():
            item = {"id": r[0], "type": "refund", "reference": r[1], "field": "amount_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "refunds", "navigation_action": f"/refunds/{r[0]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        for r in self.db.execute(select(InvoiceCreditAdjustment.id, InvoiceCreditAdjustment.invoice_id, InvoiceCreditAdjustment.amount_paise, InvoiceCreditAdjustment.created_at).where(InvoiceCreditAdjustment.merchant_id == self.merchant_id, self._period_filter_for_column(InvoiceCreditAdjustment.created_at, window)).order_by(InvoiceCreditAdjustment.created_at.desc()).limit(500)).all():
            item = {"id": r[0], "type": "invoice_credit_adjustment", "reference": r[1], "field": "amount_paise", "value": _amount(r[2]), "timestamp": r[3].isoformat() if r[3] else None, "source": "invoice_credit_adjustments", "navigation_action": f"/invoices/{r[1]}", "recorded": True}
            if qfilter(item["id"], item["reference"], item["type"]): rows.append(item)
        rows.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
        total = len(rows)
        items = rows[offset:offset + page_size]
        metrics = {"page": page, "page_size": page_size, "total": total, "item_count": len(items)}
        return self._envelope(self._cohort_out(window), "Paginated evidence from persisted financial records.", metrics, items, None)

    def _normalize_note_fy(self, financial_year: str) -> str:
        return _normalize_fy(financial_year)

    def _get_note(self, financial_year: str, tax_period: str | None) -> TaxReviewNote | None:
        fy = self._normalize_note_fy(financial_year)
        stmt = select(TaxReviewNote).where(TaxReviewNote.merchant_id == self.merchant_id, TaxReviewNote.financial_year == fy)
        stmt = stmt.where(TaxReviewNote.tax_period.is_(None) if not tax_period else TaxReviewNote.tax_period == tax_period)
        return self.db.scalar(stmt)

    def get_review_note(self, financial_year: str, tax_period: str | None) -> TaxReviewNoteOut:
        fy = self._normalize_note_fy(financial_year)
        note = self._get_note(fy, tax_period)
        if note is None:
            now = utcnow()
            return TaxReviewNoteOut(merchant_id=self.merchant_id, financial_year=fy, tax_period=tax_period, status="not_reviewed", note="", created_at=now, updated_at=now)
        return TaxReviewNoteOut.model_validate({
            "merchant_id": note.merchant_id,
            "financial_year": note.financial_year,
            "tax_period": note.tax_period,
            "status": note.status,
            "note": note.note,
            "created_at": note.created_at,
            "updated_at": note.updated_at,
        })

    def upsert_review_note(self, payload: TaxReviewNoteUpsertIn) -> TaxReviewNoteOut:
        fy = self._normalize_note_fy(payload.financial_year)
        if payload.tax_period and _fy_from_period(payload.tax_period) != fy:
            raise APIError(400, "invalid_query", "tax_period is outside financial_year.", {"financial_year": fy, "tax_period": payload.tax_period})
        note = self._get_note(fy, payload.tax_period)
        now = utcnow()
        if note is None:
            note = TaxReviewNote(id=new_id(), merchant_id=self.merchant_id, financial_year=fy, tax_period=payload.tax_period, status=payload.status, note=payload.note or "", created_at=now, updated_at=now)
            self.db.add(note)
        else:
            note.status = payload.status
            note.note = payload.note or ""
            note.updated_at = now
        self.db.commit()
        self.db.refresh(note)
        return self.get_review_note(fy, payload.tax_period)

    def list_review_reminders(self, financial_year: str | None) -> list[TaxReviewReminderOut]:
        stmt = select(TaxReviewReminder).where(TaxReviewReminder.merchant_id == self.merchant_id)
        if financial_year:
            stmt = stmt.where(TaxReviewReminder.financial_year == self._normalize_note_fy(financial_year))
        stmt = stmt.order_by(TaxReviewReminder.due_date.asc(), TaxReviewReminder.created_at.asc())
        rows = self.db.scalars(stmt).all()
        return [TaxReviewReminderOut.model_validate({
            "id": r.id, "merchant_id": r.merchant_id, "title": r.title, "financial_year": r.financial_year, "tax_period": r.tax_period, "due_date": r.due_date, "completed": r.completed, "created_at": r.created_at, "updated_at": r.updated_at
        }) for r in rows]

    def create_review_reminder(self, payload: TaxReviewReminderCreateIn) -> TaxReviewReminderOut:
        fy = self._normalize_note_fy(payload.financial_year)
        if payload.tax_period and _fy_from_period(payload.tax_period) != fy:
            raise APIError(400, "invalid_query", "tax_period is outside financial_year.", {"financial_year": fy, "tax_period": payload.tax_period})
        now = utcnow()
        row = TaxReviewReminder(id=new_id(), merchant_id=self.merchant_id, title=payload.title.strip(), financial_year=fy, tax_period=payload.tax_period, due_date=payload.due_date, completed=bool(payload.completed), created_at=now, updated_at=now)
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return TaxReviewReminderOut.model_validate({"id": row.id, "merchant_id": row.merchant_id, "title": row.title, "financial_year": row.financial_year, "tax_period": row.tax_period, "due_date": row.due_date, "completed": row.completed, "created_at": row.created_at, "updated_at": row.updated_at})

    def patch_review_reminder(self, reminder_id: str, payload: TaxReviewReminderPatchIn) -> TaxReviewReminderOut:
        row = self.db.scalar(select(TaxReviewReminder).where(TaxReviewReminder.merchant_id == self.merchant_id, TaxReviewReminder.id == reminder_id))
        if row is None:
            raise not_found("TaxReviewReminder", reminder_id)
        data = payload.model_dump(exclude_unset=True)
        if "financial_year" in data and data["financial_year"] is not None:
            data["financial_year"] = self._normalize_note_fy(data["financial_year"])
        fy = data.get("financial_year", row.financial_year)
        tax_period = data.get("tax_period", row.tax_period)
        if tax_period and _fy_from_period(tax_period) != fy:
            raise APIError(400, "invalid_query", "tax_period is outside financial_year.", {"financial_year": fy, "tax_period": tax_period})
        for key, value in data.items():
            setattr(row, key, value)
        row.updated_at = utcnow()
        self.db.commit()
        self.db.refresh(row)
        return TaxReviewReminderOut.model_validate({"id": row.id, "merchant_id": row.merchant_id, "title": row.title, "financial_year": row.financial_year, "tax_period": row.tax_period, "due_date": row.due_date, "completed": row.completed, "created_at": row.created_at, "updated_at": row.updated_at})

    def export_report(self, report: str, fmt: str, query: TaxComplianceQuery) -> Response:
        report_map = {
            "invoice_gst": self.invoice_gst,
            "processing_fees": self.processing_fees,
            "settlement_deductions": self.settlement_deductions,
            "refund_adjustments": self.refund_adjustments,
            "credit_adjustments": self.credit_adjustments,
            "reconciliation": self.reconciliation_v2,
            "missing_evidence": self.data_quality,
            "period_summary": self.insights,
            "accountant_review": self.insights,
        }
        fn = report_map.get(report)
        if fn is None:
            raise APIError(400, "invalid_report", "Unsupported report.", {"report": report})
        export_query = query.model_copy(update={"page": 1, "page_size": 200})
        payload = fn(export_query)
        items = payload.items
        if fmt == "csv":
            output = io.StringIO()
            writer = csv.writer(output)
            keys = sorted({k for item in items for k in item.keys()}) if items else ["message"]
            writer.writerow([_csv_cell(k) for k in keys])
            for item in items:
                writer.writerow([_csv_cell(item.get(k)) for k in keys])
            if not items:
                writer.writerow([_csv_cell("No records in scope")])
            name = _safe_filename(f"tax_{report}_{payload.cohort.key}")
            path = Path("storage/exports/phase12")
            path.mkdir(parents=True, exist_ok=True)
            file_path = path / f"{name}.csv"
            file_path.write_text(output.getvalue(), encoding="utf-8")
            return Response(content=output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
        if fmt == "pdf":
            try:
                from reportlab.lib.pagesizes import A4
                from reportlab.lib.styles import getSampleStyleSheet
                from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
                from reportlab.lib import colors
            except Exception as exc:
                raise APIError(500, "pdf_dependency_missing", "PDF export dependency is unavailable.", {"error": str(exc)})
            name = _safe_filename(f"tax_{report}_{payload.cohort.key}")
            path = Path("storage/exports/phase12")
            path.mkdir(parents=True, exist_ok=True)
            file_path = path / f"{name}.pdf"
            doc = SimpleDocTemplate(str(file_path), pagesize=A4)
            styles = getSampleStyleSheet()
            story = [Paragraph(f"Tax Compliance Report: {report}", styles["Title"]), Paragraph(PDF_DISCLAIMER, styles["Normal"]), Spacer(1, 12), Paragraph(f"Cohort: {payload.cohort.label}", styles["Normal"]), Spacer(1, 12)]
            keys = sorted({k for item in items for k in item.keys()})[:8] or ["message"]
            data = [keys]
            for item in items[:40]:
                data.append([str(item.get(k, ""))[:60] for k in keys])
            if len(data) == 1:
                data.append(["No records in scope"] + [""] * (len(keys) - 1))
            table = Table(data, repeatRows=1)
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 7)]))
            story.append(table)
            doc.build(story)
            content = file_path.read_bytes()
            return Response(content=content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})
        raise APIError(400, "invalid_format", "Unsupported export format.", {"format": fmt})





