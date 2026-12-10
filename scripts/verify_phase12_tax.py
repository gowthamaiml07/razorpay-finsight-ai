from __future__ import annotations

import json
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import sqlalchemy as sa
from sqlalchemy import func, select

from app.core.enums import InvoiceStatus, RefundStatus, TaxReferenceType
from app.db.session import SessionLocal
from app.models import (
    Invoice,
    InvoiceCreditAdjustment,
    Refund,
    Settlement,
    TaxAdjustment,
    TaxRecord,
    Transaction,
)

BACKEND = "http://localhost:8010"
TAX = "/api/v1/tax/intelligence"
MERCHANT_ID = "merchant_finsight_demo"


def api(path: str):
    with urllib.request.urlopen(f"{BACKEND}{path}", timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def ist_parts(value: datetime) -> tuple[int, int]:
    local = value.astimezone(ZoneInfo("Asia/Kolkata"))
    return local.month, local.day


def check(results: list[dict[str, object]], label: str, actual, expected) -> None:
    passed = actual == expected
    results.append({"name": label, "passed": passed, "actual": actual, "expected": expected})
    if not passed:
        raise AssertionError(f"{label}: expected {expected}, got {actual}")
    print(f"PASS {label}: {actual}")


def period_sql_filter(column, cohort):
    return sa.and_(column >= parse(cohort["start"]), column < parse(cohort["end"]))


def tax_period_sql_filter(cohort):
    def label(value: datetime) -> str:
        local = value.astimezone()
        return f"{local.year:04d}-{local.month:02d}"

    return sa.and_(
        TaxRecord.tax_period >= label(parse(cohort["start"])),
        TaxRecord.tax_period < label(parse(cohort["end"])),
    )


def main() -> int:
    results: list[dict[str, object]] = []
    query = urlencode({"range": "365d", "date_basis": "created_at", "granularity": "month", "page_size": "200"})
    summary = api(f"{TAX}/summary?{query}")
    breakdown = api(f"{TAX}/breakdown?{query}")
    explorer = api(f"{TAX}/explorer?{query}")

    db = SessionLocal()
    try:
        rows = db.scalars(
            select(TaxRecord).where(
                TaxRecord.merchant_id == MERCHANT_ID,
                TaxRecord.created_at >= parse(summary["cohort"]["start"]),
                TaxRecord.created_at < parse(summary["cohort"]["end"]),
            )
        ).all()
        record_ids = [row.id for row in rows]
        legacy_metrics = {
            "record_count": len(rows),
            "taxable_amount_paise": sum(int(row.taxable_amount_paise) for row in rows),
            "cgst_paise": sum(int(row.cgst_paise) for row in rows),
            "sgst_paise": sum(int(row.sgst_paise) for row in rows),
            "igst_paise": sum(int(row.igst_paise) for row in rows),
            "total_tax_paise": sum(int(row.total_tax_paise) for row in rows),
        }
        for key, value in legacy_metrics.items():
            check(results, f"legacy SQL vs API summary {key}", summary["metrics"][key], value)
        check(results, "legacy SQL vs API explorer total", explorer["total"], legacy_metrics["record_count"])
        check(results, "legacy SQL vs API breakdown total", breakdown["components"]["total_tax_paise"], legacy_metrics["total_tax_paise"])

        adjustments = db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == MERCHANT_ID,
                TaxAdjustment.tax_record_id.in_(record_ids),
            )
        ).all()
        signed_total = sum(int(item.total_tax_paise) for item in adjustments)
        check(results, "signed adjustments are non-positive", all(int(item.total_tax_paise) <= 0 for item in adjustments), True)
        check(results, "legacy SQL vs API adjusted tax", breakdown["components"]["adjusted_tax_paise"], legacy_metrics["total_tax_paise"] + signed_total)

        fee_query = urlencode({"range": "365d", "date_basis": "captured_at", "page_size": "200"})
        fee_api = api(f"{TAX}/processing-fees?{fee_query}")
        fee_sql = db.execute(
            select(
                func.count(TaxRecord.id),
                func.coalesce(func.sum(TaxRecord.taxable_amount_paise), 0),
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0),
            )
            .select_from(
                TaxRecord.__table__.join(
                    Transaction.__table__,
                    sa.and_(
                        Transaction.id == TaxRecord.reference_id,
                        Transaction.merchant_id == TaxRecord.merchant_id,
                    ),
                )
            )
            .where(
                TaxRecord.merchant_id == MERCHANT_ID,
                TaxRecord.reference_type == TaxReferenceType.PAYMENT_PROCESSING_FEE,
                period_sql_filter(func.coalesce(Transaction.captured_at, Transaction.created_at), fee_api["cohort"]),
            )
        ).one()
        check(results, "processing fee record count", fee_api["metrics"]["record_count"], int(fee_sql[0]))
        check(results, "processing fee total", fee_api["metrics"]["fee_paise"], int(fee_sql[1]))
        check(results, "processing fee GST total", fee_api["metrics"]["gst_paise"], int(fee_sql[2]))

        invoice_query = urlencode({"range": "365d", "date_basis": "issued_at", "page_size": "200"})
        invoice_api = api(f"{TAX}/invoice-gst?{invoice_query}")
        invoice_sql = db.execute(
            select(
                func.count(Invoice.id),
                func.coalesce(func.sum(Invoice.subtotal_paise - Invoice.discount_paise), 0),
                func.coalesce(func.sum(Invoice.tax_amount_paise), 0),
            ).where(
                Invoice.merchant_id == MERCHANT_ID,
                Invoice.invoice_status.in_([InvoiceStatus.SENT, InvoiceStatus.PAID, InvoiceStatus.OVERDUE]),
                period_sql_filter(Invoice.issued_at, invoice_api["cohort"]),
            )
        ).one()
        check(results, "eligible invoice count", invoice_api["metrics"]["eligible_invoice_count"], int(invoice_sql[0]))
        check(results, "invoice taxable value", invoice_api["metrics"]["taxable_value_paise"], int(invoice_sql[1]))
        check(results, "invoice GST total", invoice_api["metrics"]["recorded_gst_paise"], int(invoice_sql[2]))

        component_query = urlencode({"range": "365d", "date_basis": "tax_period", "page_size": "200"})
        component_api = api(f"{TAX}/gst-components?{component_query}")
        component_sql = db.execute(
            select(
                func.coalesce(func.sum(TaxRecord.cgst_paise), 0),
                func.coalesce(func.sum(TaxRecord.sgst_paise), 0),
                func.coalesce(func.sum(TaxRecord.igst_paise), 0),
                func.coalesce(func.sum(TaxRecord.total_tax_paise), 0),
            ).where(
                TaxRecord.merchant_id == MERCHANT_ID,
                tax_period_sql_filter(component_api["cohort"]),
            )
        ).one()
        for key, value in {
            "cgst_paise": int(component_sql[0]),
            "sgst_paise": int(component_sql[1]),
            "igst_paise": int(component_sql[2]),
            "total_tax_paise": int(component_sql[3]),
        }.items():
            check(results, f"component SQL vs API {key}", component_api["metrics"][key], value)

        settlement_query = urlencode({"range": "365d", "date_basis": "settlement_date", "page_size": "200"})
        settlement_api = api(f"{TAX}/settlement-deductions?{settlement_query}")
        settlement_sql = db.execute(
            select(
                func.count(Settlement.id),
                func.coalesce(func.sum(Settlement.gst_amount_paise), 0),
            ).where(
                Settlement.merchant_id == MERCHANT_ID,
                period_sql_filter(Settlement.settlement_date, settlement_api["cohort"]),
            )
        ).one()
        check(results, "settlement count", settlement_api["metrics"]["settlement_count"], int(settlement_sql[0]))
        check(results, "settlement GST header total", settlement_api["metrics"]["gst_paise"], int(settlement_sql[1]))
        check(results, "settlement header not double counted", settlement_api["metrics"]["gst_paise"] >= settlement_api["metrics"]["declared_item_gst_paise"], True)

        refund_query = urlencode({"range": "365d", "date_basis": "processed_at", "page_size": "200"})
        refund_api = api(f"{TAX}/refund-adjustments?{refund_query}")
        refund_sql = db.scalar(
            select(func.coalesce(func.sum(TaxAdjustment.total_tax_paise), 0)).where(
                TaxAdjustment.merchant_id == MERCHANT_ID,
                TaxAdjustment.refund_id.in_(
                    select(Refund.id).where(
                        Refund.merchant_id == MERCHANT_ID,
                        Refund.refund_status == RefundStatus.PROCESSED,
                        period_sql_filter(Refund.processed_at, refund_api["cohort"]),
                    )
                ),
            )
        )
        check(results, "refund signed adjustment total", refund_api["metrics"]["signed_total_paise"], int(refund_sql or 0))
        check(results, "refund signed adjustments are non-positive", refund_api["metrics"]["signed_total_paise"] <= 0, True)
        allocation_rows = db.execute(
            select(TaxAdjustment.refund_id, TaxAdjustment.tax_record_id, TaxAdjustment.allocation_sequence).where(
                TaxAdjustment.merchant_id == MERCHANT_ID,
                TaxAdjustment.refund_id.in_(
                    select(Refund.id).where(
                        Refund.merchant_id == MERCHANT_ID,
                        Refund.refund_status == RefundStatus.PROCESSED,
                        period_sql_filter(Refund.processed_at, refund_api["cohort"]),
                    )
                ),
            )
        ).all()
        keys = [(str(row[0]), str(row[1]), int(row[2])) for row in allocation_rows]
        check(results, "refund allocation keys unique", len(keys), len(set(keys)))

        credit_query = urlencode({"range": "365d", "date_basis": "created_at", "page_size": "200"})
        credit_api = api(f"{TAX}/credit-adjustments?{credit_query}")
        credit_sql = db.execute(
            select(func.count(InvoiceCreditAdjustment.id), func.coalesce(func.sum(InvoiceCreditAdjustment.amount_paise), 0)).where(
                InvoiceCreditAdjustment.merchant_id == MERCHANT_ID,
                period_sql_filter(InvoiceCreditAdjustment.created_at, credit_api["cohort"]),
            )
        ).one()
        check(results, "credit adjustment count", credit_api["metrics"]["adjustment_count"], int(credit_sql[0]))
        check(results, "credit adjustment total", credit_api["metrics"]["credit_amount_paise"], int(credit_sql[1]))
        check(results, "credit tax effect not inferred", credit_api["metrics"]["tax_effect_inferred"], False)

        fy_api = api(f"{TAX}/gst-components?financial_year=2025-26&date_basis=tax_period")
        fy_start = parse(fy_api["cohort"]["start"])
        fy_end = parse(fy_api["cohort"]["end"])
        check(results, "FY start is April 1 IST", ist_parts(fy_start), (4, 1))
        check(results, "FY end is next April 1 IST", ist_parts(fy_end), (4, 1))
        q4_api = api(f"{TAX}/gst-components?financial_year=2025-26&quarter=Q4&date_basis=tax_period")
        q4_start = parse(q4_api["cohort"]["start"])
        q4_end = parse(q4_api["cohort"]["end"])
        check(results, "Q4 start is January 1 IST", ist_parts(q4_start), (1, 1))
        check(results, "Q4 end is April 1 IST", ist_parts(q4_end), (4, 1))

        reconciliation_api = api(f"{TAX}/reconciliation-v2?{query}")
        allowed_statuses = {"matched", "difference_detected", "missing_evidence", "not_applicable", "requires_review"}
        check(results, "reconciliation uses exact statuses", all(row["status"] in allowed_statuses for row in reconciliation_api["items"]), True)
        quality_api = api(f"{TAX}/data-quality?{query}")
        allowed_quality = {"informational", "data_inconsistency", "missing_evidence", "review_required", "satisfied", "not_applicable"}
        check(results, "data quality uses exact statuses", all(row["status"] in allowed_quality for row in quality_api["items"]), True)
        check(results, "readiness is integer bps", isinstance(quality_api["metrics"]["readiness_bps"], int), True)
    finally:
        db.close()

    output = ROOT / "data/manifests/phase12_tax_verification.json"
    output.write_text(json.dumps({"validation_passed": True, "checks": results}, indent=2), encoding="utf-8")
    print(f"PASS Phase 12 tax SQL-versus-API verification: {len(results)} checks")
    print(f"report={output.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
