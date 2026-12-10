from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import func, select

from app.core.config import settings
from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    ReconciliationRunStatus,
    ReconciliationStatus,
    RefundStatus,
    ReportStatus,
    ReportType,
    SettlementStatus,
    TaxReferenceType,
)
from app.db.session import SessionLocal
from app.models import (
    Alert,
    FinancialEvent,
    Invoice,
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
from app.schemas.financial import (
    AlertCreate,
    InvoiceCreate,
    InvoiceItemCreate,
    RefundCreate,
    SettlementCreate,
    SettlementItemCreate,
    TaxRecordCreate,
    TransactionCreate,
)
from app.services.financial import (
    AlertService,
    InvoiceService,
    MerchantService,
    RefundService,
    SettlementService,
    TaxService,
    TransactionService,
)

AMOUNTS_PAISE = [
    189_900, 245_000, 132_500, 378_000, 96_000, 512_000, 214_900,
    156_700, 425_000, 288_800, 174_200, 349_900,
]
CUSTOMERS = [
    "Ananya Sharma", "Rohan Mehta", "Priya Nair", "Arjun Reddy",
    "Neha Gupta", "Vikram Iyer", "Meera Joshi", "Kabir Shah",
]
METHODS = [
    PaymentMethod.UPI, PaymentMethod.CREDIT_CARD, PaymentMethod.UPI,
    PaymentMethod.DEBIT_CARD, PaymentMethod.NET_BANKING, PaymentMethod.WALLET,
]


def month_start(months_ago: int) -> datetime:
    now = datetime.now(timezone.utc)
    year = now.year
    month = now.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    return datetime(year, month, 1, 9, 0, tzinfo=timezone.utc)


def month_period(moment: datetime) -> str:
    return f"{moment.year:04d}-{moment.month:02d}"


def month_end(moment: datetime) -> datetime:
    if moment.month == 12:
        return datetime(moment.year + 1, 1, 1, 0, 0, tzinfo=timezone.utc) - timedelta(seconds=1)
    return datetime(moment.year, moment.month + 1, 1, 0, 0, tzinfo=timezone.utc) - timedelta(seconds=1)


def fee_for(amount: int) -> int:
    return (amount * 18) // 10_000 + 500


def gst_for(fee: int) -> int:
    return (fee * 18) // 100


def split_gst(total: int) -> tuple[int, int]:
    cgst = total // 2
    return cgst, total - cgst


def seed_transactions(db, service: TransactionService) -> list[Transaction]:
    transactions: list[Transaction] = []
    for index in range(48):
        transaction_id = f"seed-txn-{index + 1:03d}"
        existing = db.scalar(select(Transaction).where(Transaction.id == transaction_id))
        if existing is not None:
            transactions.append(existing)
            continue

        months_ago = 5 - (index // 8)
        anchor = month_start(months_ago)
        captured_at = min(
            anchor + timedelta(days=(index % 8) + 1, hours=9 + (index % 9)),
            datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        amount = AMOUNTS_PAISE[index % len(AMOUNTS_PAISE)]
        fee = fee_for(amount)
        gst = gst_for(fee)

        if index % 17 == 0:
            payment_status = PaymentStatus.FAILED
        elif index % 13 == 0:
            payment_status = PaymentStatus.CREATED
        elif index in {7, 15, 23, 31, 39, 47}:
            payment_status = PaymentStatus.PARTIALLY_REFUNDED
        else:
            payment_status = PaymentStatus.CAPTURED

        transaction = service.create(
            TransactionCreate(
                id=transaction_id,
                payment_id=f"pay_seed_{index + 1:03d}",
                order_id=f"ord_seed_{index + 1:03d}",
                customer_reference=CUSTOMERS[index % len(CUSTOMERS)],
                amount_paise=amount,
                payment_method=METHODS[index % len(METHODS)],
                payment_status=payment_status,
                fee_paise=fee,
                gst_paise=gst,
                captured_at=None if payment_status in {PaymentStatus.FAILED, PaymentStatus.CREATED} else captured_at,
                data_source=DataSource.SEEDED,
            )
        )
        transactions.append(transaction)
    return transactions


def seed_refunds(db, service: RefundService, transactions: list[Transaction]) -> list[Refund]:
    refunds: list[Refund] = []
    refund_indexes = [7, 15, 23, 31, 39, 47, 11, 19]
    for sequence, txn_index in enumerate(refund_indexes, start=1):
        refund_id = f"seed-refund-{sequence:03d}"
        existing = db.scalar(select(Refund).where(Refund.id == refund_id))
        if existing is not None:
            refunds.append(existing)
            continue

        transaction = transactions[txn_index]
        if transaction.captured_at is None:
            continue
        amount = transaction.amount_paise // 10
        refund_status = RefundStatus.PROCESSED if sequence <= 6 else RefundStatus.PENDING
        processed_at = (
            min(
                transaction.captured_at + timedelta(days=3),
                datetime.now(timezone.utc) - timedelta(minutes=1),
            )
            if refund_status == RefundStatus.PROCESSED
            else None
        )
        refund = service.create(
            RefundCreate(
                id=refund_id,
                transaction_id=transaction.id,
                refund_reference=f"RFND-SEED-{sequence:03d}",
                amount_paise=amount,
                refund_reason="Customer requested cancellation",
                refund_status=refund_status,
                initiated_at=min(
                    transaction.captured_at + timedelta(days=2),
                    datetime.now(timezone.utc) - timedelta(minutes=2),
                ),
                processed_at=processed_at,
                data_source=DataSource.SEEDED,
            )
        )
        refunds.append(refund)
    return refunds


def seed_invoices(db, service: InvoiceService) -> list[Invoice]:
    invoices: list[Invoice] = []
    for index in range(12):
        invoice_id = f"seed-invoice-{index + 1:03d}"
        existing = db.scalar(select(Invoice).where(Invoice.id == invoice_id))
        if existing is not None:
            invoices.append(existing)
            continue

        anchor = month_start(4 - (index // 3)) + timedelta(days=(index % 3) + 2)
        status = [InvoiceStatus.PAID, InvoiceStatus.SENT, InvoiceStatus.OVERDUE, InvoiceStatus.PAID][index % 4]
        unit_price = 25_000 + (index % 5) * 7_500
        tax_amount = (unit_price * 18) // 100
        invoice = service.create(
            InvoiceCreate(
                id=invoice_id,
                invoice_number=f"INV-SEED-{index + 1:03d}",
                customer_reference=CUSTOMERS[index % len(CUSTOMERS)],
                items=[
                    InvoiceItemCreate(
                        description="FinSight analytics subscription",
                        quantity=1,
                        unit_price_paise=unit_price,
                        tax_amount_paise=tax_amount,
                    ),
                    InvoiceItemCreate(
                        description="Settlement intelligence add-on",
                        quantity=1,
                        unit_price_paise=unit_price // 2,
                        tax_amount_paise=tax_amount // 2,
                    ),
                ],
                invoice_status=status,
                issued_at=anchor,
                due_at=anchor + timedelta(days=15),
                paid_at=anchor + timedelta(days=8) if status == InvoiceStatus.PAID else None,
                data_source=DataSource.SEEDED,
            )
        )
        invoices.append(invoice)
    return invoices


def seed_settlements(
    db,
    service: SettlementService,
    transactions: list[Transaction],
    refunds: list[Refund],
) -> list[Settlement]:
    settlements: list[Settlement] = []
    eligible = [txn for txn in transactions if txn.payment_status in {
        PaymentStatus.CAPTURED,
        PaymentStatus.PARTIALLY_REFUNDED,
        PaymentStatus.REFUNDED,
    }]
    batches = [eligible[index:index + 8] for index in range(0, len(eligible), 8)][-6:]
    adjustments = [0, 0, -2_500, 0, 1_200, -1_500]

    for index in range(1, 7):
        existing = db.scalar(select(Settlement).where(Settlement.id == f"seed-settlement-{index:03d}"))
        if existing is not None:
            existing.settlement_reference = f"SET-SEED-TMP-{index:02d}"
    db.flush()

    for batch_index, batch in enumerate(batches):
        settlement_index = batch_index + 1
        settlement_id = f"seed-settlement-{settlement_index:03d}"
        anchor = month_start([3, 3, 2, 1, 0, 0][batch_index])
        settlement_date = min(
            anchor + timedelta(days=15 + settlement_index),
            datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        existing = db.scalar(select(Settlement).where(Settlement.id == settlement_id))
        if existing is not None:
            existing.settlement_reference = f"SET-{month_period(anchor)}-{settlement_index % 2 + 1:02d}"
            existing.settlement_date = settlement_date
            existing.settlement_status = SettlementStatus.COMPLETED
            if settlement_index != 3:
                existing.actual_payout_paise = existing.expected_payout_paise
            settlements.append(existing)
            continue

        gross = sum(txn.amount_paise for txn in batch)
        fees = sum(txn.fee_paise for txn in batch)
        taxes = sum(txn.gst_paise for txn in batch)
        batch_ids = {txn.id for txn in batch}
        refund_total = sum(
            refund.amount_paise
            for refund in refunds
            if refund.transaction_id in batch_ids and refund.refund_status == RefundStatus.PROCESSED
        )
        adjustment = adjustments[batch_index]
        expected = gross - refund_total - fees - taxes + adjustment
        actual = expected - 1_750 if settlement_index == 3 else expected
        status = SettlementStatus.COMPLETED

        settlement = service.create(
            SettlementCreate(
                id=settlement_id,
                settlement_reference=f"SET-{month_period(anchor)}-{settlement_index % 2 + 1:02d}",
                gross_amount_paise=gross,
                refund_amount_paise=refund_total,
                fee_amount_paise=fees,
                gst_amount_paise=taxes,
                adjustment_amount_paise=adjustment,
                actual_payout_paise=actual,
                settlement_status=status,
                utr_reference=f"UTRSEED{settlement_index:06d}",
                settlement_date=settlement_date,
                data_source=DataSource.SEEDED,
            )
        )
        settlements.append(settlement)

        if adjustment:
            adjustment_id = f"seed-adjustment-{settlement_index:03d}"
            if db.scalar(select(SettlementAdjustment).where(SettlementAdjustment.id == adjustment_id)) is None:
                db.add(
                    SettlementAdjustment(
                        id=adjustment_id,
                        merchant_id=settings.demo_merchant_id,
                        settlement_id=settlement.id,
                        adjustment_type="fee_correction" if adjustment > 0 else "chargeback",
                        signed_amount_paise=adjustment,
                        reason="Seeded reconciliation adjustment",
                        reference=f"ADJ-SEED-{settlement_index:03d}",
                        created_at=settlement.settlement_date,
                    )
                )

        for item_index, transaction in enumerate(batch):
            item_id = f"seed-settlement-item-{settlement_index:03d}-{item_index + 1:02d}"
            item_refund = sum(
                refund.amount_paise
                for refund in refunds
                if refund.transaction_id == transaction.id and refund.refund_status == RefundStatus.PROCESSED
            )
            net = transaction.amount_paise - transaction.fee_paise - transaction.gst_paise - item_refund
            if db.scalar(select(SettlementItem).where(SettlementItem.id == item_id)) is None:
                service.add_item(
                    settlement.id,
                    SettlementItemCreate(
                        id=item_id,
                        transaction_id=transaction.id,
                        amount_paise=transaction.amount_paise,
                        fee_paise=transaction.fee_paise,
                        gst_paise=transaction.gst_paise,
                        refund_paise=item_refund,
                        net_amount_paise=net,
                    ),
                )
    return settlements


def seed_tax_records(
    db,
    service: TaxService,
    transactions: list[Transaction],
    invoices: list[Invoice],
) -> None:
    for index, transaction in enumerate(transactions):
        if transaction.payment_status in {PaymentStatus.FAILED, PaymentStatus.CREATED}:
            continue
        period = month_period(transaction.captured_at)

        fee_cgst, fee_sgst = split_gst(transaction.gst_paise)
        for reference_type, taxable, total, cgst, sgst in [
            (TaxReferenceType.PAYMENT_PROCESSING_FEE, transaction.fee_paise, transaction.gst_paise, fee_cgst, fee_sgst),
        ]:
            record_id = f"seed-tax-fee-{transaction.id}"
            if db.scalar(select(TaxRecord).where(TaxRecord.id == record_id)) is None:
                service.create(
                    TaxRecordCreate(
                        id=record_id,
                        reference_type=reference_type,
                        reference_id=transaction.id,
                        taxable_amount_paise=taxable,
                        cgst_paise=cgst,
                        sgst_paise=sgst,
                        tax_period=period,
                    )
                )

        total_sale_tax = (transaction.amount_paise * 18) // 100
        sale_cgst, sale_sgst = split_gst(total_sale_tax)
        record_id = f"seed-tax-sale-{transaction.id}"
        if db.scalar(select(TaxRecord).where(TaxRecord.id == record_id)) is None:
            service.create(
                TaxRecordCreate(
                    id=record_id,
                    reference_type=TaxReferenceType.MERCHANT_SALE,
                    reference_id=transaction.id,
                    taxable_amount_paise=transaction.amount_paise,
                    cgst_paise=sale_cgst,
                    sgst_paise=sale_sgst,
                    tax_period=period,
                )
            )

    for index, invoice in enumerate(invoices):
        record_id = f"seed-tax-invoice-{invoice.id}"
        if db.scalar(select(TaxRecord).where(TaxRecord.id == record_id)) is not None:
            continue
        cgst, sgst = split_gst(invoice.tax_amount_paise)
        service.create(
            TaxRecordCreate(
                id=record_id,
                reference_type=TaxReferenceType.INVOICE,
                reference_id=invoice.id,
                taxable_amount_paise=invoice.subtotal_paise,
                cgst_paise=cgst,
                sgst_paise=sgst,
                tax_period=month_period(invoice.issued_at),
            )
        )


def seed_alerts(service: AlertService, settlements: list[Settlement]) -> None:
    if settlements:
        discrepancy = next((item for item in settlements if item.actual_payout_paise != item.expected_payout_paise), settlements[0])
        service.create(
            AlertCreate(
                id="seed-alert-discrepancy",
                alert_type=AlertType.SETTLEMENT_DISCREPANCY,
                severity=AlertSeverity.DANGER,
                title="Settlement payout mismatch",
                description="Actual payout does not match the expected payout calculated from ledger components.",
                entity_type="settlement",
                entity_id=discrepancy.id,
                alert_status=AlertStatus.OPEN,
            )
        )
    service.create(
        AlertCreate(
            id="seed-alert-refunds",
            alert_type=AlertType.REFUND_SPIKE,
            severity=AlertSeverity.WARNING,
            title="Refund activity above baseline",
            description="Refund volume in the current window is above the recent baseline.",
            entity_type="merchant",
            entity_id=settings.demo_merchant_id,
            alert_status=AlertStatus.MONITORING,
        )
    )
    service.create(
        AlertCreate(
            id="seed-alert-gst",
            alert_type=AlertType.GST_DUE,
            severity=AlertSeverity.INFO,
            title="GST statement ready for review",
            description="Processing-fee GST and merchant-sales GST are available for the current tax period.",
            entity_type="merchant",
            entity_id=settings.demo_merchant_id,
            alert_status=AlertStatus.OPEN,
        )
    )


def seed_reconciliation(db, settlements: list[Settlement]) -> None:
    for index, settlement in enumerate(settlements, start=1):
        run_id = f"seed-recon-run-{index:03d}"
        difference = settlement.actual_payout_paise - settlement.expected_payout_paise
        existing_run = db.scalar(select(ReconciliationRun).where(ReconciliationRun.id == run_id))
        if existing_run is not None:
            existing_run.reconciliation_reference = existing_run.reconciliation_reference or run_id
            existing_run.actual_amount_paise = settlement.actual_payout_paise
            existing_run.expected_amount_paise = settlement.expected_payout_paise
            existing_run.difference_paise = difference

        if existing_run is None:
            db.add(
                ReconciliationRun(
                    id=run_id,
                    merchant_id=settings.demo_merchant_id,
                    reconciliation_reference=run_id,
                    period_start=settlement.settlement_date - timedelta(days=7),
                    period_end=settlement.settlement_date,
                    run_status=ReconciliationRunStatus.COMPLETED,
                    expected_amount_paise=settlement.expected_payout_paise,
                    actual_amount_paise=settlement.actual_payout_paise,
                    difference_paise=difference,
                    created_at=settlement.settlement_date,
                    completed_at=settlement.settlement_date,
                )
            )

        item_id = f"seed-recon-item-{index:03d}"
        existing_item = db.scalar(select(ReconciliationItem).where(ReconciliationItem.id == item_id))
        if existing_item is not None:
            existing_item.reconciliation_reference = existing_item.reconciliation_reference or item_id
            existing_item.entity_type = existing_item.entity_type or "settlement"
            existing_item.entity_id = existing_item.entity_id or settlement.id
            existing_item.entity_reference = settlement.settlement_reference
            existing_item.absolute_difference_paise = abs(difference)
            existing_item.actual_amount_paise = settlement.actual_payout_paise
            existing_item.expected_amount_paise = settlement.expected_payout_paise
            existing_item.difference_paise = difference
            existing_item.reconciliation_status = (
                ReconciliationStatus.DISCREPANCY if difference else ReconciliationStatus.MATCHED
            )

        if existing_item is None:
            db.add(
                ReconciliationItem(
                    id=item_id,
                    merchant_id=settings.demo_merchant_id,
                    reconciliation_run_id=run_id,
                    reconciliation_reference=item_id,
                    settlement_id=settlement.id,
                    entity_type="settlement",
                    entity_id=settlement.id,
                    entity_reference=settlement.settlement_reference,
                    expected_amount_paise=settlement.expected_payout_paise,
                    actual_amount_paise=settlement.actual_payout_paise,
                    difference_paise=difference,
                    absolute_difference_paise=abs(difference),
                    evidence_status="complete",
                    matching_method="exact_reference",
                    reconciliation_status=(
                        ReconciliationStatus.DISCREPANCY if difference else ReconciliationStatus.MATCHED
                    ),
                    explanation="Difference requires review" if difference else "Amounts matched",
                )
            )


def seed_reports(db) -> None:
    now = datetime.now(timezone.utc)
    for index, report_type in enumerate(
        [ReportType.SETTLEMENT_SUMMARY, ReportType.SALES_SUMMARY, ReportType.TAX_SUMMARY, ReportType.REFUND_SUMMARY],
        start=1,
    ):
        period = month_start(4 - index)
        report_id = f"seed-report-{index:03d}"
        if db.scalar(select(Report).where(Report.id == report_id)) is None:
            db.add(
                Report(
                    id=report_id,
                    merchant_id=settings.demo_merchant_id,
                    report_type=report_type,
                    period_start=period,
                    period_end=month_end(period),
                    report_status=ReportStatus.READY,
                    storage_path=None,
                    created_at=period + timedelta(days=2),
                )
            )


def main() -> None:
    db = SessionLocal()
    try:
        merchant_service = MerchantService(db)
        merchant_service.ensure_demo_merchant()
        transactions = seed_transactions(db, TransactionService(db))
        refunds = seed_refunds(db, RefundService(db), transactions)
        invoices = seed_invoices(db, InvoiceService(db))
        settlements = seed_settlements(db, SettlementService(db), transactions, refunds)
        seed_tax_records(db, TaxService(db), transactions, invoices)
        seed_alerts(AlertService(db), settlements)
        seed_reconciliation(db, settlements)
        seed_reports(db)

        events = int(db.scalar(select(func.count(FinancialEvent.event_id))) or 0)
        last_event = db.scalar(select(func.max(FinancialEvent.occurred_at)))
        state = db.scalar(select(SimulationState).where(SimulationState.merchant_id == settings.demo_merchant_id))
        if state is not None:
            state.total_events_generated = events
            state.last_event_at = last_event

        db.commit()
        print("seed_complete")
        print(f"transactions={db.scalar(select(func.count(Transaction.id)))}")
        print(f"settlements={db.scalar(select(func.count(Settlement.id)))}")
        print(f"refunds={db.scalar(select(func.count(Refund.id)))}")
        print(f"invoices={db.scalar(select(func.count(Invoice.id)))}")
        print(f"tax_records={db.scalar(select(func.count(TaxRecord.id)))}")
        print(f"alerts={db.scalar(select(func.count(Alert.id)))}")
        print(f"events={events}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
