from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    PAYMENT_TRANSITIONS,
    REFUND_TRANSITIONS,
    SETTLEMENT_TRANSITIONS,
    DataSource,
    MerchantStatus,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
    SimulationStateStatus,
    TaxReferenceType,
)
from app.core.errors import APIError
from app.models import (
    Alert,
    EventOutbox,
    FinancialEvent,
    Invoice,
    InvoiceItem,
    Merchant,
    MerchantSetting,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    SimulationState,
    TaxRecord,
    Transaction,
)
from app.models.common import new_id
from app.repositories.base import (
    AlertRepository,
    InvoiceRepository,
    RefundRepository,
    SettlementItemRepository,
    SettlementRepository,
    TaxRepository,
    TransactionRepository,
)
from app.schemas.financial import (
    AlertCreate,
    CollectionQuery,
    InvoiceCreate,
    RefundCreate,
    SettlementCreate,
    SettlementItemCreate,
    TaxRecordCreate,
    TransactionCreate,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def not_found(entity: str, entity_id: str) -> APIError:
    return APIError(404, "not_found", f"{entity} was not found.", {"id": entity_id})


def conflict(code: str, message: str, details: dict[str, Any] | None = None) -> APIError:
    return APIError(409, code, message, details)


class MerchantService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_demo_merchant(self) -> Merchant:
        merchant = self.db.scalar(select(Merchant).where(Merchant.id == tenant_context.get_merchant_id()))
        if merchant is None:
            merchant = Merchant(
                id=tenant_context.get_merchant_id(),
                name="FinSight Demo Merchant",
                slug="finsight-demo-merchant",
                merchant_code=settings.demo_merchant_code,
                business_name="FinSight Demo Merchant",
                business_category="Retail Commerce",
                email="demo@finsight.local",
                currency="INR",
                timezone=settings.simulation_timezone,
                status=MerchantStatus.ACTIVE,
            )
            self.db.add(merchant)
            self.db.flush()

        setting = self.db.scalar(
            select(MerchantSetting).where(MerchantSetting.merchant_id == merchant.id)
        )
        if setting is None:
            setting = MerchantSetting(
                merchant_id=merchant.id,
                timezone=merchant.timezone,
                currency=merchant.currency,
                notification_preferences={
                    "settlement_discrepancies": True,
                    "refund_spikes": True,
                    "daily_digest": True,
                },
                simulation_preferences={"speed": 1, "label_synthetic_data": True},
            )
            self.db.add(setting)

        simulation = self.db.scalar(select(SimulationState).where(SimulationState.merchant_id == merchant.id))
        if simulation is None:
            simulation = SimulationState(
                merchant_id=merchant.id,
                simulation_status=SimulationStateStatus.STOPPED,
                speed_multiplier=1,
                event_interval_ms=1000,
                total_events_generated=0,
            )
            self.db.add(simulation)

        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            merchant = self.db.scalar(select(Merchant).where(Merchant.id == tenant_context.get_merchant_id()))
            if merchant is None:
                raise
        return merchant

    def current(self) -> Merchant:
        merchant = self.db.scalar(select(Merchant).where(Merchant.id == tenant_context.get_merchant_id()))
        if merchant is None:
            raise APIError(404, "merchant_not_found", "The demo merchant has not been seeded.")
        return merchant

    def get_settings(self) -> MerchantSetting:
        setting = self.db.scalar(
            select(MerchantSetting).where(MerchantSetting.merchant_id == tenant_context.get_merchant_id())
        )
        if setting is None:
            raise APIError(404, "settings_not_found", "Merchant settings have not been seeded.")
        return setting


class EventService:
    def record(
        self,
        db: Session,
        event_type: str,
        entity_id: str,
        payload: dict[str, Any],
        merchant_id: str | None = None,
        occurred_at: datetime | None = None,
        simulation_run_id: str | None = None,
        schema_version: str = "1.0",
    ) -> FinancialEvent:
        moment = occurred_at or utcnow()
        owner = merchant_id or tenant_context.get_merchant_id()
        sequence_number = int(db.scalar(sa.text("SELECT nextval('simulation_event_sequence')")) or 0)
        event = FinancialEvent(
            event_id=new_id(),
            event_type=event_type,
            merchant_id=owner,
            occurred_at=moment,
            entity_id=entity_id,
            payload=payload,
            sequence_number=sequence_number,
            schema_version=schema_version,
            simulation_run_id=simulation_run_id,
        )
        db.add(event)
        db.flush()
        db.add(
            EventOutbox(
                id=new_id(),
                event_id=event.event_id,
                merchant_id=owner,
                event_type=event_type,
                entity_id=entity_id,
                occurred_at=moment,
                payload=payload,
                sequence_number=sequence_number,
                schema_version=schema_version,
                simulation_run_id=simulation_run_id,
                created_at=moment,
                published_at=None,
            )
        )
        db.flush()
        return event


class TransactionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = TransactionRepository(db)
        self.events = EventService()

    def list(self, query: CollectionQuery) -> tuple[list[Transaction], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, transaction_id: str) -> Transaction:
        transaction = self.repository.get_by_id(tenant_context.get_merchant_id(), transaction_id)
        if transaction is None:
            raise not_found("Transaction", transaction_id)
        return transaction

    def create(self, payload: TransactionCreate) -> Transaction:
        captured_at = payload.captured_at
        if captured_at is None and payload.payment_status in {
            PaymentStatus.CAPTURED,
            PaymentStatus.PARTIALLY_REFUNDED,
            PaymentStatus.REFUNDED,
        }:
            captured_at = utcnow()

        transaction = Transaction(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            payment_id=payload.payment_id,
            order_id=payload.order_id,
            customer_reference=payload.customer_reference,
            amount_paise=payload.amount_paise,
            currency="INR",
            payment_method=payload.payment_method,
            payment_status=payload.payment_status,
            fee_paise=payload.fee_paise,
            gst_paise=payload.gst_paise,
            captured_at=captured_at,
            data_source=payload.data_source,
        )
        self.repository.add(transaction)
        event_type = (
            "payment.captured"
            if payload.payment_status == PaymentStatus.CAPTURED
            else "payment.created"
        )
        self.events.record(
            self.db,
            event_type,
            transaction.id,
            {
                "payment_id": transaction.payment_id,
                "amount_paise": transaction.amount_paise,
                "payment_status": transaction.payment_status.value,
            },
        )
        return transaction

    def transition_status(self, transaction_id: str, target: PaymentStatus) -> Transaction:
        transaction = self.db.scalar(
            select(Transaction)
            .where(
                Transaction.id == transaction_id,
                Transaction.merchant_id == tenant_context.get_merchant_id(),
            )
            .with_for_update()
        )
        if transaction is None:
            raise not_found("Transaction", transaction_id)
        if target not in PAYMENT_TRANSITIONS[transaction.payment_status]:
            raise conflict(
                "invalid_payment_transition",
                "That payment status transition is not allowed.",
                {
                    "current": transaction.payment_status.value,
                    "target": target.value,
                },
            )
        transaction.payment_status = target
        if target in {PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED}:
            transaction.captured_at = transaction.captured_at or utcnow()
        self.db.flush()
        self.events.record(
            self.db,
            f"payment.{target.value.lower().replace(' ', '_')}",
            transaction.id,
            {"payment_status": target.value},
        )
        return transaction


class RefundService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = RefundRepository(db)
        self.events = EventService()

    def list(self, query: CollectionQuery) -> tuple[list[Refund], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, refund_id: str) -> Refund:
        refund = self.repository.get_by_id(tenant_context.get_merchant_id(), refund_id)
        if refund is None:
            raise not_found("Refund", refund_id)
        return refund

    def create(self, payload: RefundCreate, event_type: str | None = None) -> Refund:
        transaction = self.db.scalar(
            select(Transaction)
            .where(
                Transaction.id == payload.transaction_id,
                Transaction.merchant_id == tenant_context.get_merchant_id(),
            )
            .with_for_update()
        )
        if transaction is None:
            raise not_found("Transaction", payload.transaction_id)
        if transaction.payment_status not in {
            PaymentStatus.CAPTURED,
            PaymentStatus.PARTIALLY_REFUNDED,
        }:
            raise conflict(
                "refund_not_allowed",
                "Only captured transactions can be refunded.",
                {"payment_status": transaction.payment_status.value},
            )

        processed = int(
            self.db.scalar(
                select(sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0)).where(
                    Refund.merchant_id == tenant_context.get_merchant_id(),
                    Refund.transaction_id == transaction.id,
                    Refund.refund_status == RefundStatus.PROCESSED,
                )
            )
            or 0
        )
        pending = int(
            self.db.scalar(
                select(sa.func.coalesce(sa.func.sum(Refund.amount_paise), 0)).where(
                    Refund.merchant_id == tenant_context.get_merchant_id(),
                    Refund.transaction_id == transaction.id,
                    Refund.refund_status == RefundStatus.PENDING,
                )
            )
            or 0
        )
        if payload.refund_status == RefundStatus.PROCESSED:
            processed += payload.amount_paise
        elif payload.refund_status == RefundStatus.PENDING:
            pending += payload.amount_paise
        if processed + pending > transaction.amount_paise:
            raise conflict(
                "refund_exceeds_captured_amount",
                "Refunds cannot exceed the captured transaction amount.",
                {
                    "amount_paise": payload.amount_paise,
                    "processed_paise": processed,
                    "pending_paise": pending,
                    "captured_paise": transaction.amount_paise,
                },
            )

        refund = Refund(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            transaction_id=transaction.id,
            refund_reference=payload.refund_reference,
            amount_paise=payload.amount_paise,
            refund_status=payload.refund_status,
            refund_reason=payload.refund_reason,
            initiated_at=payload.initiated_at,
            processed_at=payload.processed_at or (utcnow() if payload.refund_status == RefundStatus.PROCESSED else None),
            data_source=payload.data_source,
        )
        self.repository.add(refund)

        if payload.refund_status == RefundStatus.PROCESSED:
            if processed >= transaction.amount_paise:
                target = PaymentStatus.REFUNDED
            else:
                target = PaymentStatus.PARTIALLY_REFUNDED
            if target in PAYMENT_TRANSITIONS[transaction.payment_status]:
                transaction.payment_status = target
                self.db.flush()

        self.events.record(
            self.db,
            event_type or f"refund.{refund.refund_status.value}",
            refund.id,
            {
                "transaction_id": transaction.id,
                "amount_paise": refund.amount_paise,
                "refund_status": refund.refund_status.value,
            },
        )
        return refund

    def transition_status(self, refund_id: str, target: RefundStatus) -> Refund:
        refund = self.db.scalar(
            select(Refund)
            .where(Refund.id == refund_id, Refund.merchant_id == tenant_context.get_merchant_id())
            .with_for_update()
        )
        if refund is None:
            raise not_found("Refund", refund_id)
        if target not in REFUND_TRANSITIONS[refund.refund_status]:
            raise conflict(
                "invalid_refund_transition",
                "That refund status transition is not allowed.",
                {"current": refund.refund_status.value, "target": target.value},
            )
        refund.refund_status = target
        if target == RefundStatus.PROCESSED:
            refund.processed_at = utcnow()
        self.db.flush()
        self.events.record(
            self.db,
            f"refund.{target.value}",
            refund.id,
            {"refund_status": target.value, "amount_paise": refund.amount_paise},
        )
        return refund


class SettlementService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = SettlementRepository(db)
        self.items = SettlementItemRepository(db)
        self.events = EventService()

    def list(self, query: CollectionQuery) -> tuple[list[Settlement], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, settlement_id: str) -> Settlement:
        settlement = self.repository.get_by_id(tenant_context.get_merchant_id(), settlement_id)
        if settlement is None:
            raise not_found("Settlement", settlement_id)
        return settlement

    def list_items(self, settlement_id: str) -> list[SettlementItem]:
        self.get(settlement_id)
        return self.items.list_for_settlement(tenant_context.get_merchant_id(), settlement_id)

    def list_adjustments(self, settlement_id: str) -> list[SettlementAdjustment]:
        self.get(settlement_id)
        return list(
            self.db.scalars(
                select(SettlementAdjustment)
                .where(
                    SettlementAdjustment.merchant_id == tenant_context.get_merchant_id(),
                    SettlementAdjustment.settlement_id == settlement_id,
                )
                .order_by(sa.asc(SettlementAdjustment.created_at))
            ).all()
        )

    def create(self, payload: SettlementCreate) -> Settlement:
        settlement = Settlement(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            settlement_reference=payload.settlement_reference,
            gross_amount_paise=payload.gross_amount_paise,
            refund_amount_paise=payload.refund_amount_paise,
            fee_amount_paise=payload.fee_amount_paise,
            gst_amount_paise=payload.gst_amount_paise,
            adjustment_amount_paise=payload.adjustment_amount_paise,
            expected_payout_paise=payload.expected_payout_paise,
            actual_payout_paise=payload.actual_payout_paise,
            settlement_status=payload.settlement_status,
            utr_reference=payload.utr_reference,
            settlement_date=payload.settlement_date,
            data_source=payload.data_source,
        )
        self.repository.add(settlement)
        self.events.record(
            self.db,
            "settlement.created",
            settlement.id,
            {"settlement_reference": settlement.settlement_reference},
        )
        return settlement

    def add_item(self, settlement_id: str, payload: SettlementItemCreate) -> SettlementItem:
        settlement = self.get(settlement_id)
        transaction = self.db.scalar(
            select(Transaction).where(
                Transaction.id == payload.transaction_id,
                Transaction.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if transaction is None:
            raise not_found("Transaction", payload.transaction_id)

        expected_net = (
            payload.amount_paise - payload.fee_paise - payload.gst_paise - payload.refund_paise
        )
        if expected_net != payload.net_amount_paise:
            raise APIError(
                422,
                "settlement_item_mismatch",
                "Settlement item amounts do not reconcile.",
                {"expected_net_paise": expected_net, "provided_net_paise": payload.net_amount_paise},
            )

        item = SettlementItem(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            settlement_id=settlement.id,
            transaction_id=transaction.id,
            amount_paise=payload.amount_paise,
            fee_paise=payload.fee_paise,
            gst_paise=payload.gst_paise,
            refund_paise=payload.refund_paise,
            net_amount_paise=payload.net_amount_paise,
        )
        self.items.add(item)
        return item

    def transition_status(self, settlement_id: str, target: SettlementStatus) -> Settlement:
        settlement = self.db.scalar(
            select(Settlement)
            .where(
                Settlement.id == settlement_id,
                Settlement.merchant_id == tenant_context.get_merchant_id(),
            )
            .with_for_update()
        )
        if settlement is None:
            raise not_found("Settlement", settlement_id)
        if target not in SETTLEMENT_TRANSITIONS[settlement.settlement_status]:
            raise conflict(
                "invalid_settlement_transition",
                "That settlement status transition is not allowed.",
                {"current": settlement.settlement_status.value, "target": target.value},
            )
        settlement.settlement_status = target
        self.db.flush()
        self.events.record(
            self.db,
            f"settlement.{target.value}",
            settlement.id,
            {
                "settlement_reference": settlement.settlement_reference,
                "actual_payout_paise": settlement.actual_payout_paise,
            },
        )
        return settlement


class InvoiceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = InvoiceRepository(db)

    def list(self, query: CollectionQuery) -> tuple[list[Invoice], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, invoice_id: str) -> Invoice:
        invoice = self.repository.get_by_id(tenant_context.get_merchant_id(), invoice_id)
        if invoice is None:
            raise not_found("Invoice", invoice_id)
        return invoice

    def create(self, payload: InvoiceCreate) -> Invoice:
        subtotal = sum(item.quantity * item.unit_price_paise for item in payload.items)
        tax = sum(item.tax_amount_paise for item in payload.items)
        total = sum(item.total_amount_paise for item in payload.items)

        invoice = Invoice(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            invoice_number=payload.invoice_number,
            customer_reference=payload.customer_reference,
            subtotal_paise=subtotal,
            tax_amount_paise=tax,
            total_amount_paise=total,
            invoice_status=payload.invoice_status,
            issued_at=payload.issued_at,
            due_at=payload.due_at,
            paid_at=payload.paid_at,
            data_source=payload.data_source,
        )
        self.repository.add(invoice)
        for item in payload.items:
            self.db.add(
                InvoiceItem(
                    id=new_id(),
                    merchant_id=tenant_context.get_merchant_id(),
                    invoice_id=invoice.id,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price_paise=item.unit_price_paise,
                    tax_amount_paise=item.tax_amount_paise,
                    total_amount_paise=item.total_amount_paise,
                )
            )
        self.db.flush()
        return invoice


class TaxService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = TaxRepository(db)

    def list(self, query: CollectionQuery) -> tuple[list[TaxRecord], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, tax_id: str) -> TaxRecord:
        record = self.repository.get_by_id(tenant_context.get_merchant_id(), tax_id)
        if record is None:
            raise not_found("Tax record", tax_id)
        return record

    def create(self, payload: TaxRecordCreate) -> TaxRecord:
        reference_model = {
            TaxReferenceType.PAYMENT_PROCESSING_FEE: Transaction,
            TaxReferenceType.MERCHANT_SALE: Transaction,
            TaxReferenceType.INVOICE: Invoice,
        }[payload.reference_type]
        reference = self.db.scalar(
            select(reference_model).where(
                reference_model.id == payload.reference_id,
                reference_model.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if reference is None:
            raise not_found("Tax reference", payload.reference_id)

        record = TaxRecord(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            taxable_amount_paise=payload.taxable_amount_paise,
            cgst_paise=payload.cgst_paise,
            sgst_paise=payload.sgst_paise,
            igst_paise=payload.igst_paise,
            total_tax_paise=payload.total_tax_paise,
            tax_period=payload.tax_period,
        )
        return self.repository.add(record)


class AlertService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = AlertRepository(db)

    def list(self, query: CollectionQuery) -> tuple[list[Alert], int]:
        return self.repository.list(tenant_context.get_merchant_id(), query)

    def get(self, alert_id: str) -> Alert:
        alert = self.repository.get_by_id(tenant_context.get_merchant_id(), alert_id)
        if alert is None:
            raise not_found("Alert", alert_id)
        return alert

    def create(self, payload: AlertCreate) -> Alert:
        existing = self.db.scalar(
            select(Alert).where(
                Alert.merchant_id == tenant_context.get_merchant_id(),
                Alert.alert_type == payload.alert_type,
                Alert.entity_id == payload.entity_id,
            )
        )
        if existing is not None:
            return existing
        alert = Alert(
            id=payload.id or new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            alert_type=payload.alert_type,
            severity=payload.severity,
            title=payload.title,
            description=payload.description,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            alert_status=payload.alert_status,
        )
        return self.repository.add(alert)
