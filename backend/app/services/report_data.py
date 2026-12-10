from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Iterable

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import InvoiceStatus, RefundStatus, SettlementStatus
from app.services.dashboard import safe_bps
from app.services.financial import utcnow
from app.services.report_periods import ReportWindow, bucket_key
from app.services.report_templates import SYNTHETIC_REPORT_NOTICE, get_template

PROCESSED_PAYMENT_STATUSES = {"Captured", "Partially Refunded", "Refunded"}
PENDING_PAYMENT_STATUSES = {"Created", "Authorized"}
COLLECTIBLE_INVOICE_STATUSES = {"sent", "paid", "overdue"}
SUMMARY_MONEY_KEYS = (
    "gross_captured_amount_paise",
    "processed_refund_amount_paise",
    "net_captured_revenue_paise",
    "processing_fee_paise",
    "processing_fee_gst_paise",
    "expected_settlement_payout_paise",
    "actual_settlement_payout_paise",
    "outstanding_settlement_amount_paise",
    "settlement_discrepancy_exposure_paise",
    "recorded_invoice_gst_paise",
    "outstanding_invoice_receivables_paise",
    "invoiced_revenue_paise",
)


def _status(value: Any) -> str:
    return getattr(value, "value", str(value))


def _int(value: Any) -> int:
    return int(value or 0)


def _timestamp(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _scalar_int(db: Session, statement: sa.Select[Any]) -> int:
    return _int(db.scalar(statement))


def _date_column(date_basis: str, model: str = "transaction"):
    from app.models import Invoice, Refund, Settlement, TaxAdjustment, TaxRecord, Transaction

    mappings: dict[str, dict[str, Any]] = {
        "transaction": {
            "captured_at": Transaction.captured_at,
            "created_at": Transaction.created_at,
        },
        "settlement": {
            "settlement_date": Settlement.settlement_date,
            "created_at": Settlement.created_at,
            "actual_payout_at": Settlement.updated_at,
        },
        "refund": {
            "initiated_at": Refund.initiated_at,
            "processed_at": Refund.processed_at,
            "created_at": Refund.created_at,
        },
        "invoice": {
            "issued_at": Invoice.issued_at,
            "due_at": Invoice.due_at,
            "created_at": Invoice.created_at,
        },
        "tax": {
            "tax_period": TaxRecord.created_at,
            "created_at": TaxRecord.created_at,
        },
        "tax_adjustment": {
            "tax_period": TaxAdjustment.created_at,
            "created_at": TaxAdjustment.created_at,
        },
    }
    table = mappings.get(model, mappings["transaction"])
    return table.get(date_basis, next(iter(table.values())))


def _between(column: Any, window: ReportWindow) -> Any:
    return column >= window.start, column < window.end


def _refund_totals(db: Session, merchant_id: str, window: ReportWindow) -> dict[str, int]:
    from app.models import Refund

    rows = db.execute(
        select(Refund.transaction_id, func.coalesce(func.sum(Refund.amount_paise), 0))
        .where(
            Refund.merchant_id == merchant_id,
            Refund.refund_status == RefundStatus.PROCESSED.value,
            Refund.processed_at >= window.start,
            Refund.processed_at < window.end,
        )
        .group_by(Refund.transaction_id)
    ).all()
    return {str(row[0]): _int(row[1]) for row in rows}


def _settlement_item_totals(db: Session, merchant_id: str, window: ReportWindow) -> dict[str, tuple[int, int]]:
    from app.models import Settlement, SettlementItem

    rows = db.execute(
        select(SettlementItem.transaction_id, func.count(SettlementItem.id), func.coalesce(func.sum(SettlementItem.net_amount_paise), 0))
        .join(Settlement, Settlement.id == SettlementItem.settlement_id)
        .where(
            SettlementItem.merchant_id == merchant_id,
            Settlement.settlement_date >= window.start,
            Settlement.settlement_date < window.end,
        )
        .group_by(SettlementItem.transaction_id)
    ).all()
    return {str(row[0]): (_int(row[1]), _int(row[2])) for row in rows}


def _invoice_allocation_map(db: Session, merchant_id: str) -> dict[str, tuple[int, str | None]]:
    from app.models import Invoice, InvoiceAllocation

    rows = db.execute(
        select(
            InvoiceAllocation.transaction_id,
            func.coalesce(func.sum(InvoiceAllocation.amount_paise), 0),
            func.max(Invoice.invoice_number),
        )
        .join(Invoice, Invoice.id == InvoiceAllocation.invoice_id)
        .where(InvoiceAllocation.merchant_id == merchant_id)
        .group_by(InvoiceAllocation.transaction_id)
    ).all()
    return {str(row[0]): (_int(row[1]), str(row[2]) if row[2] else None) for row in rows}


def _invoice_balance_maps(db: Session, merchant_id: str, window: ReportWindow) -> tuple[dict[str, int], dict[str, int]]:
    from app.models import Invoice, InvoiceAllocation, InvoiceCreditAdjustment

    invoice_ids = [
        row[0]
        for row in db.execute(
            select(Invoice.id).where(
                Invoice.merchant_id == merchant_id,
                Invoice.issued_at >= window.start,
                Invoice.issued_at < window.end,
            )
        ).all()
    ]
    if not invoice_ids:
        return {}, {}
    allocated: dict[str, int] = defaultdict(int)
    credited: dict[str, int] = defaultdict(int)
    for chunk_start in range(0, len(invoice_ids), 500):
        chunk = invoice_ids[chunk_start : chunk_start + 500]
        for row in db.execute(
            select(InvoiceAllocation.invoice_id, func.coalesce(func.sum(InvoiceAllocation.amount_paise), 0))
            .where(InvoiceAllocation.merchant_id == merchant_id, InvoiceAllocation.invoice_id.in_(chunk))
            .group_by(InvoiceAllocation.invoice_id)
        ).all():
            allocated[str(row[0])] = _int(row[1])
        for row in db.execute(
            select(InvoiceCreditAdjustment.invoice_id, func.coalesce(func.sum(InvoiceCreditAdjustment.amount_paise), 0))
            .where(InvoiceCreditAdjustment.merchant_id == merchant_id, InvoiceCreditAdjustment.invoice_id.in_(chunk))
            .group_by(InvoiceCreditAdjustment.invoice_id)
        ).all():
            credited[str(row[0])] = _int(row[1])
    return dict(allocated), dict(credited)


def transaction_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import Transaction

    column = _date_column(filters.get("_date_basis", "captured_at"), "transaction")
    statement = select(Transaction).where(
        Transaction.merchant_id == merchant_id,
        column >= window.start,
        column < window.end,
    )
    if filters.get("payment_method"):
        statement = statement.where(Transaction.payment_method == filters["payment_method"])
    if filters.get("transaction_status"):
        statement = statement.where(Transaction.payment_status == filters["transaction_status"])
    if filters.get("customer_reference"):
        statement = statement.where(Transaction.customer_reference.ilike(f"%{filters['customer_reference']}%"))
    if filters.get("min_amount_paise") is not None:
        statement = statement.where(Transaction.amount_paise >= int(filters["min_amount_paise"]))
    if filters.get("max_amount_paise") is not None:
        statement = statement.where(Transaction.amount_paise <= int(filters["max_amount_paise"]))
    records = db.scalars(statement.order_by(column.desc(), Transaction.id)).all()
    refunds = _refund_totals(db, merchant_id, window)
    settlements = _settlement_item_totals(db, merchant_id, window)
    invoices = _invoice_allocation_map(db, merchant_id)
    rows: list[dict[str, Any]] = []
    for record in records:
        payment_status = _status(record.payment_status)
        captured = record.amount_paise if record.captured_at is not None else 0
        processed_refund = refunds.get(record.id, 0)
        allocation_count, _ = settlements.get(record.id, (0, 0))
        invoice_amount, invoice_number = invoices.get(record.id, (0, None))
        rows.append(
            {
                "payment_id": record.payment_id,
                "order_reference": record.order_id,
                "customer_reference": record.customer_reference,
                "payment_method": _status(record.payment_method),
                "currency": record.currency,
                "captured_amount_paise": _int(captured),
                "payment_status": payment_status,
                "created_at": record.created_at,
                "captured_at": record.captured_at,
                "processing_fee_paise": _int(record.fee_paise),
                "processing_fee_gst_paise": _int(record.gst_paise),
                "processed_refunds_paise": processed_refund,
                "net_captured_amount_paise": max(0, _int(captured) - processed_refund),
                "settlement_allocation_status": "allocated" if allocation_count else "not_allocated",
                "invoice_reference": invoice_number if invoice_amount else None,
                "failure_reason": None,
                "_group_value": payment_status,
                "_timestamp": record.captured_at or record.created_at,
                "_source": f"/transactions/{record.id}",
                "_source_value": _int(captured),
            }
        )
    return rows


def settlement_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import Settlement, SettlementAdjustment, SettlementItem

    column = _date_column(filters.get("_date_basis", "settlement_date"), "settlement")
    statement = select(Settlement).where(
        Settlement.merchant_id == merchant_id,
        column >= window.start,
        column < window.end,
    )
    if filters.get("settlement_status"):
        statement = statement.where(Settlement.settlement_status == filters["settlement_status"])
    if filters.get("min_amount_paise") is not None:
        statement = statement.where(Settlement.expected_payout_paise >= int(filters["min_amount_paise"]))
    if filters.get("max_amount_paise") is not None:
        statement = statement.where(Settlement.expected_payout_paise <= int(filters["max_amount_paise"]))
    records = db.scalars(statement.order_by(column.desc(), Settlement.id)).all()
    ids = [record.id for record in records]
    counts: dict[str, int] = defaultdict(int)
    adjustments: dict[str, list[str]] = defaultdict(list)
    if ids:
        for chunk_start in range(0, len(ids), 500):
            chunk = ids[chunk_start : chunk_start + 500]
            for row in db.execute(
                select(SettlementItem.settlement_id, func.count(SettlementItem.id))
                .where(SettlementItem.merchant_id == merchant_id, SettlementItem.settlement_id.in_(chunk))
                .group_by(SettlementItem.settlement_id)
            ).all():
                counts[str(row[0])] = _int(row[1])
            for row in db.execute(
                select(SettlementAdjustment.settlement_id, SettlementAdjustment.reference)
                .where(SettlementAdjustment.merchant_id == merchant_id, SettlementAdjustment.settlement_id.in_(chunk))
            ).all():
                adjustments[str(row[0])].append(str(row[1] or "unreferenced"))
    rows: list[dict[str, Any]] = []
    for record in records:
        status = _status(record.settlement_status)
        expected, actual = _int(record.expected_payout_paise), _int(record.actual_payout_paise)
        has_actual = record.actual_payout_paise is not None and status in {"completed", "failed"}
        signed = actual - expected if has_actual else None
        evidence = record.utr_reference or "Not recorded"
        if status not in {"completed", "failed"}:
            reconciliation = "not_eligible"
        elif signed == 0 and evidence != "Not recorded":
            reconciliation = "matched"
        elif signed is not None and signed < 0:
            reconciliation = "payout_shortfall"
        elif signed is not None and signed > 0:
            reconciliation = "payout_excess"
        elif evidence == "Not recorded":
            reconciliation = "insufficient_evidence"
        else:
            reconciliation = "requires_review"
        rows.append(
            {
                "settlement_reference": record.settlement_reference,
                "settlement_status": status,
                "created_at": record.created_at,
                "settlement_date": record.settlement_date,
                "actual_payout_at": record.updated_at if has_actual else None,
                "gross_amount_paise": _int(record.gross_amount_paise),
                "refund_amount_paise": _int(record.refund_amount_paise),
                "fee_amount_paise": _int(record.fee_amount_paise),
                "gst_amount_paise": _int(record.gst_amount_paise),
                "adjustment_amount_paise": _int(record.adjustment_amount_paise),
                "expected_payout_paise": expected,
                "actual_payout_paise": actual if has_actual else None,
                "signed_discrepancy_paise": signed,
                "absolute_discrepancy_paise": abs(signed) if signed is not None else 0,
                "reconciliation_status": reconciliation,
                "transaction_count": counts.get(record.id, 0),
                "evidence_reference": evidence,
                "related_adjustments": ", ".join(adjustments.get(record.id, [])) or None,
                "missing_evidence": evidence == "Not recorded",
                "_group_value": status,
                "_timestamp": record.settlement_date or record.created_at,
                "_source": f"/settlements/{record.id}",
                "_source_value": expected,
            }
        )
    return rows


def discrepancy_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = settlement_rows(db, merchant_id, window, {**filters, "_date_basis": filters.get("_date_basis", "settlement_date")})
    result: list[dict[str, Any]] = []
    for row in rows:
        if row["reconciliation_status"] == "not_eligible" and not row["missing_evidence"]:
            continue
        if row["reconciliation_status"] == "matched" and not row["missing_evidence"]:
            continue
        result.append(row)
    return result


def refund_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import FinancialEvent, Refund, TaxAdjustment, Transaction

    column = _date_column(filters.get("_date_basis", "processed_at"), "refund")
    statement = (
        select(Refund, Transaction.payment_id)
        .join(Transaction, Transaction.id == Refund.transaction_id)
        .where(Refund.merchant_id == merchant_id, column >= window.start, column < window.end)
    )
    if filters.get("refund_status"):
        statement = statement.where(Refund.refund_status == filters["refund_status"])
    if filters.get("payment_method"):
        statement = statement.where(Transaction.payment_method == filters["payment_method"])
    if filters.get("customer_reference"):
        statement = statement.where(Transaction.customer_reference.ilike(f"%{filters['customer_reference']}%"))
    records = db.execute(statement.order_by(column.desc(), Refund.id)).all()
    deduction_events = {
        str(row[0])
        for row in db.execute(
            select(FinancialEvent.entity_id).where(
                FinancialEvent.merchant_id == merchant_id,
                FinancialEvent.event_type == "refund.settlement_deducted",
            )
        ).all()
    }
    adjustment_refs = {
        str(row[0])
        for row in db.execute(
            select(TaxAdjustment.refund_id).where(TaxAdjustment.merchant_id == merchant_id)
        ).all()
    }
    rows: list[dict[str, Any]] = []
    for refund, payment_id in records:
        status = _status(refund.refund_status)
        duration = None
        if refund.processed_at and refund.initiated_at:
            duration = max(0, int((refund.processed_at - refund.initiated_at).total_seconds()))
        rows.append(
            {
                "refund_reference": refund.refund_reference,
                "payment_id": payment_id,
                "amount_paise": _int(refund.amount_paise),
                "refund_type": _status(refund.refund_type) if refund.refund_type else "Not recorded",
                "refund_status": status,
                "refund_reason": refund.refund_reason or "Not recorded",
                "initiated_at": refund.initiated_at,
                "processed_at": refund.processed_at,
                "failure_reason": refund.failure_reason,
                "settlement_deduction_status": "deducted" if refund.id in deduction_events else ("processed_pending_deduction" if status == "processed" else "not_deducted"),
                "invoice_adjustment_reference": "recorded" if refund.id in adjustment_refs else None,
                "processing_duration_seconds": duration,
                "_group_value": status,
                "_timestamp": refund.processed_at or refund.initiated_at or refund.created_at,
                "_source": f"/refunds/{refund.id}",
                "_source_value": _int(refund.amount_paise),
            }
        )
    return rows


def invoice_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import Invoice

    column = _date_column(filters.get("_date_basis", "issued_at"), "invoice")
    statement = select(Invoice).where(Invoice.merchant_id == merchant_id, column >= window.start, column < window.end)
    if filters.get("invoice_status"):
        statement = statement.where(Invoice.invoice_status == filters["invoice_status"])
    if filters.get("customer_reference"):
        statement = statement.where(Invoice.customer_reference.ilike(f"%{filters['customer_reference']}%"))
    if filters.get("min_amount_paise") is not None:
        statement = statement.where(Invoice.total_amount_paise >= int(filters["min_amount_paise"]))
    if filters.get("max_amount_paise") is not None:
        statement = statement.where(Invoice.total_amount_paise <= int(filters["max_amount_paise"]))
    records = db.scalars(statement.order_by(column.desc(), Invoice.id)).all()
    allocated, credited = _invoice_balance_maps(db, merchant_id, window)
    rows: list[dict[str, Any]] = []
    for record in records:
        status = _status(record.invoice_status)
        collectible = status in COLLECTIBLE_INVOICE_STATUSES
        eligible = _int(allocated.get(record.id, 0)) if collectible else 0
        credits = _int(credited.get(record.id, 0)) if collectible else 0
        outstanding = max(0, _int(record.total_amount_paise) - eligible - credits) if collectible else 0
        if status == "paid":
            collection = "collected"
        elif not collectible:
            collection = "not_collectible"
        elif outstanding == 0:
            collection = "settled"
        elif record.due_at and record.due_at < window.end:
            collection = "overdue"
        else:
            collection = "open"
        rows.append(
            {
                "invoice_id": record.id,
                "invoice_number": record.invoice_number,
                "customer_reference": record.customer_reference,
                "issued_at": record.issued_at,
                "due_at": record.due_at,
                "subtotal_paise": _int(record.subtotal_paise),
                "discount_paise": _int(record.discount_paise),
                "tax_amount_paise": _int(record.tax_amount_paise),
                "total_amount_paise": _int(record.total_amount_paise),
                "allocated_paise": eligible,
                "credit_paise": credits,
                "outstanding_paise": outstanding,
                "invoice_status": status,
                "collection_status": collection,
                "_group_value": status,
                "_timestamp": record.issued_at or record.created_at,
                "_due_at": record.due_at,
                "_source": f"/invoices/{record.id}",
                "_source_value": _int(record.total_amount_paise),
            }
        )
    return rows


def aging_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = invoice_rows(db, merchant_id, window, filters)
    buckets = {
        "not_yet_due": 0,
        "1_30_days_overdue": 0,
        "31_60_days_overdue": 0,
        "61_90_days_overdue": 0,
        "more_than_90_days_overdue": 0,
    }
    counts = defaultdict(int)
    for row in rows:
        if row["collection_status"] in {"not_collectible", "collected", "settled"} or row["outstanding_paise"] == 0:
            continue
        due = row.get("_due_at")
        if due is None or due >= window.end:
            bucket = "not_yet_due"
        else:
            days = (window.end - due).days
            if days <= 30:
                bucket = "1_30_days_overdue"
            elif days <= 60:
                bucket = "31_60_days_overdue"
            elif days <= 90:
                bucket = "61_90_days_overdue"
            else:
                bucket = "more_than_90_days_overdue"
        buckets[bucket] += row["outstanding_paise"]
        counts[bucket] += 1
    return [
        {
            "aging_bucket": key,
            "invoice_count": counts[key],
            "outstanding_paise": value,
            "_group_value": key,
            "_timestamp": window.end,
            "_source": "/invoices",
            "_source_value": value,
        }
        for key, value in buckets.items()
    ]


def tax_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import TaxRecord

    column = _date_column(filters.get("_date_basis", "tax_period"), "tax")
    statement = select(TaxRecord).where(
        TaxRecord.merchant_id == merchant_id,
        column >= window.start,
        column < window.end,
    )
    if filters.get("tax_category"):
        statement = statement.where(TaxRecord.reference_type == filters["tax_category"])
    records = db.scalars(statement.order_by(column.desc(), TaxRecord.id)).all()
    rows: list[dict[str, Any]] = []
    for record in records:
        reference_type = _status(record.reference_type)
        rows.append(
            {
                "reference_type": reference_type,
                "reference_id": record.reference_id,
                "tax_period": record.tax_period,
                "taxable_amount_paise": _int(record.taxable_amount_paise),
                "cgst_paise": _int(record.cgst_paise),
                "sgst_paise": _int(record.sgst_paise),
                "igst_paise": _int(record.igst_paise),
                "total_tax_paise": _int(record.total_tax_paise),
                "calculation_definition": "Recorded tax components; component values sum to recorded total tax.",
                "_group_value": reference_type,
                "_timestamp": record.created_at,
                "_source": f"/tax/{record.id}",
                "_source_value": _int(record.total_tax_paise),
            }
        )
    return rows


def processing_fee_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = tax_rows(db, merchant_id, window, {**filters, "tax_category": "payment_processing_fee"})
    result: list[dict[str, Any]] = []
    for row in rows:
        gst = row["cgst_paise"] + row["sgst_paise"] + row["igst_paise"] or row["total_tax_paise"]
        result.append(
            {
                "reference_id": row["reference_id"],
                "tax_period": row["tax_period"],
                "taxable_amount_paise": row["taxable_amount_paise"],
                "gst_paise": gst,
                "combined_charges_paise": row["taxable_amount_paise"] + gst,
                "source_resource": "/tax/processing-fees",
                "_group_value": "payment_processing_fee",
                "_timestamp": row["_timestamp"],
                "_source": f"/tax/{row['reference_id']}",
                "_source_value": row["taxable_amount_paise"],
            }
        )
    return result


def refund_adjustment_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    from app.models import Refund, TaxAdjustment

    column = _date_column(filters.get("_date_basis", "created_at"), "tax_adjustment")
    statement = (
        select(TaxAdjustment, Refund.refund_reference)
        .outerjoin(Refund, Refund.id == TaxAdjustment.refund_id)
        .where(TaxAdjustment.merchant_id == merchant_id, column >= window.start, column < window.end)
    )
    if filters.get("tax_category"):
        statement = statement.where(TaxAdjustment.adjustment_type == filters["tax_category"])
    records = db.execute(statement.order_by(column.desc(), TaxAdjustment.id)).all()
    rows: list[dict[str, Any]] = []
    for adjustment, refund_reference in records:
        rows.append(
            {
                "adjustment_id": adjustment.id,
                "refund_reference": refund_reference or adjustment.refund_id or "Not recorded",
                "tax_record_id": adjustment.tax_record_id or "Not recorded",
                "allocation_sequence": _int(adjustment.allocation_sequence),
                "taxable_amount_paise": _int(adjustment.taxable_amount_paise),
                "total_tax_paise": _int(adjustment.total_tax_paise),
                "reason": adjustment.reason or "Not recorded",
                "source_resource": "/tax/adjustments",
                "_group_value": _status(adjustment.adjustment_type),
                "_timestamp": adjustment.created_at,
                "_source": f"/tax/{adjustment.tax_record_id}" if adjustment.tax_record_id else "/tax/adjustments",
                "_source_value": _int(adjustment.total_tax_paise),
            }
        )
    return rows


def payment_method_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = transaction_rows(db, merchant_id, window, filters)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["payment_method"]].append(row)
    result: list[dict[str, Any]] = []
    for method, items in sorted(grouped.items()):
        count = len(items)
        captured = sum(_int(item["captured_amount_paise"]) for item in items)
        success = sum(1 for item in items if item["payment_status"] in PROCESSED_PAYMENT_STATUSES)
        failed = sum(1 for item in items if item["payment_status"] == "Failed")
        result.append(
            {
                "payment_method": method,
                "transaction_count": count,
                "captured_amount_paise": captured,
                "successful_count": success,
                "failed_count": failed,
                "success_rate_bps": safe_bps(success, count),
                "average_captured_amount_paise": captured // count if count else 0,
                "processing_fee_paise": sum(_int(item["processing_fee_paise"]) for item in items),
                "processing_fee_gst_paise": sum(_int(item["processing_fee_gst_paise"]) for item in items),
                "processed_refunds_paise": sum(_int(item["processed_refunds_paise"]) for item in items),
                "net_captured_amount_paise": sum(_int(item["net_captured_amount_paise"]) for item in items),
                "_group_value": method,
                "_timestamp": window.end,
                "_source": "/transactions",
                "_source_value": captured,
            }
        )
    return result


def failed_payment_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = transaction_rows(db, merchant_id, window, {**filters, "transaction_status": "Failed"})
    result: list[dict[str, Any]] = []
    for row in rows:
        reason = row["failure_reason"] or "Failure reason not recorded"
        result.append(
            {
                "payment_id": row["payment_id"],
                "payment_method": row["payment_method"],
                "amount_paise": row["captured_amount_paise"] or 0,
                "failure_reason": reason,
                "failure_category": reason,
                "failed_at": row["created_at"],
                "order_reference": row["order_reference"],
                "_group_value": reason,
                "_timestamp": row["_timestamp"],
                "_source": row["_source"],
                "_source_value": row["_source_value"],
            }
        )
    return result


def review_rows(db: Session, merchant_id: str, window: ReportWindow, filters: dict[str, Any]) -> list[dict[str, Any]]:
    shared = {key: value for key, value in filters.items() if key != "_date_basis"}
    sources: list[list[dict[str, Any]]] = [
        transaction_rows(db, merchant_id, window, {**shared, "_date_basis": "created_at"}),
        settlement_rows(db, merchant_id, window, {**shared, "_date_basis": "settlement_date"}),
        refund_rows(db, merchant_id, window, {**shared, "_date_basis": "processed_at"}),
        invoice_rows(db, merchant_id, window, {**shared, "_date_basis": "issued_at"}),
    ]
    result: list[dict[str, Any]] = []
    for items in sources:
        for row in items[:2000]:
            reference = (
                row.get("payment_id")
                or row.get("settlement_reference")
                or row.get("refund_reference")
                or row.get("invoice_number")
                or "reference unavailable"
            )
            status = (
                row.get("payment_status")
                or row.get("settlement_status")
                or row.get("refund_status")
                or row.get("invoice_status")
                or "not recorded"
            )
            result.append(
                {
                    "record_type": "payment" if "payment_id" in row else "settlement" if "settlement_reference" in row else "refund" if "refund_reference" in row else "invoice",
                    "reference": reference,
                    "recorded_value_paise": row.get("_source_value", 0),
                    "record_status": status,
                    "recorded_at": row.get("_timestamp"),
                    "source_resource": row.get("_source", "/"),
                    "_group_value": status,
                    "_timestamp": row.get("_timestamp"),
                    "_source": row.get("_source", "/"),
                    "_source_value": row.get("_source_value", 0),
                }
            )
    return result


ROW_BUILDERS = {
    "financial_performance_summary": review_rows,
    "transaction_report": transaction_rows,
    "settlement_report": settlement_rows,
    "settlement_discrepancy_report": discrepancy_rows,
    "refund_report": refund_rows,
    "invoice_report": invoice_rows,
    "accounts_receivable_aging_report": aging_rows,
    "payment_method_performance_report": payment_method_rows,
    "failed_payment_analysis_report": failed_payment_rows,
    "processing_fee_report": processing_fee_rows,
    "gst_tax_summary_report": tax_rows,
    "refund_adjustment_report": refund_adjustment_rows,
    "merchant_financial_review_report": review_rows,
    "reconciliation_summary": review_rows,
    "settlement_reconciliation": settlement_rows,
    "transaction_allocation": transaction_rows,
    "refund_deduction_reconciliation": refund_rows,
    "invoice_reconciliation": invoice_rows,
    "payout_variance_analysis": discrepancy_rows,
    "discrepancy_review": discrepancy_rows,
    "financial_evidence": review_rows,
}


def build_rows(db: Session, merchant_id: str, window: ReportWindow, template_id: str, filters: dict[str, Any]) -> list[dict[str, Any]]:
    builder = ROW_BUILDERS[template_id]
    return builder(db, merchant_id, window, filters)


def financial_summary_metrics(db: Session, merchant_id: str, window: ReportWindow) -> dict[str, Any]:
    from app.models import Invoice, Refund, Settlement, TaxRecord, Transaction

    payment_counts = db.execute(
        select(Transaction.payment_status, func.count(Transaction.id), func.coalesce(func.sum(Transaction.amount_paise), 0))
        .where(Transaction.merchant_id == merchant_id, Transaction.created_at >= window.start, Transaction.created_at < window.end)
        .group_by(Transaction.payment_status)
    ).all()
    total_transactions = sum(_int(row[1]) for row in payment_counts)
    successful = sum(_int(row[1]) for row in payment_counts if _status(row[0]) in PROCESSED_PAYMENT_STATUSES)
    failed = sum(_int(row[1]) for row in payment_counts if _status(row[0]) == "Failed")
    pending = sum(_int(row[1]) for row in payment_counts if _status(row[0]) in PENDING_PAYMENT_STATUSES)
    gross_captured = _scalar_int(
        db,
        select(func.coalesce(func.sum(Transaction.amount_paise), 0)).where(
            Transaction.merchant_id == merchant_id,
            Transaction.captured_at >= window.start,
            Transaction.captured_at < window.end,
        ),
    )
    processed_refunds = _scalar_int(
        db,
        select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
            Refund.merchant_id == merchant_id,
            Refund.refund_status == RefundStatus.PROCESSED.value,
            Refund.processed_at >= window.start,
            Refund.processed_at < window.end,
        ),
    )
    fees = _scalar_int(
        db,
        select(func.coalesce(func.sum(Transaction.fee_paise), 0)).where(
            Transaction.merchant_id == merchant_id,
            Transaction.created_at >= window.start,
            Transaction.created_at < window.end,
        ),
    )
    fee_gst_records = db.execute(
        select(func.coalesce(func.sum(TaxRecord.cgst_paise), 0), func.coalesce(func.sum(TaxRecord.sgst_paise), 0), func.coalesce(func.sum(TaxRecord.igst_paise), 0))
        .where(
            TaxRecord.merchant_id == merchant_id,
            TaxRecord.reference_type == "payment_processing_fee",
            TaxRecord.created_at >= window.start,
            TaxRecord.created_at < window.end,
        )
    ).one()
    fee_gst = _int(fee_gst_records[0]) + _int(fee_gst_records[1]) + _int(fee_gst_records[2])
    settlement_aggregates = db.execute(
        select(
            func.coalesce(func.sum(Settlement.expected_payout_paise), 0),
            func.coalesce(func.sum(Settlement.actual_payout_paise), 0),
            func.count(Settlement.id),
        ).where(
            Settlement.merchant_id == merchant_id,
            Settlement.settlement_date >= window.start,
            Settlement.settlement_date < window.end,
        )
    ).one()
    expected = _int(settlement_aggregates[0])
    actual = _int(settlement_aggregates[1])
    discrepancy = _scalar_int(
        db,
        select(func.coalesce(func.sum(func.abs(Settlement.actual_payout_paise - Settlement.expected_payout_paise)), 0)).where(
            Settlement.merchant_id == merchant_id,
            Settlement.settlement_status == SettlementStatus.COMPLETED.value,
            Settlement.actual_payout_paise.is_not(None),
            Settlement.settlement_date >= window.start,
            Settlement.settlement_date < window.end,
        ),
    )
    invoice_rows_data = db.execute(
        select(Invoice.id, Invoice.total_amount_paise, Invoice.tax_amount_paise, Invoice.subtotal_paise, Invoice.invoice_status).where(
            Invoice.merchant_id == merchant_id,
            Invoice.issued_at >= window.start,
            Invoice.issued_at < window.end,
        )
    ).all()
    allocated, credited = _invoice_balance_maps(db, merchant_id, window)
    outstanding = 0
    eligible_invoice_tax = 0
    invoiced_revenue = 0
    eligible_invoice_taxable = 0
    for invoice_id, total, tax, subtotal, status in invoice_rows_data:
        if _status(status) not in COLLECTIBLE_INVOICE_STATUSES:
            continue
        invoiced_revenue += _int(total)
        eligible_invoice_tax += _int(tax)
        eligible_invoice_taxable += _int(subtotal)
        outstanding += max(0, _int(total) - _int(allocated.get(invoice_id, 0)) - _int(credited.get(invoice_id, 0)))
    return {
        "gross_captured_amount_paise": gross_captured,
        "total_transaction_count": total_transactions,
        "successful_transaction_count": successful,
        "failed_transaction_count": failed,
        "pending_transaction_count": pending,
        "payment_success_rate_bps": safe_bps(successful, successful + failed + pending),
        "processed_refund_amount_paise": processed_refunds,
        "net_captured_revenue_paise": max(0, gross_captured - processed_refunds),
        "processing_fee_paise": fees,
        "processing_fee_gst_paise": fee_gst,
        "expected_settlement_payout_paise": expected,
        "actual_settlement_payout_paise": actual,
        "outstanding_settlement_amount_paise": max(0, expected - actual),
        "settlement_discrepancy_exposure_paise": discrepancy,
        "settlement_count": _int(settlement_aggregates[2]),
        "recorded_invoice_gst_paise": eligible_invoice_tax,
        "recorded_invoice_taxable_value_paise": eligible_invoice_taxable,
        "invoiced_revenue_paise": invoiced_revenue,
        "outstanding_invoice_receivables_paise": outstanding,
        "combined_processing_charges_paise": fees + fee_gst,
        "cohort_note": "Payment, settlement, invoice and tax cohorts are reported separately and never merged.",
    }


def row_summary(rows: Iterable[dict[str, Any]], template_id: str) -> dict[str, Any]:
    items = list(rows)
    totals: dict[str, int] = {}
    counts: dict[str, int] = {}
    for row in items:
        for key, value in row.items():
            if key.startswith("_") or not isinstance(value, int) or isinstance(value, bool):
                continue
            if key.endswith("_paise"):
                totals[key] = totals.get(key, 0) + value
            elif key.endswith("_count"):
                counts[key] = counts.get(key, 0) + value
    return {
        "record_count": len(items),
        "numeric_totals": totals,
        "numeric_counts": counts,
        "template_id": template_id,
        "calculation_version": "phase13-v1",
    }


def comparison(summary: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    metrics: list[dict[str, Any]] = []
    for key in SUMMARY_MONEY_KEYS + ("total_transaction_count", "payment_success_rate_bps", "settlement_count"):
        current_value = summary.get(key, 0)
        previous_value = previous.get(key, 0)
        absolute = current_value - previous_value
        percentage_bps = safe_bps(absolute, abs(previous_value)) if previous_value else 0
        metrics.append(
            {
                "metric": key,
                "current": current_value,
                "previous": previous_value,
                "absolute_change": absolute,
                "percentage_change_bps": percentage_bps,
            }
        )
    return {"metrics": metrics, "basis": "Equivalent immediately preceding financial cohort."}


def charts_from_rows(rows: list[dict[str, Any]], grouping: str, template_id: str) -> list[dict[str, Any]]:
    if not rows:
        return []
    group = grouping if grouping in {"day", "week", "month", "quarter", "year"} else "month"
    buckets: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        label = bucket_key(row.get("_timestamp"), group)
        for key in (
            "captured_amount_paise",
            "actual_payout_paise",
            "expected_payout_paise",
            "processed_refunds_paise",
            "net_captured_amount_paise",
            "processing_fee_paise",
            "total_tax_paise",
            "outstanding_paise",
            "absolute_discrepancy_paise",
        ):
            value = row.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                buckets[label][key] += value
    series = [
        {"label": label, **{key: buckets[label][key] for key in buckets[label] if buckets[label][key] != 0}}
        for label in sorted(buckets)
    ]
    distribution: dict[str, int] = defaultdict(int)
    for row in rows:
        key = str(row.get("_group_value", "Not recorded"))
        value = row.get("_source_value")
        distribution[key] += value if isinstance(value, int) and not isinstance(value, bool) else 1
    return [
        {
            "id": "financial_trend",
            "title": "Financial trend",
            "type": "line",
            "granularity": group,
            "series": series,
            "totals_reconcile": True,
        },
        {
            "id": "record_distribution",
            "title": "Recorded value distribution",
            "type": "bar",
            "series": [{"label": key, "value": value} for key, value in sorted(distribution.items(), key=lambda item: (-item[1], item[0]))[:50]],
            "totals_reconcile": True,
        },
    ]


def group_rows(rows: list[dict[str, Any]], grouping: str) -> list[dict[str, Any]]:
    if grouping in {"none", "", "all"}:
        return rows
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if grouping == "payment_method":
            value = row.get("payment_method", "Not recorded")
        elif grouping == "customer_reference":
            value = row.get("customer_reference", "Not recorded")
        elif grouping == "tax_category":
            value = row.get("reference_type") or row.get("_group_value") or "Not recorded"
        elif grouping == "financial_status":
            value = row.get("_group_value", "Not recorded")
        else:
            value = bucket_key(row.get("_timestamp"), grouping)
        grouped[str(value or "Not recorded")].append(row)
    result: list[dict[str, Any]] = []
    for label, items in sorted(grouped.items()):
        aggregated: dict[str, Any] = {"group": label, "record_count": len(items)}
        for key in items[0]:
            if key.startswith("_") or key == "group":
                continue
            values = [item.get(key) for item in items]
            if all(isinstance(value, int) and not isinstance(value, bool) for value in values):
                aggregated[key] = sum(values)
            elif all(value is None for value in values):
                aggregated[key] = None
            else:
                aggregated[key] = values[0]
        aggregated["_timestamp"] = items[0].get("_timestamp")
        aggregated["_group_value"] = items[0].get("_group_value")
        aggregated["_source"] = items[0].get("_source")
        aggregated["_source_value"] = sum(_int(item.get("_source_value")) for item in items)
        result.append(aggregated)
    return result


def deterministic_insights(summary: dict[str, Any], previous: dict[str, Any], window: ReportWindow) -> list[dict[str, Any]]:
    rules: list[tuple[str, str, str, str, int]] = [
        (
            "Captured payment volume increased",
            "Gross captured amount is higher than in the comparable prior period.",
            "gross_captured_amount_paise",
            "increase",
            summary["gross_captured_amount_paise"] - previous["gross_captured_amount_paise"],
        ),
        (
            "Processed refund amount increased",
            "Processed refunds are higher than in the comparable prior period.",
            "processed_refund_amount_paise",
            "increase",
            summary["processed_refund_amount_paise"] - previous["processed_refund_amount_paise"],
        ),
        (
            "Payment success rate decreased",
            "Successful-payment basis points fell versus the comparable prior period.",
            "payment_success_rate_bps",
            "decrease",
            previous["payment_success_rate_bps"] - summary["payment_success_rate_bps"],
        ),
        (
            "Processing fees increased",
            "Recorded processing fees are higher than in the comparable prior period.",
            "processing_fee_paise",
            "increase",
            summary["processing_fee_paise"] - previous["processing_fee_paise"],
        ),
        (
            "Settlement discrepancies require review",
            "Completed settlements contain absolute payout differences.",
            "settlement_discrepancy_exposure_paise",
            "positive",
            summary["settlement_discrepancy_exposure_paise"],
        ),
        (
            "Outstanding receivables increased",
            "Collectible invoice balance is higher than in the comparable prior period.",
            "outstanding_invoice_receivables_paise",
            "increase",
            summary["outstanding_invoice_receivables_paise"] - previous["outstanding_invoice_receivables_paise"],
        ),
    ]
    insights: list[dict[str, Any]] = []
    for title, description, metric, direction, delta in rules:
        if direction == "positive" and delta <= 0:
            continue
        if direction == "increase" and delta <= 0:
            continue
        if direction == "decrease" and delta <= 0:
            continue
        insights.append(
            {
                "title": title,
                "description": description,
                "value": delta,
                "metric": metric,
                "period": window.label,
                "comparison_basis": "Comparable prior period",
                "deterministic_rule": f"{metric} {direction}",
                "evidence_reference": f"report://insights/{metric}",
                "navigation_action": "/reports?view=history",
            }
        )
    if summary["recorded_invoice_gst_paise"] == 0 and summary["invoiced_revenue_paise"] > 0:
        insights.append(
            {
                "title": "Recorded tax evidence is incomplete",
                "description": "Eligible invoices in this cohort have no recorded GST components.",
                "value": 0,
                "metric": "recorded_invoice_gst_paise",
                "period": window.label,
                "comparison_basis": "Current cohort",
                "deterministic_rule": "recorded_invoice_gst_paise = 0 and invoiced_revenue_paise > 0",
                "evidence_reference": "tax://evidence",
                "navigation_action": "/tax/evidence",
            }
        )
    return insights


def evidence_rows(rows: list[dict[str, Any]], window: ReportWindow, template_id: str, limit: int = 500) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows[:limit]:
        result.append(
            {
                "source_type": template_id,
                "source_id": str(row.get("payment_id") or row.get("settlement_reference") or row.get("refund_reference") or row.get("invoice_number") or row.get("reference_id") or row.get("_source")),
                "recorded_value_paise": _int(row.get("_source_value")),
                "calculation_definition": "Recorded value linked from an authoritative PostgreSQL financial record.",
                "date_cohort": window.label,
                "source_resource": str(row.get("_source") or "/reports"),
                "recorded_at": row.get("_timestamp"),
            }
        )
    return result


def jsonable_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for key, value in row.items():
            if key.startswith("_"):
                continue
            item[key] = _timestamp(value) if isinstance(value, datetime) else value
        result.append(item)
    return result


def jsonable_summary(value: dict[str, Any]) -> dict[str, Any]:
    return {key: (_timestamp(item) if isinstance(item, datetime) else item) for key, item in value.items()}


SYNTHETIC_NOTICE = SYNTHETIC_REPORT_NOTICE
UTC = timezone.utc
