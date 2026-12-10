from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

import sqlalchemy as sa
from sqlalchemy import func, select

from app.core.enums import DataSource
from app.db.session import SessionLocal
from app.models import (
    Alert,
    DatasetAnomalyScenario,
    Document,
    DocumentChunk,
    Invoice,
    InvoiceItem,
    Merchant,
    Refund,
    ReconciliationItem,
    ReconciliationRun,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxRecord,
    Transaction,
)
from app.services.data_generation.config import CLOUD_RUN_KEY, CLOUD_SPECS, MERCHANT_SPECS, RUN_KEY

MINIMUMS = {
    "merchants": 5,
    "transactions": 25_000,
    "settlements": 500,
    "refunds": 1_500,
    "invoices": 2_000,
    "settlement_adjustments": 150,
    "anomalies": 100,
    "alerts": 150,
    "documents": 50,
}


def add_check(checks: list[dict[str, Any]], name: str, passed: bool, details: Any) -> None:
    checks.append({"name": name, "passed": bool(passed), "details": details})


def scalar(db: Any, statement: Any) -> int:
    return int(db.scalar(statement) or 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the synthetic FinSight dataset.")
    parser.add_argument("--run-key", default=RUN_KEY)
    parser.add_argument("--output", default="data/manifests/validation_report.json")
    args = parser.parse_args()
    cloud = args.run_key == CLOUD_RUN_KEY
    specs = CLOUD_SPECS if cloud else MERCHANT_SPECS
    spec = specs[0]
    minimums = {
        "merchants": 1, "transactions": spec.transaction_count, "settlements": 150,
        "refunds": spec.refund_count, "invoices": spec.invoice_count,
        "settlement_adjustments": spec.adjustment_count, "anomalies": spec.anomaly_count,
        "alerts": spec.alert_count, "documents": spec.document_count,
    } if cloud else MINIMUMS

    db = SessionLocal()
    checks: list[dict[str, Any]] = []
    try:
        counts = {
            "merchants": scalar(db, select(func.count()).select_from(Merchant)),
            "transactions": scalar(db, select(func.count()).select_from(Transaction)),
            "settlements": scalar(db, select(func.count()).select_from(Settlement)),
            "settlement_items": scalar(db, select(func.count()).select_from(SettlementItem)),
            "settlement_adjustments": scalar(db, select(func.count()).select_from(SettlementAdjustment)),
            "refunds": scalar(db, select(func.count()).select_from(Refund)),
            "invoices": scalar(db, select(func.count()).select_from(Invoice)),
            "invoice_items": scalar(db, select(func.count()).select_from(InvoiceItem)),
            "tax_records": scalar(db, select(func.count()).select_from(TaxRecord)),
            "alerts": scalar(db, select(func.count()).select_from(Alert)),
            "documents": scalar(db, select(func.count()).select_from(Document)),
            "document_chunks": scalar(db, select(func.count()).select_from(DocumentChunk)),
            "anomalies": scalar(db, select(func.count()).select_from(DatasetAnomalyScenario)),
        }

        for name, minimum in minimums.items():
            add_check(checks, f"minimum:{name}", counts[name] >= minimum, {"actual": counts[name], "minimum": minimum})

        per_merchant: dict[str, dict[str, int]] = {}
        for spec in specs:
            per_merchant[spec.id] = {
                "transactions": scalar(
                    db,
                    select(func.count()).select_from(Transaction).where(Transaction.merchant_id == spec.id),
                ),
                "settlements": scalar(
                    db,
                    select(func.count()).select_from(Settlement).where(Settlement.merchant_id == spec.id),
                ),
                "refunds": scalar(db, select(func.count()).select_from(Refund).where(Refund.merchant_id == spec.id)),
                "invoices": scalar(db, select(func.count()).select_from(Invoice).where(Invoice.merchant_id == spec.id)),
                "alerts": scalar(db, select(func.count()).select_from(Alert).where(Alert.merchant_id == spec.id)),
                "documents": scalar(db, select(func.count()).select_from(Document).where(Document.merchant_id == spec.id)),
                "anomalies": scalar(
                    db,
                    select(func.count())
                    .select_from(DatasetAnomalyScenario)
                    .where(DatasetAnomalyScenario.merchant_id == spec.id),
                ),
            }
        add_check(
            checks,
            "merchant:distribution",
            counts["merchants"] == len(specs) and all(data["transactions"] >= 1000 and data["anomalies"] >= 1 for data in per_merchant.values()),
            per_merchant,
        )

        span = db.execute(
            select(func.min(Transaction.created_at), func.max(Transaction.created_at)).where(
                Transaction.id.like("gen-%")
            )
        ).one()
        span_days = (span[1] - span[0]).days if span[0] and span[1] else 0
        add_check(checks, "history:12_months", span_days >= 360, {"span_days": span_days})

        settlement_mismatch = scalar(
            db,
            select(func.count()).select_from(Settlement).where(
                Settlement.expected_payout_paise
                != Settlement.gross_amount_paise
                - Settlement.refund_amount_paise
                - Settlement.fee_amount_paise
                - Settlement.gst_amount_paise
                + Settlement.adjustment_amount_paise
            ),
        )
        add_check(checks, "financial:settlement_equation", settlement_mismatch == 0, {"mismatches": settlement_mismatch})

        item_net_mismatch = scalar(
            db,
            select(func.count()).select_from(SettlementItem).where(
                SettlementItem.net_amount_paise
                != SettlementItem.amount_paise
                - SettlementItem.fee_paise
                - SettlementItem.gst_paise
                - SettlementItem.refund_paise
            ),
        )
        add_check(checks, "financial:settlement_item_net", item_net_mismatch == 0, {"mismatches": item_net_mismatch})

        invoice_total_mismatch = scalar(
            db,
            select(func.count()).select_from(Invoice).where(
                Invoice.total_amount_paise != Invoice.subtotal_paise + Invoice.tax_amount_paise
            ),
        )
        add_check(checks, "financial:invoice_total", invoice_total_mismatch == 0, {"mismatches": invoice_total_mismatch})

        invoice_item_mismatch = scalar(
            db,
            select(func.count()).select_from(InvoiceItem).where(
                InvoiceItem.total_amount_paise
                != InvoiceItem.quantity * InvoiceItem.unit_price_paise
                - func.coalesce(InvoiceItem.discount_paise, 0)
                + InvoiceItem.tax_amount_paise
            ),
        )
        add_check(checks, "financial:invoice_item_total", invoice_item_mismatch == 0, {"mismatches": invoice_item_mismatch})

        tax_mismatch = scalar(
            db,
            select(func.count()).select_from(TaxRecord).where(
                TaxRecord.total_tax_paise != TaxRecord.cgst_paise + TaxRecord.sgst_paise + TaxRecord.igst_paise
            ),
        )
        add_check(checks, "financial:tax_components", tax_mismatch == 0, {"mismatches": tax_mismatch})

        excess_refunds = scalar(
            db,
            select(func.count())
            .select_from(Refund)
            .join(
                Transaction,
                sa.and_(Refund.transaction_id == Transaction.id, Refund.merchant_id == Transaction.merchant_id),
            )
            .where(Refund.amount_paise > Transaction.amount_paise),
        )
        add_check(checks, "financial:refund_bounds", excess_refunds == 0, {"violations": excess_refunds})

        item_sums = (
            select(
                SettlementItem.settlement_id.label("settlement_id"),
                func.sum(SettlementItem.amount_paise).label("gross"),
                func.sum(SettlementItem.fee_paise).label("fees"),
                func.sum(SettlementItem.gst_paise).label("gst"),
                func.sum(SettlementItem.refund_paise).label("refunds"),
                func.sum(SettlementItem.net_amount_paise).label("net"),
            )
            .group_by(SettlementItem.settlement_id)
            .subquery()
        )
        settlement_sum_mismatch = scalar(
            db,
            select(func.count())
            .select_from(Settlement)
            .join(item_sums, Settlement.id == item_sums.c.settlement_id)
            .where(
                (Settlement.gross_amount_paise != item_sums.c.gross)
                | (Settlement.fee_amount_paise != item_sums.c.fees)
                | (Settlement.gst_amount_paise != item_sums.c.gst)
                | (Settlement.refund_amount_paise != item_sums.c.refunds)
            ),
        )
        add_check(checks, "financial:settlement_item_sums", settlement_sum_mismatch == 0, {"mismatches": settlement_sum_mismatch})

        recon_run_mismatch = scalar(
            db,
            select(func.count()).select_from(ReconciliationRun).where(
                ReconciliationRun.difference_paise
                != ReconciliationRun.actual_amount_paise - ReconciliationRun.expected_amount_paise
            ),
        )
        recon_item_mismatch = scalar(
            db,
            select(func.count()).select_from(ReconciliationItem).where(
                ReconciliationItem.difference_paise
                != ReconciliationItem.actual_amount_paise - ReconciliationItem.expected_amount_paise
            ),
        )
        add_check(
            checks,
            "financial:reconciliation_differences",
            recon_run_mismatch == 0 and recon_item_mismatch == 0,
            {"run_mismatches": recon_run_mismatch, "item_mismatches": recon_item_mismatch},
        )

        wrong_source = 0
        for model in (Transaction, Refund, Settlement, Invoice):
            wrong_source += scalar(
                db,
                select(func.count())
                .select_from(model)
                .where(model.id.like("gen-%"), model.data_source != DataSource.SYNTHETIC),
            )
        add_check(checks, "labeling:synthetic_source", wrong_source == 0, {"violations": wrong_source})

        anomaly_count = scalar(
            db,
            select(func.count())
            .select_from(DatasetAnomalyScenario)
            .where(DatasetAnomalyScenario.run_key == args.run_key),
        )
        anomaly_distinct_merchants = scalar(
            db,
            select(func.count(func.distinct(DatasetAnomalyScenario.merchant_id))).select_from(DatasetAnomalyScenario),
        )
        add_check(
            checks,
            "anomalies:ground_truth",
            anomaly_count >= minimums["anomalies"] and anomaly_distinct_merchants >= len(specs),
            {"count": anomaly_count, "merchants": anomaly_distinct_merchants},
        )

        missing_files: list[str] = []
        checksum_mismatches: list[str] = []
        for document in db.scalars(select(Document).where(Document.storage_path.like("storage/synthetic/%"))).all():
            path = ROOT / str(document.storage_path)
            if not path.is_file():
                missing_files.append(document.storage_path)
                continue
            if hashlib.sha256(path.read_bytes()).hexdigest() != document.checksum:
                checksum_mismatches.append(document.storage_path)
        add_check(
            checks,
            "documents:checksums",
            not missing_files and not checksum_mismatches,
            {"missing": missing_files[:10], "checksum_mismatches": checksum_mismatches[:10]},
        )

        orphan_counts = 0
        for model in (
            Transaction,
            Refund,
            Settlement,
            SettlementItem,
            SettlementAdjustment,
            Invoice,
            InvoiceItem,
            TaxRecord,
            Alert,
            Document,
            DatasetAnomalyScenario,
        ):
            orphan_counts += scalar(
                db,
                select(func.count())
                .select_from(model)
                .where(~model.merchant_id.in_(select(Merchant.id))),
            )
        add_check(checks, "isolation:merchant_fk", orphan_counts == 0, {"orphans": orphan_counts})
    finally:
        db.close()

    passed = all(check["passed"] for check in checks)
    report = {
        "run_key": args.run_key,
        "passed": passed,
        "counts": counts,
        "per_merchant": per_merchant,
        "checks": checks,
    }
    output_path = ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"validation_passed={'true' if passed else 'false'}")
    print(f"report={output_path.relative_to(ROOT).as_posix()}")
    for check in checks:
        print(f"{'PASS' if check['passed'] else 'FAIL'} {check['name']}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
