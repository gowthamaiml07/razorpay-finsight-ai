from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.enums import (
    AdjustmentType,
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    DocumentProcessingStatus,
    DocumentType,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    ReconciliationRunStatus,
    ReconciliationStatus,
    RefundStatus,
    ReportStatus,
    ReportType,
    SettlementStatus,
    SimulationStateStatus,
    TaxReferenceType,
)
from app.models import (
    Alert,
    DatasetAnomalyScenario,
    DatasetRun,
    Document,
    DocumentChunk,
    EventOutbox,
    FinancialEvent,
    Invoice,
    InvoiceItem,
    Merchant,
    MerchantSetting,
    ReconciliationItem,
    ReconciliationRun,
    Refund,
    Report,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    SimulationState,
    TaxRecord,
    Transaction,
)
from app.services.data_generation.config import (
    ANOMALY_TYPES,
    CUSTOMERS,
    DEFAULT_SEED,
    DEMO_MERCHANT_ID,
    GENERATED_ID_PREFIX,
    INVOICE_ITEMS,
    MERCHANT_SPECS,
    REFUND_REASONS,
    RUN_KEY,
    MerchantSpec,
    default_anchor,
)
from app.services.data_generation.documents import sha256_bytes, write_pdf
from app.services.data_generation.utils import (
    deterministic_rng,
    generated_id,
    insert_rows,
    missing_ids,
    weighted_choice,
)

ROOT = Path(__file__).resolve().parents[4]
CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
ANOMALY_SIGNALS = {
    "settlement_shortfall": "Actual payout is lower than the expected payout for the settlement.",
    "fee_variance": "Processing fee is materially above the deterministic baseline.",
    "refund_spike": "Refund volume is clustered into an abnormal short window.",
    "duplicate_payment": "Two payments share customer and order identifiers within a short window.",
    "stale_pending_payment": "Authorized payment has remained pending beyond the aging threshold.",
    "gst_variance": "Declared taxable value diverges from the linked transaction value.",
}
ANOMALY_ALERT_TYPES = {
    "settlement_shortfall": (AlertType.SETTLEMENT_DISCREPANCY, AlertSeverity.DANGER),
    "fee_variance": (AlertType.FEE_VARIANCE, AlertSeverity.WARNING),
    "refund_spike": (AlertType.REFUND_SPIKE, AlertSeverity.WARNING),
    "stale_pending_payment": (AlertType.PENDING_PAYMENT_AGING, AlertSeverity.WARNING),
    "duplicate_payment": (AlertType.FEE_VARIANCE, AlertSeverity.WARNING),
    "gst_variance": (AlertType.GST_DUE, AlertSeverity.INFO),
}
ROUTINE_ALERTS = (
    (AlertType.SETTLEMENT_COMPLETED, AlertSeverity.INFO),
    (AlertType.GST_DUE, AlertSeverity.INFO),
    (AlertType.REFUND_SPIKE, AlertSeverity.WARNING),
    (AlertType.FEE_VARIANCE, AlertSeverity.WARNING),
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def month_start(moment: datetime, months_back: int) -> datetime:
    month_index = moment.year * 12 + moment.month - 1 - months_back
    return datetime(month_index // 12, month_index % 12 + 1, 1, tzinfo=timezone.utc)


def month_end(moment: datetime) -> datetime:
    following = month_start(moment, -1)
    return following - timedelta(seconds=1)


class DatasetGenerator:
    def __init__(
        self,
        db: Session,
        *,
        seed: int = DEFAULT_SEED,
        run_key: str = RUN_KEY,
        anchor_date: datetime | None = None,
        dry_run: bool = False,
        replace_generated: bool = False,
        merchant_specs: tuple[MerchantSpec, ...] = MERCHANT_SPECS,
        document_subdirectory: str | None = None,
    ) -> None:
        self.db = db
        self.seed = seed
        self.run_key = run_key
        self.anchor = anchor_date or default_anchor()
        self.dry_run = dry_run
        self.replace_generated = replace_generated
        self.specs = merchant_specs
        self.document_subdirectory = document_subdirectory
        self.started_at = utcnow()
        self.run_id = generated_id("run", 0, 0)
        self.inserted: dict[str, int] = defaultdict(int)
        self.transaction_updates: dict[str, dict[str, Any]] = {}
        self.transaction_rows: dict[str, list[dict[str, Any]]] = {}
        self.refund_rows: dict[str, list[dict[str, Any]]] = {}
        self.settlement_rows: list[dict[str, Any]] = []
        self._settlement_shortfalls: dict[str, int] = {}
        self._transactions: dict[str, list[dict[str, Any]]] = {}
        self._refunds: dict[str, list[dict[str, Any]]] = {}
        self.tax_rows: list[dict[str, Any]] = []
        self.anomaly_rows: list[dict[str, Any]] = []
        self.event_rows: list[dict[str, Any]] = []

    def generate(self) -> dict[str, Any]:
        self._upsert_run("running", {})
        if self.replace_generated:
            self._delete_generated()
        self._generate_merchants()
        transactions = self._generate_transactions()
        refunds = self._generate_refunds(transactions)
        self._generate_settlements(transactions, refunds)
        invoices = self._generate_invoices()
        self.tax_rows = self._generate_tax_records(transactions, invoices)
        self._generate_anomalies()
        self._recompute_settlements()
        self._insert_group("settlements", Settlement, self.settlement_rows)
        self._insert_group("settlement_items", SettlementItem, self._settlement_items)
        self._insert_group("settlement_adjustments", SettlementAdjustment, self._adjustments)
        self._insert_group("dataset_anomaly_scenarios", DatasetAnomalyScenario, self.anomaly_rows)
        self._insert_group("tax_records", TaxRecord, self.tax_rows)
        self._generate_alerts()
        self._generate_reconciliation()
        self._generate_events()
        self._generate_documents()
        self._generate_reports()
        self._insert_group("alerts", Alert, self._alert_rows)
        self._insert_group("reconciliation_runs", ReconciliationRun, self._reconciliation_rows)
        self._insert_group("reconciliation_items", ReconciliationItem, self._reconciliation_item_rows)
        self._insert_group("financial_events", FinancialEvent, self.event_rows)
        self._insert_group("event_outbox", EventOutbox, self._outbox_rows)
        self._insert_group("documents", Document, self._document_rows)
        self._insert_group("document_chunks", DocumentChunk, self._document_chunk_rows)
        self._finalize_simulation()
        self._flush_transaction_updates()
        counts = self._collect_counts()
        self._upsert_run("completed", counts)
        if self.dry_run:
            self.db.rollback()
        else:
            self.db.commit()
        return {
            "run_key": self.run_key,
            "seed": self.seed,
            "anchor_date": self.anchor.isoformat(),
            "dry_run": self.dry_run,
            "replaced_generated": self.replace_generated,
            "inserted": dict(self.inserted),
            "counts": counts,
        }

    def _upsert_run(self, status: str, counts: dict[str, int]) -> None:
        parameters = {
            "seed": self.seed,
            "anchor_date": self.anchor.isoformat(),
            "merchant_count": len(self.specs),
            "merchant_ids": [spec.id for spec in self.specs],
            "dry_run": self.dry_run,
            "replace_generated": self.replace_generated,
        }
        values = {
            "id": self.run_id,
            "run_key": self.run_key,
            "seed": self.seed,
            "anchor_date": self.anchor,
            "status": status,
            "parameters": parameters,
            "counts": counts,
            "started_at": self.started_at,
            "completed_at": utcnow() if status != "running" else None,
            "created_at": self.started_at,
        }
        statement = pg_insert(DatasetRun.__table__).values(values)
        statement = statement.on_conflict_do_update(
            index_elements=["run_key"],
            set_={
                "status": values["status"],
                "parameters": values["parameters"],
                "counts": values["counts"],
                "anchor_date": values["anchor_date"],
                "completed_at": values["completed_at"],
            },
        )
        self.db.execute(statement)

    def _delete_generated(self) -> None:
        document_paths = self.db.scalars(
            select(Document.storage_path).where(Document.id.like(f"{GENERATED_ID_PREFIX}%"))
        ).all()
        for stored_path in document_paths:
            target = (ROOT / str(stored_path)).resolve()
            synthetic_root = (ROOT / "storage" / "synthetic").resolve()
            try:
                target.relative_to(synthetic_root)
            except ValueError:
                continue
            if target.is_file():
                target.unlink()

        deletion_order: list[tuple[Any, str]] = [
            (DocumentChunk.__table__, "id"),
            (Document.__table__, "id"),
            (ReconciliationItem.__table__, "id"),
            (ReconciliationRun.__table__, "id"),
            (SettlementAdjustment.__table__, "id"),
            (SettlementItem.__table__, "id"),
            (Settlement.__table__, "id"),
            (Refund.__table__, "id"),
            (InvoiceItem.__table__, "id"),
            (Invoice.__table__, "id"),
            (TaxRecord.__table__, "id"),
            (Alert.__table__, "id"),
            (EventOutbox.__table__, "id"),
            (FinancialEvent.__table__, "event_id"),
            (Report.__table__, "id"),
            (Transaction.__table__, "id"),
            (MerchantSetting.__table__, "id"),
            (SimulationState.__table__, "id"),
        ]
        for table, column in deletion_order:
            self.db.execute(delete(table).where(table.c[column].like(f"{GENERATED_ID_PREFIX}%")))
        self.db.execute(
            delete(DatasetAnomalyScenario.__table__).where(DatasetAnomalyScenario.__table__.c.run_key == self.run_key)
        )

    def _generate_merchants(self) -> None:
        existing_merchant_ids = set(self.db.scalars(select(Merchant.id)).all())
        new_merchants = [
            {
                "id": spec.id,
                "name": spec.name,
                "slug": spec.slug,
                "merchant_code": spec.merchant_code,
                "business_name": spec.business_name,
                "business_category": spec.business_category,
                "email": spec.email,
                "currency": "INR",
                "timezone": "Asia/Kolkata",
                "status": MerchantStatus.ACTIVE,
                "created_at": self.anchor - timedelta(days=400),
                "updated_at": self.started_at,
            }
            for spec in self.specs
            if spec.id not in existing_merchant_ids and spec.id != DEMO_MERCHANT_ID
        ]
        self._insert_group("merchants", Merchant, new_merchants)

        existing_settings = set(self.db.scalars(select(MerchantSetting.merchant_id)).all())
        settings = [
            {
                "id": generated_id("setting", index, 0),
                "merchant_id": spec.id,
                "timezone": "Asia/Kolkata",
                "currency": "INR",
                "notification_preferences": {
                    "settlement_discrepancies": True,
                    "refund_spikes": True,
                    "daily_digest": True,
                    "synthetic_data_label": True,
                },
                "simulation_preferences": {"speed": 1, "label_synthetic_data": True, "phase": "phase03"},
            }
            for index, spec in enumerate(self.specs)
            if spec.id not in existing_settings
        ]
        self._insert_group("merchant_settings", MerchantSetting, settings)

    def _generate_transactions(self) -> dict[str, list[dict[str, Any]]]:
        all_rows: dict[str, list[dict[str, Any]]] = {}
        new_rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "transactions", spec.id)
            rows: list[dict[str, Any]] = []
            for sequence in range(spec.transaction_count):
                day_offset = rng.randrange(365)
                moment = self.anchor - timedelta(days=day_offset, seconds=rng.randrange(0, 43_200))
                amount = rng.randrange(15_000, 950_000, 100)
                fee = (amount * 18) // 10_000 + rng.randrange(150, 900)
                gst = (fee * 18) // 100
                status = weighted_choice(
                    rng,
                    (
                        PaymentStatus.CAPTURED,
                        PaymentStatus.PARTIALLY_REFUNDED,
                        PaymentStatus.REFUNDED,
                        PaymentStatus.FAILED,
                        PaymentStatus.CREATED,
                        PaymentStatus.AUTHORIZED,
                    ),
                    (74, 6, 4, 10, 4, 2),
                )
                rows.append(
                    {
                        "id": generated_id("txn", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "payment_id": f"gen_pay_{merchant_index:02d}_{sequence:05d}",
                        "order_id": f"gen_ord_{merchant_index:02d}_{sequence:05d}",
                        "customer_reference": rng.choice(CUSTOMERS),
                        "amount_paise": amount,
                        "currency": "INR",
                        "payment_method": weighted_choice(
                            rng,
                            (
                                PaymentMethod.UPI,
                                PaymentMethod.CREDIT_CARD,
                                PaymentMethod.DEBIT_CARD,
                                PaymentMethod.NET_BANKING,
                                PaymentMethod.WALLET,
                            ),
                            (42, 20, 14, 14, 10),
                        ),
                        "payment_status": status,
                        "fee_paise": fee,
                        "gst_paise": gst,
                        "captured_at": moment if status in CAPTURED_STATUSES else None,
                        "data_source": DataSource.SYNTHETIC,
                        "created_at": moment - timedelta(minutes=2),
                        "updated_at": moment,
                    }
                )
            all_rows[spec.id] = rows
            missing = missing_ids(self.db, Transaction, [row["id"] for row in rows])
            new_rows.extend(row for row in rows if row["id"] in missing)
        self._insert_group("transactions", Transaction, new_rows)
        self.transaction_rows = all_rows
        return all_rows

    def _generate_refunds(self, transactions: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
        all_rows: dict[str, list[dict[str, Any]]] = {}
        new_rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "refunds", spec.id)
            eligible = [row for row in transactions[spec.id] if row["captured_at"] is not None]
            selected = rng.sample(eligible, min(spec.refund_count, len(eligible)))
            rows: list[dict[str, Any]] = []
            for sequence, transaction in enumerate(selected):
                status = weighted_choice(
                    rng,
                    (RefundStatus.PROCESSED, RefundStatus.PENDING, RefundStatus.FAILED),
                    (84, 12, 4),
                )
                amount = min(transaction["amount_paise"], max(1, transaction["amount_paise"] * rng.randrange(5, 26) // 100))
                initiated = transaction["captured_at"] + timedelta(days=rng.randrange(1, 9))
                if initiated > self.anchor - timedelta(hours=1):
                    initiated = self.anchor - timedelta(hours=1)
                if initiated <= transaction["captured_at"]:
                    initiated = transaction["captured_at"] + timedelta(hours=1)
                processed_at = initiated + timedelta(hours=rng.randrange(2, 48))
                if processed_at > self.anchor:
                    processed_at = self.anchor
                rows.append(
                    {
                        "id": generated_id("refund", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "transaction_id": transaction["id"],
                        "refund_reference": f"GENRFND-{merchant_index:02d}-{sequence:05d}",
                        "amount_paise": amount,
                        "refund_status": status,
                        "refund_reason": rng.choice(REFUND_REASONS),
                        "initiated_at": initiated,
                        "processed_at": processed_at if status == RefundStatus.PROCESSED else None,
                        "created_at": initiated,
                        "data_source": DataSource.SYNTHETIC,
                    }
                )
                if status == RefundStatus.PROCESSED:
                    target = (
                        PaymentStatus.REFUNDED
                        if amount >= transaction["amount_paise"]
                        else PaymentStatus.PARTIALLY_REFUNDED
                    )
                    transaction["payment_status"] = target
                    self.transaction_updates[transaction["id"]] = {"payment_status": target}
            all_rows[spec.id] = rows
            missing = missing_ids(self.db, Refund, [row["id"] for row in rows])
            new_rows.extend(row for row in rows if row["id"] in missing)
        self._insert_group("refunds", Refund, new_rows)
        self.refund_rows = all_rows
        return all_rows

    def _generate_settlements(
        self,
        transactions: dict[str, list[dict[str, Any]]],
        refunds: dict[str, list[dict[str, Any]]],
    ) -> None:
        self._transactions = transactions
        self._refunds = refunds
        refund_totals: dict[tuple[str, str], int] = defaultdict(int)
        for rows in refunds.values():
            for row in rows:
                if row["refund_status"] == RefundStatus.PROCESSED:
                    refund_totals[(row["merchant_id"], row["transaction_id"])] += row["amount_paise"]

        settlement_items: list[dict[str, Any]] = []
        adjustments: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "settlements", spec.id)
            eligible = [row for row in transactions[spec.id] if row["payment_status"] in CAPTURED_STATUSES]
            eligible.sort(key=lambda row: (row["captured_at"], row["id"]))
            chunk_size = max(1, ceil(len(eligible) / spec.settlement_count))
            adjustment_count = 0
            for sequence in range(spec.settlement_count):
                batch = eligible[sequence * chunk_size : (sequence + 1) * chunk_size]
                if not batch:
                    continue
                settlement_id = generated_id("settlement", merchant_index, sequence)
                gross = sum(row["amount_paise"] for row in batch)
                fees = sum(row["fee_paise"] for row in batch)
                gst = sum(row["gst_paise"] for row in batch)
                refund_amount = sum(refund_totals[(spec.id, row["id"])] for row in batch)
                adjustment = 0
                if adjustment_count < spec.adjustment_count:
                    adjustment = rng.choice((-1, 1)) * rng.randrange(250, 4_000)
                    adjustment_count += 1
                expected = gross - refund_amount - fees - gst + adjustment
                if expected < 0:
                    adjustment += -expected
                    expected = 0
                status = weighted_choice(
                    rng,
                    (
                        SettlementStatus.COMPLETED,
                        SettlementStatus.PROCESSING,
                        SettlementStatus.PENDING,
                        SettlementStatus.FAILED,
                    ),
                    (90, 5, 3, 2),
                )
                settlement_date = min(self.anchor, max(row["captured_at"] for row in batch) + timedelta(days=2))
                actual = expected if status == SettlementStatus.COMPLETED else 0
                self.settlement_rows.append(
                    {
                        "id": settlement_id,
                        "merchant_id": spec.id,
                        "settlement_reference": f"GENSET-{merchant_index:02d}-{sequence:05d}",
                        "gross_amount_paise": gross,
                        "refund_amount_paise": refund_amount,
                        "fee_amount_paise": fees,
                        "gst_amount_paise": gst,
                        "adjustment_amount_paise": adjustment,
                        "expected_payout_paise": expected,
                        "actual_payout_paise": actual,
                        "settlement_status": status,
                        "utr_reference": f"GENUTR{merchant_index:02d}{sequence:06d}",
                        "settlement_date": settlement_date,
                        "data_source": DataSource.SYNTHETIC,
                        "created_at": settlement_date - timedelta(hours=6),
                        "updated_at": settlement_date,
                    }
                )
                for item_index, transaction in enumerate(batch):
                    transaction_refund = refund_totals[(spec.id, transaction["id"])]
                    net = transaction["amount_paise"] - transaction["fee_paise"] - transaction["gst_paise"] - transaction_refund
                    settlement_items.append(
                        {
                            "id": generated_id("settlement-item", merchant_index, sequence * 1000 + item_index),
                            "merchant_id": spec.id,
                            "settlement_id": settlement_id,
                            "transaction_id": transaction["id"],
                            "amount_paise": transaction["amount_paise"],
                            "fee_paise": transaction["fee_paise"],
                            "gst_paise": transaction["gst_paise"],
                            "refund_paise": transaction_refund,
                            "net_amount_paise": net,
                            "created_at": settlement_date,
                        }
                    )
                if adjustment:
                    adjustments.append(
                        {
                            "id": generated_id("adjustment", merchant_index, sequence),
                            "merchant_id": spec.id,
                            "settlement_id": settlement_id,
                            "adjustment_type": AdjustmentType.FEE_CORRECTION if adjustment > 0 else AdjustmentType.CHARGEBACK,
                            "signed_amount_paise": adjustment,
                            "reason": "Deterministic synthetic reconciliation adjustment",
                            "reference": f"GENADJ-{merchant_index:02d}-{sequence:05d}",
                            "created_at": settlement_date,
                        }
                    )
        self._settlement_items = settlement_items
        self._adjustments = adjustments

    def _recompute_settlements(self) -> None:
        transaction_by_id = {
            row["id"]: row for rows in self._transactions.values() for row in rows
        }
        refund_totals: dict[tuple[str, str], int] = defaultdict(int)
        for rows in self._refunds.values():
            for row in rows:
                if row["refund_status"] == RefundStatus.PROCESSED:
                    refund_totals[(row["merchant_id"], row["transaction_id"])] += row["amount_paise"]

        items_by_settlement: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in self._settlement_items:
            items_by_settlement[item["settlement_id"]].append(item)

        for settlement in self.settlement_rows:
            items = items_by_settlement.get(settlement["id"], [])
            transactions = [transaction_by_id[item["transaction_id"]] for item in items if item["transaction_id"] in transaction_by_id]
            gross = sum(row["amount_paise"] for row in transactions)
            fees = sum(row["fee_paise"] for row in transactions)
            gst = sum(row["gst_paise"] for row in transactions)
            refund_amount = sum(refund_totals[(settlement["merchant_id"], row["id"])] for row in transactions)
            adjustment = settlement["adjustment_amount_paise"]
            expected = gross - refund_amount - fees - gst + adjustment
            if expected < 0:
                adjustment += -expected
                expected = 0
                settlement["adjustment_amount_paise"] = adjustment
            settlement["gross_amount_paise"] = gross
            settlement["refund_amount_paise"] = refund_amount
            settlement["fee_amount_paise"] = fees
            settlement["gst_amount_paise"] = gst
            settlement["expected_payout_paise"] = expected
            if settlement["settlement_status"] == SettlementStatus.COMPLETED:
                shortfall = self._settlement_shortfalls.get(settlement["id"], 0)
                settlement["actual_payout_paise"] = max(0, expected - shortfall)
            else:
                settlement["actual_payout_paise"] = 0

            for item in items:
                transaction = transaction_by_id.get(item["transaction_id"])
                if transaction is None:
                    continue
                item_refund = refund_totals[(settlement["merchant_id"], transaction["id"])]
                item["amount_paise"] = transaction["amount_paise"]
                item["fee_paise"] = transaction["fee_paise"]
                item["gst_paise"] = transaction["gst_paise"]
                item["refund_paise"] = item_refund
                item["net_amount_paise"] = (
                    transaction["amount_paise"]
                    - transaction["fee_paise"]
                    - transaction["gst_paise"]
                    - item_refund
                )

    def _generate_invoices(self) -> dict[str, list[dict[str, Any]]]:
        all_rows: dict[str, list[dict[str, Any]]] = {}
        item_rows: list[dict[str, Any]] = []
        new_invoices: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "invoices", spec.id)
            rows: list[dict[str, Any]] = []
            for sequence in range(spec.invoice_count):
                issued = self.anchor - timedelta(days=rng.randrange(365), seconds=rng.randrange(0, 43_200))
                status = weighted_choice(
                    rng,
                    (InvoiceStatus.PAID, InvoiceStatus.SENT, InvoiceStatus.OVERDUE, InvoiceStatus.DRAFT),
                    (62, 20, 13, 5),
                )
                subtotal = 0
                tax = 0
                for item_index in range(2):
                    quantity = rng.randrange(1, 4)
                    unit_price = rng.randrange(20_000, 120_000, 500)
                    item_tax = quantity * unit_price * 18 // 100
                    subtotal += quantity * unit_price
                    tax += item_tax
                    item_rows.append(
                        {
                            "id": generated_id("invoice-item", merchant_index, sequence * 10 + item_index),
                            "merchant_id": spec.id,
                            "invoice_id": generated_id("invoice", merchant_index, sequence),
                            "description": INVOICE_ITEMS[(sequence + item_index) % len(INVOICE_ITEMS)],
                            "quantity": quantity,
                            "unit_price_paise": unit_price,
                            "tax_amount_paise": item_tax,
                            "total_amount_paise": quantity * unit_price + item_tax,
                        }
                    )
                rows.append(
                    {
                        "id": generated_id("invoice", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "invoice_number": f"GENINV-{merchant_index:02d}-{sequence:05d}",
                        "customer_reference": rng.choice(CUSTOMERS),
                        "subtotal_paise": subtotal,
                        "tax_amount_paise": tax,
                        "total_amount_paise": subtotal + tax,
                        "invoice_status": status,
                        "issued_at": issued,
                        "due_at": issued + timedelta(days=15),
                        "paid_at": issued + timedelta(days=rng.randrange(1, 12)) if status == InvoiceStatus.PAID else None,
                        "data_source": DataSource.SYNTHETIC,
                        "created_at": issued,
                        "updated_at": issued,
                    }
                )
            all_rows[spec.id] = rows
            missing = missing_ids(self.db, Invoice, [row["id"] for row in rows])
            new_invoices.extend(row for row in rows if row["id"] in missing)
        self._insert_group("invoices", Invoice, new_invoices)
        missing_items = missing_ids(self.db, InvoiceItem, [row["id"] for row in item_rows])
        self._insert_group("invoice_items", InvoiceItem, [row for row in item_rows if row["id"] in missing_items])
        return all_rows

    def _generate_tax_records(
        self,
        transactions: dict[str, list[dict[str, Any]]],
        invoices: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            for sequence, transaction in enumerate(transactions[spec.id]):
                if transaction["captured_at"] is None:
                    continue
                period = transaction["captured_at"].strftime("%Y-%m")
                fee_gst = transaction["gst_paise"]
                fee_cgst = fee_gst // 2
                sale_tax = transaction["amount_paise"] * 18 // 100
                sale_cgst = sale_tax // 2
                rows.append(
                    {
                        "id": generated_id("tax-fee", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "reference_type": TaxReferenceType.PAYMENT_PROCESSING_FEE,
                        "reference_id": transaction["id"],
                        "taxable_amount_paise": transaction["fee_paise"],
                        "cgst_paise": fee_cgst,
                        "sgst_paise": fee_gst - fee_cgst,
                        "igst_paise": 0,
                        "total_tax_paise": fee_gst,
                        "tax_period": period,
                        "created_at": transaction["captured_at"],
                    }
                )
                rows.append(
                    {
                        "id": generated_id("tax-sale", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "reference_type": TaxReferenceType.MERCHANT_SALE,
                        "reference_id": transaction["id"],
                        "taxable_amount_paise": transaction["amount_paise"],
                        "cgst_paise": sale_cgst,
                        "sgst_paise": sale_tax - sale_cgst,
                        "igst_paise": 0,
                        "total_tax_paise": sale_tax,
                        "tax_period": period,
                        "created_at": transaction["captured_at"],
                    }
                )
            for sequence, invoice in enumerate(invoices[spec.id]):
                cgst = invoice["tax_amount_paise"] // 2
                rows.append(
                    {
                        "id": generated_id("tax-invoice", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "reference_type": TaxReferenceType.INVOICE,
                        "reference_id": invoice["id"],
                        "taxable_amount_paise": invoice["subtotal_paise"],
                        "cgst_paise": cgst,
                        "sgst_paise": invoice["tax_amount_paise"] - cgst,
                        "igst_paise": 0,
                        "total_tax_paise": invoice["tax_amount_paise"],
                        "tax_period": invoice["issued_at"].strftime("%Y-%m"),
                        "created_at": invoice["issued_at"],
                    }
                )
        return rows

    def _generate_anomalies(self) -> None:
        fee_tax_by_transaction: dict[tuple[str, str], dict[str, Any]] = {}
        sale_tax_by_transaction: dict[tuple[str, str], dict[str, Any]] = {}
        for row in self.tax_rows:
            if row["reference_type"] == TaxReferenceType.PAYMENT_PROCESSING_FEE:
                fee_tax_by_transaction[(row["merchant_id"], row["reference_id"])] = row
            elif row["reference_type"] == TaxReferenceType.MERCHANT_SALE:
                sale_tax_by_transaction[(row["merchant_id"], row["reference_id"])] = row

        rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "anomalies", spec.id)
            used_settlements: set[str] = set()
            used_refund_clusters: set[str] = set()
            used_duplicates: set[str] = set()
            used_pending: set[str] = set()
            used_gst: set[str] = set()
            for sequence in range(spec.anomaly_count):
                scenario_type = ANOMALY_TYPES[sequence % len(ANOMALY_TYPES)]
                scenario_code = generated_id("anomaly", merchant_index, sequence)
                occurred_at = self.anchor - timedelta(days=rng.randrange(0, 365), hours=rng.randrange(0, 12))
                entity_type = "merchant"
                entity_id = spec.id
                expected_amount: int | None = None
                details: dict[str, Any] = {"synthetic": True, "scenario_type": scenario_type}

                if scenario_type == "settlement_shortfall":
                    candidates = [
                        row
                        for row in self.settlement_rows
                        if row["merchant_id"] == spec.id
                        and row["settlement_status"] == SettlementStatus.COMPLETED
                        and row["id"] not in used_settlements
                    ]
                    settlement = candidates[0] if candidates else None
                    if settlement is not None:
                        used_settlements.add(settlement["id"])
                        expected_amount = rng.randrange(1_000, 75_000)
                        self._settlement_shortfalls[settlement["id"]] = expected_amount
                        entity_type = "settlement"
                        entity_id = settlement["id"]
                        occurred_at = settlement["settlement_date"]
                        details["difference_paise"] = expected_amount

                elif scenario_type == "fee_variance":
                    candidates = [
                        row
                        for row in self.transaction_rows[spec.id]
                        if row["captured_at"] is not None and row["amount_paise"] >= 50_000
                    ]
                    transaction = candidates[rng.randrange(len(candidates))] if candidates else None
                    if transaction is not None:
                        new_fee = max(1, transaction["amount_paise"] * 45 // 1000)
                        new_gst = new_fee * 18 // 100
                        baseline = transaction["fee_paise"]
                        transaction["fee_paise"] = new_fee
                        transaction["gst_paise"] = new_gst
                        self.transaction_updates[transaction["id"]] = {"fee_paise": new_fee, "gst_paise": new_gst}
                        tax_row = fee_tax_by_transaction.get((spec.id, transaction["id"]))
                        if tax_row is not None:
                            cgst = new_gst // 2
                            tax_row["taxable_amount_paise"] = new_fee
                            tax_row["cgst_paise"] = cgst
                            tax_row["sgst_paise"] = new_gst - cgst
                            tax_row["total_tax_paise"] = new_gst
                        expected_amount = new_fee - baseline
                        entity_type = "transaction"
                        entity_id = transaction["id"]
                        occurred_at = transaction["captured_at"]
                        details["baseline_fee_paise"] = baseline
                        details["observed_fee_paise"] = new_fee

                elif scenario_type == "refund_spike":
                    candidates = [row for row in self.refund_rows[spec.id] if row["id"] not in used_refund_clusters]
                    cluster = candidates[:8]
                    if cluster:
                        used_refund_clusters.update(row["id"] for row in cluster)
                        spike_time = self.anchor - timedelta(days=rng.randrange(1, 60), hours=rng.randrange(0, 12))
                        for refund in cluster:
                            refund["initiated_at"] = spike_time
                            if refund["processed_at"] is not None:
                                refund["processed_at"] = spike_time + timedelta(hours=2)
                        expected_amount = sum(row["amount_paise"] for row in cluster)
                        entity_type = "refund_cluster"
                        entity_id = scenario_code
                        occurred_at = spike_time
                        details["refund_count"] = len(cluster)

                elif scenario_type == "duplicate_payment":
                    candidates = [row for row in self.transaction_rows[spec.id] if row["captured_at"] is not None]
                    if len(candidates) >= 2:
                        first = candidates[rng.randrange(len(candidates))]
                        second = next(
                            (row for row in candidates if row["id"] != first["id"] and row["id"] not in used_duplicates),
                            None,
                        )
                        if second is not None:
                            used_duplicates.update((first["id"], second["id"]))
                            second["amount_paise"] = first["amount_paise"]
                            second["order_id"] = first["order_id"]
                            second["customer_reference"] = first["customer_reference"]
                            second["captured_at"] = first["captured_at"] + timedelta(minutes=4)
                            self.transaction_updates[second["id"]] = {
                                "amount_paise": second["amount_paise"],
                                "order_id": second["order_id"],
                                "customer_reference": second["customer_reference"],
                                "captured_at": second["captured_at"],
                            }
                            sale_tax_row = sale_tax_by_transaction.get((spec.id, second["id"]))
                            if sale_tax_row is not None:
                                sale_tax = second["amount_paise"] * 18 // 100
                                cgst = sale_tax // 2
                                sale_tax_row["taxable_amount_paise"] = second["amount_paise"]
                                sale_tax_row["cgst_paise"] = cgst
                                sale_tax_row["sgst_paise"] = sale_tax - cgst
                                sale_tax_row["total_tax_paise"] = sale_tax
                            expected_amount = first["amount_paise"]
                            entity_type = "transaction"
                            entity_id = first["id"]
                            occurred_at = first["captured_at"]
                            details["duplicate_transaction_id"] = second["id"]

                elif scenario_type == "stale_pending_payment":
                    candidates = [
                        row
                        for row in self.transaction_rows[spec.id]
                        if row["payment_status"] in {PaymentStatus.CREATED, PaymentStatus.AUTHORIZED}
                        and row["id"] not in used_pending
                    ]
                    transaction = candidates[0] if candidates else None
                    if transaction is not None:
                        used_pending.add(transaction["id"])
                        stale_time = self.anchor - timedelta(days=rng.randrange(35, 90))
                        transaction["created_at"] = stale_time
                        transaction["updated_at"] = stale_time
                        transaction["payment_status"] = PaymentStatus.CREATED
                        transaction["captured_at"] = None
                        self.transaction_updates[transaction["id"]] = {
                            "created_at": stale_time,
                            "updated_at": stale_time,
                            "payment_status": PaymentStatus.CREATED,
                            "captured_at": None,
                        }
                        entity_type = "transaction"
                        entity_id = transaction["id"]
                        occurred_at = stale_time
                        details["age_days"] = (self.anchor - stale_time).days

                elif scenario_type == "gst_variance":
                    candidates = [
                        row
                        for row in self.tax_rows
                        if row["merchant_id"] == spec.id
                        and row["reference_type"] == TaxReferenceType.MERCHANT_SALE
                        and row["id"] not in used_gst
                    ]
                    tax_row = candidates[rng.randrange(len(candidates))] if candidates else None
                    if tax_row is not None:
                        used_gst.add(tax_row["id"])
                        declared = tax_row["taxable_amount_paise"]
                        revised = declared * 80 // 100
                        tax_row["taxable_amount_paise"] = revised
                        expected_amount = declared - revised
                        entity_type = "tax_record"
                        entity_id = tax_row["id"]
                        occurred_at = tax_row["created_at"]
                        details["declared_taxable_paise"] = declared
                        details["expected_taxable_paise"] = revised

                rows.append(
                    {
                        "id": generated_id("anomaly-row", merchant_index, sequence),
                        "run_key": self.run_key,
                        "merchant_id": spec.id,
                        "scenario_code": scenario_code,
                        "scenario_type": scenario_type,
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "severity": "danger" if scenario_type == "settlement_shortfall" else "warning",
                        "expected_signal": ANOMALY_SIGNALS[scenario_type],
                        "expected_amount_paise": expected_amount,
                        "actual_detected": False,
                        "occurred_at": occurred_at,
                        "details": details,
                        "created_at": occurred_at,
                    }
                )
        self.anomaly_rows = rows

    def _generate_alerts(self) -> None:
        rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "alerts", spec.id)
            merchant_scenarios = [row for row in self.anomaly_rows if row["merchant_id"] == spec.id]
            selected = merchant_scenarios[: spec.alert_count]
            routine_count = spec.alert_count - len(selected)
            for sequence, scenario in enumerate(selected):
                alert_type, severity = ANOMALY_ALERT_TYPES[scenario["scenario_type"]]
                status = weighted_choice(rng, (AlertStatus.OPEN, AlertStatus.MONITORING, AlertStatus.RESOLVED), (55, 30, 15))
                created_at = scenario["occurred_at"]
                rows.append(
                    {
                        "id": generated_id("alert", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "alert_type": alert_type,
                        "severity": severity,
                        "title": f"Synthetic {scenario['scenario_type'].replace('_', ' ')}",
                        "description": scenario["expected_signal"] + " Labeled ground truth; no AI detection is claimed.",
                        "entity_type": scenario["scenario_code"],
                        "entity_id": scenario["scenario_code"],
                        "alert_status": status,
                        "created_at": created_at,
                        "read_at": created_at + timedelta(hours=2) if status != AlertStatus.OPEN else None,
                        "resolved_at": created_at + timedelta(hours=6) if status == AlertStatus.RESOLVED else None,
                    }
                )
                scenario["actual_detected"] = True
            for offset in range(routine_count):
                sequence = len(selected) + offset
                alert_type, severity = ROUTINE_ALERTS[sequence % len(ROUTINE_ALERTS)]
                created_at = self.anchor - timedelta(days=rng.randrange(0, 90), hours=rng.randrange(0, 12))
                status = weighted_choice(rng, (AlertStatus.OPEN, AlertStatus.MONITORING, AlertStatus.RESOLVED), (35, 35, 30))
                rows.append(
                    {
                        "id": generated_id("alert", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "alert_type": alert_type,
                        "severity": severity,
                        "title": f"Synthetic {alert_type.value.replace('_', ' ')} review",
                        "description": "Deterministic monitoring alert derived from the synthetic dataset.",
                        "entity_type": "merchant",
                        "entity_id": generated_id("routine", merchant_index, sequence),
                        "alert_status": status,
                        "created_at": created_at,
                        "read_at": created_at + timedelta(hours=1) if status != AlertStatus.OPEN else None,
                        "resolved_at": created_at + timedelta(hours=5) if status == AlertStatus.RESOLVED else None,
                    }
                )
        self._alert_rows = rows

    def _generate_reconciliation(self) -> None:
        run_rows: list[dict[str, Any]] = []
        item_rows: list[dict[str, Any]] = []
        for merchant_index, settlement in enumerate(self.settlement_rows):
            difference = settlement["actual_payout_paise"] - settlement["expected_payout_paise"]
            status = (
                ReconciliationStatus.SHORTFALL
                if difference < 0
                else ReconciliationStatus.EXCESS_PAYOUT
                if difference > 0
                else ReconciliationStatus.MATCHED
            )
            sequence = merchant_index * 1000 + int(settlement["id"].split("-")[-1])
            run_id = generated_id("recon-run", merchant_index, sequence)
            item_id = generated_id("recon-item", merchant_index, sequence)
            run_reference = f"GEN-RECON-RUN-{run_id}"[:80]
            item_reference = f"GEN-RECON-ITEM-{item_id}"[:80]
            created_at = settlement["settlement_date"]
            absolute = abs(difference)
            run_rows.append(
                {
                    "id": run_id,
                    "merchant_id": settlement["merchant_id"],
                    "reconciliation_reference": run_reference,
                    "period_start": created_at - timedelta(days=2),
                    "period_end": created_at,
                    "run_status": ReconciliationRunStatus.COMPLETED,
                    "trigger_type": "manual",
                    "idempotency_key": None,
                    "entity_type": None,
                    "entity_id": None,
                    "actor_label": None,
                    "expected_amount_paise": settlement["expected_payout_paise"],
                    "actual_amount_paise": settlement["actual_payout_paise"],
                    "difference_paise": difference,
                    "results_count": 1,
                    "discrepancy_count": 1 if difference else 0,
                    "calculation_version": "phase17-reconciliation-v1",
                    "matching_rule_version": "phase17-matching-v1",
                    "summary": {},
                    "created_at": created_at,
                    "completed_at": created_at,
                }
            )
            item_rows.append(
                {
                    "id": item_id,
                    "merchant_id": settlement["merchant_id"],
                    "reconciliation_run_id": run_id,
                    "reconciliation_reference": item_reference,
                    "settlement_id": settlement["id"],
                    "entity_type": "settlement",
                    "entity_id": settlement["id"],
                    "entity_reference": settlement["settlement_reference"],
                    "expected_amount_paise": settlement["expected_payout_paise"],
                    "actual_amount_paise": settlement["actual_payout_paise"],
                    "difference_paise": difference,
                    "absolute_difference_paise": absolute,
                    "reconciliation_status": status,
                    "discrepancy_category": (
                        "settlement_shortfall"
                        if difference < 0
                        else "settlement_excess"
                        if difference > 0
                        else None
                    ),
                    "review_priority": "high" if absolute >= 50_000 else "medium" if absolute else "low",
                    "review_status": "unreviewed",
                    "matching_method": "exact_reference",
                    "matched_amount_paise": settlement["expected_payout_paise"] - absolute,
                    "unmatched_amount_paise": absolute,
                    "matching_rule_version": "phase17-matching-v1",
                    "evidence_status": "complete",
                    "calculation_version": "phase17-reconciliation-v1",
                    "evaluated_at": created_at,
                    "explanation": "Synthetic payout difference requires review." if difference else "Synthetic amounts matched.",
                    "source_path": f"/settlements/{settlement['id']}",
                    "calculation_breakdown": [],
                    "related_records": [],
                    "related_alerts": [],
                    "updated_at": created_at,
                }
            )
        self._reconciliation_rows = run_rows
        self._reconciliation_item_rows = item_rows

    def _generate_events(self) -> None:
        events: list[dict[str, Any]] = []
        outbox: list[dict[str, Any]] = []
        sequence = 0

        def add_event(event_type: str, merchant_id: str, occurred_at: datetime, entity_id: str, payload: dict[str, Any]) -> None:
            nonlocal sequence
            event_id = generated_id("event", 0, sequence)
            outbox_id = generated_id("outbox", 0, sequence)
            sequence += 1
            events.append(
                {
                    "event_id": event_id,
                    "event_type": event_type,
                    "merchant_id": merchant_id,
                    "occurred_at": occurred_at,
                    "entity_id": entity_id,
                    "payload": payload,
                }
            )
            outbox.append(
                {
                    "id": outbox_id,
                    "event_id": event_id,
                    "merchant_id": merchant_id,
                    "event_type": event_type,
                    "entity_id": entity_id,
                    "occurred_at": occurred_at,
                    "payload": payload,
                    "created_at": occurred_at,
                    "published_at": None,
                }
            )

        for rows in self.transaction_rows.values():
            for row in rows:
                status = row["payment_status"]
                event_type = (
                    "payment.captured"
                    if status in CAPTURED_STATUSES
                    else f"payment.{status.value.lower().replace(' ', '_')}"
                )
                add_event(
                    event_type,
                    row["merchant_id"],
                    row["created_at"],
                    row["id"],
                    {"payment_id": row["payment_id"], "amount_paise": row["amount_paise"], "payment_status": status.value},
                )
        for rows in self.refund_rows.values():
            for row in rows:
                add_event(
                    f"refund.{row['refund_status'].value}",
                    row["merchant_id"],
                    row["initiated_at"],
                    row["id"],
                    {"transaction_id": row["transaction_id"], "amount_paise": row["amount_paise"]},
                )
        for row in self.settlement_rows:
            add_event(
                f"settlement.{row['settlement_status'].value}",
                row["merchant_id"],
                row["settlement_date"],
                row["id"],
                {"settlement_reference": row["settlement_reference"], "expected_payout_paise": row["expected_payout_paise"]},
            )
        for row in self._adjustments:
            add_event(
                "adjustment.created",
                row["merchant_id"],
                row["created_at"],
                row["id"],
                {"signed_amount_paise": row["signed_amount_paise"], "adjustment_type": row["adjustment_type"].value},
            )
        for row in self.anomaly_rows:
            add_event(
                "anomaly.detected",
                row["merchant_id"],
                row["occurred_at"],
                row["entity_id"],
                {"scenario_code": row["scenario_code"], "scenario_type": row["scenario_type"], "labeled_ground_truth": True},
            )
        self.event_rows = events
        self._outbox_rows = outbox

    def _generate_documents(self) -> None:
        document_rows: list[dict[str, Any]] = []
        chunk_rows: list[dict[str, Any]] = []
        for merchant_index, spec in enumerate(self.specs):
            rng = deterministic_rng(self.seed, "documents", spec.id)
            for sequence in range(spec.document_count):
                document_id = generated_id("document", merchant_index, sequence)
                document_type = (
                    DocumentType.SETTLEMENT_REPORT,
                    DocumentType.INVOICE,
                    DocumentType.GST_STATEMENT,
                    DocumentType.BANK_STATEMENT,
                    DocumentType.NOTICE,
                )[sequence % 5]
                uploaded_at = self.anchor - timedelta(days=rng.randrange(0, 365), hours=rng.randrange(0, 12))
                filename = f"{spec.slug}-{document_type.value}-{sequence + 1:02d}.pdf"
                synthetic_root = Path("storage") / "synthetic"
                if self.document_subdirectory:
                    synthetic_root /= self.document_subdirectory
                relative_path = synthetic_root / spec.slug / filename
                absolute_path = ROOT / relative_path
                lines = [
                    f"Merchant: {spec.business_name}",
                    f"Document type: {document_type.value}",
                    f"Generated: {uploaded_at.isoformat()}",
                    f"Dataset run: {self.run_key}",
                    "All figures in this document are deterministic synthetic data.",
                ]
                payload = write_pdf(absolute_path, f"{spec.name} synthetic report", lines, write=not self.dry_run)
                document_rows.append(
                    {
                        "id": document_id,
                        "merchant_id": spec.id,
                        "document_type": document_type,
                        "original_filename": filename,
                        "storage_path": relative_path.as_posix(),
                        "mime_type": "application/pdf",
                        "file_size": len(payload),
                        "checksum": sha256_bytes(payload),
                        "processing_status": DocumentProcessingStatus.PROCESSED,
                        "uploaded_at": uploaded_at,
                        "processed_at": uploaded_at + timedelta(minutes=5),
                    }
                )
                for chunk_index, chunk_text in enumerate(
                    (
                        "Synthetic merchant financial record prepared for FinSight AI testing.",
                        "Amounts are stored as integer paise in PostgreSQL. No live merchant data is included.",
                    )
                ):
                    chunk_rows.append(
                        {
                            "id": generated_id("chunk", merchant_index, sequence * 10 + chunk_index),
                            "merchant_id": spec.id,
                            "document_id": document_id,
                            "page_number": 1,
                            "chunk_index": chunk_index,
                            "content": chunk_text,
                            "source_metadata": {
                                "document_type": document_type.value,
                                "storage_path": relative_path.as_posix(),
                                "synthetic": True,
                            },
                            "embedding_model": None,
                            "created_at": uploaded_at,
                        }
                    )
        self._document_rows = document_rows
        self._document_chunk_rows = chunk_rows

    def _generate_reports(self) -> None:
        rows: list[dict[str, Any]] = []
        report_types = (
            ReportType.SETTLEMENT_SUMMARY,
            ReportType.SALES_SUMMARY,
            ReportType.TAX_SUMMARY,
            ReportType.REFUND_SUMMARY,
        )
        for merchant_index, spec in enumerate(self.specs):
            for sequence, report_type in enumerate(report_types):
                period = month_start(self.anchor, 4 - sequence)
                rows.append(
                    {
                        "id": generated_id("report", merchant_index, sequence),
                        "merchant_id": spec.id,
                        "report_type": report_type,
                        "period_start": period,
                        "period_end": month_end(period),
                        "report_status": ReportStatus.READY,
                        "storage_path": None,
                        "created_at": period + timedelta(days=2),
                    }
                )
        self._insert_group("reports", Report, rows)

    def _finalize_simulation(self) -> None:
        counts: dict[str, int] = defaultdict(int)
        last_event: dict[str, datetime] = {}
        for event in self.event_rows:
            counts[event["merchant_id"]] += 1
            current = last_event.get(event["merchant_id"])
            if current is None or event["occurred_at"] > current:
                last_event[event["merchant_id"]] = event["occurred_at"]
        for merchant_index, spec in enumerate(self.specs):
            values = {
                "id": generated_id("simulation", merchant_index, 0),
                "merchant_id": spec.id,
                "simulation_status": SimulationStateStatus.STOPPED,
                "speed_multiplier": 1,
                "event_interval_ms": 1000,
                "total_events_generated": counts[spec.id],
                "last_event_at": last_event.get(spec.id),
                "updated_at": self.started_at,
            }
            statement = pg_insert(SimulationState.__table__).values(values)
            statement = statement.on_conflict_do_update(
                index_elements=["merchant_id"],
                set_={
                    "simulation_status": values["simulation_status"],
                    "speed_multiplier": values["speed_multiplier"],
                    "event_interval_ms": values["event_interval_ms"],
                    "total_events_generated": values["total_events_generated"],
                    "last_event_at": values["last_event_at"],
                    "updated_at": values["updated_at"],
                },
            )
            self.db.execute(statement)

    def _flush_transaction_updates(self) -> None:
        for entity_id, values in self.transaction_updates.items():
            self.db.execute(update(Transaction.__table__).where(Transaction.__table__.c.id == entity_id).values(**values))

    def _insert_group(self, name: str, model: Any, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        id_column = "event_id" if model is FinancialEvent else "id"
        missing = missing_ids(self.db, model, [row[id_column] for row in rows])
        rows = [row for row in rows if row[id_column] in missing]
        self.inserted[name] += insert_rows(self.db, model.__table__, rows)

    def _collect_counts(self) -> dict[str, int]:
        tables = {
            "merchants": Merchant,
            "transactions": Transaction,
            "refunds": Refund,
            "settlements": Settlement,
            "settlement_items": SettlementItem,
            "settlement_adjustments": SettlementAdjustment,
            "invoices": Invoice,
            "invoice_items": InvoiceItem,
            "tax_records": TaxRecord,
            "alerts": Alert,
            "documents": Document,
            "document_chunks": DocumentChunk,
            "financial_events": FinancialEvent,
            "event_outbox": EventOutbox,
            "reconciliation_runs": ReconciliationRun,
            "reconciliation_items": ReconciliationItem,
            "reports": Report,
            "dataset_anomaly_scenarios": DatasetAnomalyScenario,
        }
        return {name: int(self.db.scalar(select(func.count()).select_from(model)) or 0) for name, model in tables.items()}
