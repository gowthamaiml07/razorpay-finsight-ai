from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    AdjustmentType,
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
    SimulationOperationStatus,
    SimulationOperationType,
)
from app.core.errors import APIError
from app.models import (
    EventOutbox,
    FinancialEvent,
    Invoice,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    SimulationScheduledOperation,
    Transaction,
)
from app.models.common import new_id
from app.schemas.financial import (
    AlertCreate,
    InvoiceCreate,
    InvoiceItemCreate,
    RefundCreate,
    SettlementCreate,
    SettlementItemCreate,
    TransactionCreate,
)
from app.services.data_generation.config import (
    CUSTOMERS,
    DEFAULT_SEED,
    INVOICE_ITEMS,
    REFUND_REASONS,
)
from app.services.data_generation.utils import deterministic_rng, weighted_choice
from app.services.financial import (
    AlertService,
    EventService,
    InvoiceService,
    RefundService,
    SettlementService,
    TransactionService,
)
import app.services.simulation_config as simulation_config_service

CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}

PAYMENT_METHODS = (
    "UPI",
    "Credit Card",
    "Debit Card",
    "Net Banking",
    "Wallet",
)
PAYMENT_METHOD_WEIGHTS = (42, 20, 14, 14, 10)

SUPPORTED_EVENT_TYPES = (
    "simulation.started",
    "simulation.paused",
    "simulation.resumed",
    "simulation.stopped",
    "simulation.speed_changed",
    "payment.created",
    "payment.pending",
    "payment.authorized",
    "payment.captured",
    "payment.failed",
    "refund.created",
    "refund.processed",
    "refund.failed",
    "settlement.created",
    "settlement.processing",
    "settlement.completed",
    "settlement.failed",
    "invoice.created",
    "invoice.paid",
    "invoice.overdue",
    "adjustment.created",
    "alert.created",
    "anomaly.generated",
)

SCENARIOS = ("settlement_discrepancy", "refund_spike", "fee_variance")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def event_interval_ms(speed: int) -> int:
    return {1: 5_500, 2: 2_750, 5: 1_100}[speed]


def payment_delay_seconds(speed: int, rng: random.Random) -> float:
    if speed == 1:
        return rng.uniform(3.0, 8.0)
    if speed == 2:
        return rng.uniform(1.5, 4.0)
    return rng.uniform(0.6, 1.6)


def acquire_advisory_lock(db: Session) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(sa.text("SELECT pg_advisory_xact_lock(hashtext(:merchant_id))"), {"merchant_id": tenant_context.get_merchant_id()})


def count_pending_operations(db: Session, run_id: str | None = None) -> int:
    stmt = select(func.count(SimulationScheduledOperation.id)).where(
        SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id(),
        SimulationScheduledOperation.status == SimulationOperationStatus.PENDING,
    )
    if run_id:
        stmt = stmt.where(SimulationScheduledOperation.run_id == run_id)
    return int(db.scalar(stmt) or 0)


def has_pending_operation(
    db: Session,
    run_id: str,
    operation_type: SimulationOperationType,
) -> bool:
    stmt = select(func.count(SimulationScheduledOperation.id)).where(
        SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id(),
        SimulationScheduledOperation.run_id == run_id,
        SimulationScheduledOperation.operation_type == operation_type,
        SimulationScheduledOperation.status.in_(
            (SimulationOperationStatus.PENDING, SimulationOperationStatus.PROCESSING)
        ),
    )
    return int(db.scalar(stmt) or 0) > 0


def _queue_limit(db: Session) -> int:
    row = simulation_config_service.get_row(db, create=False)
    if row is None:
        return max(1, int(settings.simulation_max_queued_operations))
    configured = (row.config or {}).get(
        "max_queued_operations",
        simulation_config_service.DEFAULT_SIMULATION_CONFIG["max_queued_operations"],
    )
    return max(1, min(int(configured), 2000))


def schedule_operation(
    db: Session,
    run_id: str,
    operation_type: SimulationOperationType,
    due_at: datetime | None = None,
    payload: dict[str, Any] | None = None,
    priority: int = 100,
) -> SimulationScheduledOperation | None:
    if count_pending_operations(db, run_id) >= _queue_limit(db):
        return None
    operation = SimulationScheduledOperation(
        id=new_id(),
        merchant_id=tenant_context.get_merchant_id(),
        run_id=run_id,
        operation_type=operation_type,
        status=SimulationOperationStatus.PENDING,
        due_at=due_at or utcnow(),
        priority=priority,
        payload=payload or {},
    )
    db.add(operation)
    db.flush()
    return operation


def claim_operation(
    db: Session,
    run_id: str,
    worker_id: str,
) -> SimulationScheduledOperation | None:
    stmt = (
        select(SimulationScheduledOperation)
        .where(
            SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id(),
            SimulationScheduledOperation.run_id == run_id,
            SimulationScheduledOperation.status == SimulationOperationStatus.PENDING,
            SimulationScheduledOperation.due_at <= utcnow(),
        )
        .order_by(
            sa.asc(SimulationScheduledOperation.priority),
            sa.asc(SimulationScheduledOperation.due_at),
            sa.asc(SimulationScheduledOperation.created_at),
        )
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    operation = db.scalar(stmt)
    if operation is None:
        return None
    operation.status = SimulationOperationStatus.PROCESSING
    operation.attempts += 1
    operation.locked_by = worker_id
    operation.locked_at = utcnow()
    db.flush()
    return operation


def highest_sequence(db: Session) -> int:
    value = db.scalar(
        select(func.max(FinancialEvent.sequence_number)).where(
            FinancialEvent.merchant_id == tenant_context.get_merchant_id()
        )
    )
    return int(value or 0)


def events_since(db: Session, sequence_number: int) -> int:
    return int(
        db.scalar(
            select(func.count(FinancialEvent.event_id)).where(
                FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
                FinancialEvent.sequence_number > sequence_number,
            )
        )
        or 0
    )


class OperationExecutor:
    def __init__(self, db: Session, run: Any, worker_id: str) -> None:
        self.db = db
        self.run = run
        self.worker_id = worker_id
        self.events = EventService()

    def execute(self, operation: SimulationScheduledOperation) -> None:
        handlers = {
            SimulationOperationType.CREATE_PAYMENT: self._create_payment,
            SimulationOperationType.AUTHORIZE_PAYMENT: self._authorize_payment,
            SimulationOperationType.CAPTURE_PAYMENT: self._capture_payment,
            SimulationOperationType.FAIL_PAYMENT: self._fail_payment,
            SimulationOperationType.CREATE_REFUND: self._create_refund,
            SimulationOperationType.PROCESS_REFUND: self._process_refund,
            SimulationOperationType.CREATE_SETTLEMENT: lambda op: self._create_settlement(op.payload),
            SimulationOperationType.PROCESS_SETTLEMENT: self._process_settlement,
            SimulationOperationType.CREATE_INVOICE: self._create_invoice,
            SimulationOperationType.PAY_INVOICE: self._pay_invoice,
            SimulationOperationType.OVERDUE_INVOICE: self._overdue_invoice,
            SimulationOperationType.CREATE_ADJUSTMENT: self._create_adjustment,
            SimulationOperationType.GENERATE_ANOMALY: self._generate_anomaly,
        }
        handler = handlers.get(operation.operation_type)
        if handler is None:
            raise APIError(422, "unsupported_operation", "The simulation operation type is not supported.")
        handler(operation)

    def _rng(self, operation: SimulationScheduledOperation) -> random.Random:
        return deterministic_rng(DEFAULT_SEED, "simulation_engine", self.run.id, operation.id)

    def _config(self) -> dict[str, Any]:
        return simulation_config_service.raw_config(self.db)

    def _record(self, event_type: str, entity_id: str, payload: dict[str, Any] | None = None) -> FinancialEvent:
        complete = {
            "run_id": self.run.id,
            "simulation": True,
            "worker_id": self.worker_id,
        }
        complete.update(payload or {})
        return self.events.record(
            self.db,
            event_type,
            entity_id,
            complete,
            simulation_run_id=self.run.id,
        )

    def _tag_event(
        self,
        event_type: str,
        entity_id: str,
        payload: dict[str, Any] | None = None,
    ) -> FinancialEvent | None:
        event = self.db.scalar(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
                FinancialEvent.event_type == event_type,
                FinancialEvent.entity_id == entity_id,
            )
            .order_by(desc(FinancialEvent.sequence_number))
            .limit(1)
        )
        if event is None:
            return None
        event.simulation_run_id = self.run.id
        complete = dict(event.payload or {})
        complete.update({"run_id": self.run.id, "simulation": True, "worker_id": self.worker_id})
        complete.update(payload or {})
        event.payload = complete
        outbox = self.db.scalar(select(EventOutbox).where(EventOutbox.event_id == event.event_id))
        if outbox is not None:
            outbox.simulation_run_id = self.run.id
            outbox.payload = complete
        return event

    def _rename_event(
        self,
        entity_id: str,
        current_type: str,
        target_type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        event = self.db.scalar(
            select(FinancialEvent)
            .where(
                FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
                FinancialEvent.event_type == current_type,
                FinancialEvent.entity_id == entity_id,
            )
            .order_by(desc(FinancialEvent.sequence_number))
            .limit(1)
        )
        if event is None:
            return
        event.event_type = target_type
        event.simulation_run_id = self.run.id
        complete = dict(event.payload or {})
        complete.update({"run_id": self.run.id, "simulation": True, "worker_id": self.worker_id})
        complete.update(payload or {})
        event.payload = complete
        outbox = self.db.scalar(select(EventOutbox).where(EventOutbox.event_id == event.event_id))
        if outbox is not None:
            outbox.event_type = target_type
            outbox.simulation_run_id = self.run.id
            outbox.payload = complete

    def _schedule(
        self,
        operation_type: SimulationOperationType,
        due_at: datetime,
        payload: dict[str, Any] | None = None,
        priority: int = 100,
    ) -> SimulationScheduledOperation | None:
        return schedule_operation(self.db, self.run.id, operation_type, due_at, payload, priority)

    def _transaction(self, transaction_id: str | None) -> Transaction | None:
        if not transaction_id:
            return None
        return self.db.scalar(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.merchant_id == tenant_context.get_merchant_id(),
            )
        )

    def _create_payment(self, operation: SimulationScheduledOperation) -> None:
        rng = self._rng(operation)
        config = self._config()
        amount = rng.randrange(
            int(config["min_amount_paise"]),
            int(config["max_amount_paise"]) + 1,
            100,
        )
        fee = (amount * 18) // 10_000 + rng.randrange(150, 900)
        tax_rate = int(config["tax_rates_bps"][0])
        gst = (fee * tax_rate) // 10_000
        methods = [str(item["method"]) for item in config["payment_methods"]]
        weights = [int(item["target_bps"]) for item in config["payment_methods"]]
        method = weighted_choice(rng, methods, weights)
        suffix = uuid4().hex[:12]
        transaction = TransactionService(self.db).create(
            TransactionCreate(
                payment_id=f"sim_pay_{suffix}",
                order_id=f"sim_ord_{suffix}",
                customer_reference=rng.choice(CUSTOMERS),
                amount_paise=amount,
                payment_method=PaymentMethod(method),
                payment_status=PaymentStatus.CREATED,
                fee_paise=fee,
                gst_paise=gst,
                data_source=DataSource.SIMULATION,
            )
        )
        self._tag_event(
            "payment.created",
            transaction.id,
            {"payment_id": transaction.payment_id, "amount_paise": amount, "payment_method": method},
        )
        self._schedule(
            SimulationOperationType.AUTHORIZE_PAYMENT,
            utcnow() + timedelta(milliseconds=250),
            {"transaction_id": transaction.id},
            priority=20,
        )

    def _authorize_payment(self, operation: SimulationScheduledOperation) -> None:
        transaction = self._transaction(operation.payload.get("transaction_id"))
        if transaction is None or transaction.payment_status != PaymentStatus.CREATED:
            return
        TransactionService(self.db).transition_status(transaction.id, PaymentStatus.AUTHORIZED)
        self._tag_event("payment.authorized", transaction.id, {"amount_paise": transaction.amount_paise})
        config = self._config()
        draw = self._rng(operation).randrange(10_000)
        success_bps = int(config["payment_success_bps"])
        failure_bps = int(config["payment_failure_bps"])
        if draw < success_bps:
            target = SimulationOperationType.CAPTURE_PAYMENT
        elif draw < success_bps + failure_bps:
            target = SimulationOperationType.FAIL_PAYMENT
        else:
            self._record(
                "payment.pending",
                transaction.id,
                {
                    "amount_paise": transaction.amount_paise,
                    "payment_method": transaction.payment_method.value,
                    "status": "pending_capture",
                },
            )
            return
        self._schedule(
            target,
            utcnow() + timedelta(milliseconds=400),
            {"transaction_id": transaction.id},
            priority=20,
        )

    def _capture_payment(self, operation: SimulationScheduledOperation) -> None:
        transaction = self._transaction(operation.payload.get("transaction_id"))
        if transaction is None or transaction.payment_status != PaymentStatus.AUTHORIZED:
            return
        TransactionService(self.db).transition_status(transaction.id, PaymentStatus.CAPTURED)
        self._tag_event("payment.captured", transaction.id, {"amount_paise": transaction.amount_paise})
        rng = self._rng(operation)
        config = self._config()
        transaction_payload = {"transaction_id": transaction.id}
        if rng.randrange(10_000) < int(config["refund_probability_bps"]):
            self._schedule(
                SimulationOperationType.CREATE_REFUND,
                utcnow() + timedelta(seconds=rng.uniform(2, 6)),
                transaction_payload,
                priority=80,
            )
        if rng.randrange(10_000) < 3400:
            self._schedule(
                SimulationOperationType.CREATE_SETTLEMENT,
                utcnow()
                + timedelta(
                    seconds=rng.uniform(
                        max(1, int(config["settlement_delay_seconds"]) - 3),
                        int(config["settlement_delay_seconds"]) + 4,
                    )
                ),
                transaction_payload,
                priority=90,
            )
        if rng.randrange(10_000) < int(config["invoice_probability_bps"]):
            self._schedule(
                SimulationOperationType.CREATE_INVOICE,
                utcnow() + timedelta(seconds=rng.uniform(3, 9)),
                transaction_payload,
                priority=90,
            )
        if rng.random() < 0.1:
            self._schedule(
                SimulationOperationType.CREATE_ADJUSTMENT,
                utcnow() + timedelta(seconds=rng.uniform(6, 14)),
                {},
                priority=95,
            )
        if rng.random() < 0.03:
            self._schedule(
                SimulationOperationType.GENERATE_ANOMALY,
                utcnow() + timedelta(seconds=rng.uniform(8, 20)),
                {"scenario": rng.choice(SCENARIOS), "transaction_id": transaction.id},
                priority=10,
            )

    def _fail_payment(self, operation: SimulationScheduledOperation) -> None:
        transaction = self._transaction(operation.payload.get("transaction_id"))
        if transaction is None or transaction.payment_status != PaymentStatus.AUTHORIZED:
            return
        TransactionService(self.db).transition_status(transaction.id, PaymentStatus.FAILED)
        self._tag_event("payment.failed", transaction.id, {"amount_paise": transaction.amount_paise})

    def _refund_totals(self, transaction_id: str) -> tuple[int, int]:
        rows = list(
            self.db.execute(
                select(Refund.refund_status, func.coalesce(func.sum(Refund.amount_paise), 0)).where(
                    Refund.merchant_id == tenant_context.get_merchant_id(),
                    Refund.transaction_id == transaction_id,
                    Refund.refund_status.in_((RefundStatus.PROCESSED, RefundStatus.PENDING)),
                ).group_by(Refund.refund_status)
            ).all()
        )
        values = {status: int(amount or 0) for status, amount in rows}
        return values.get(RefundStatus.PROCESSED, 0), values.get(RefundStatus.PENDING, 0)

    def _create_refund(self, operation: SimulationScheduledOperation) -> None:
        transaction = self._transaction(operation.payload.get("transaction_id"))
        if transaction is None or transaction.payment_status not in {
            PaymentStatus.CAPTURED,
            PaymentStatus.PARTIALLY_REFUNDED,
        }:
            return
        processed, pending = self._refund_totals(transaction.id)
        remaining = transaction.amount_paise - processed - pending
        if remaining <= 0:
            return
        rng = self._rng(operation)
        config = self._config()
        if rng.randrange(10_000) < int(config["full_refund_bps"]):
            amount = remaining
        else:
            lower = int(config["partial_refund_min_bps"])
            upper = int(config["partial_refund_max_bps"])
            amount = min(remaining, max(1, transaction.amount_paise * rng.randrange(lower, upper + 1) // 10_000))
        refund = RefundService(self.db).create(
            RefundCreate(
                transaction_id=transaction.id,
                refund_reference=f"SIMRFD-{uuid4().hex[:12]}",
                amount_paise=amount,
                refund_reason=rng.choice(REFUND_REASONS),
                refund_status=RefundStatus.PENDING,
                initiated_at=utcnow(),
                data_source=DataSource.SIMULATION,
            ),
            event_type="refund.created",
        )
        self._schedule(
            SimulationOperationType.PROCESS_REFUND,
            utcnow() + timedelta(seconds=rng.uniform(2, 8)),
            {
                "refund_id": refund.id,
                "should_fail": rng.randrange(10_000) < int(config["refund_failure_bps"]),
            },
            priority=70,
        )

    def _process_refund(self, operation: SimulationScheduledOperation) -> None:
        refund = self.db.scalar(
            select(Refund).where(
                Refund.id == operation.payload.get("refund_id"),
                Refund.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if refund is None or refund.refund_status != RefundStatus.PENDING:
            return
        if operation.payload.get("should_fail"):
            RefundService(self.db).transition_status(refund.id, RefundStatus.FAILED)
            self._tag_event("refund.failed", refund.id, {"amount_paise": refund.amount_paise})
            return
        RefundService(self.db).transition_status(refund.id, RefundStatus.PROCESSED)
        self._tag_event("refund.processed", refund.id, {"amount_paise": refund.amount_paise})
        processed, _ = self._refund_totals(refund.transaction_id)
        transaction = self._transaction(refund.transaction_id)
        if transaction is not None:
            target = (
                PaymentStatus.REFUNDED
                if processed >= transaction.amount_paise
                else PaymentStatus.PARTIALLY_REFUNDED
            )
            if target in {PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED}:
                transaction.payment_status = target
                self.db.flush()

    def _eligible_settlement_transactions(self, limit: int | None = None) -> list[Transaction]:
        selected_limit = int(limit or self._config()["settlement_batch_size"])
        allocated = select(SettlementItem.transaction_id).where(
            SettlementItem.merchant_id == tenant_context.get_merchant_id()
        )
        return list(
            self.db.scalars(
                select(Transaction)
                .where(
                    Transaction.merchant_id == tenant_context.get_merchant_id(),
                    Transaction.data_source == DataSource.SIMULATION,
                    Transaction.payment_status.in_(CAPTURED_STATUSES),
                    Transaction.id.not_in(allocated),
                )
                .order_by(sa.asc(Transaction.created_at), sa.asc(Transaction.id))
                .limit(selected_limit)
            ).all()
        )

    def _create_settlement(self, payload: dict[str, Any]) -> Settlement | None:
        transactions = self._eligible_settlement_transactions()
        if not transactions:
            return None
        config = self._config()
        rng = deterministic_rng(DEFAULT_SEED, "simulation_engine", self.run.id, "settlement", str(payload))
        gross = sum(transaction.amount_paise for transaction in transactions)
        fees = sum(transaction.fee_paise for transaction in transactions)
        gst = sum(transaction.gst_paise for transaction in transactions)
        refunds = 0
        refund_by_transaction: dict[str, int] = {}
        for transaction in transactions:
            processed, _ = self._refund_totals(transaction.id)
            refund_by_transaction[transaction.id] = processed
            refunds += processed
        expected = gross - refunds - fees - gst
        if expected < 0:
            return None
        discrepancy = 0
        if payload.get("discrepancy_paise"):
            discrepancy = min(int(payload["discrepancy_paise"]), expected)
        elif rng.randrange(10_000) < int(config["settlement_discrepancy_bps"]):
            discrepancy = min(expected, max(500, expected * int(config["settlement_discrepancy_bps"]) // 10_000))
        actual = expected - discrepancy
        settlement = SettlementService(self.db).create(
            SettlementCreate(
                settlement_reference=f"SIMSET-{uuid4().hex[:12]}",
                gross_amount_paise=gross,
                refund_amount_paise=refunds,
                fee_amount_paise=fees,
                gst_amount_paise=gst,
                adjustment_amount_paise=0,
                actual_payout_paise=actual,
                settlement_status=SettlementStatus.PENDING,
                utr_reference=f"SIMUTR{uuid4().hex[:12]}",
                settlement_date=utcnow(),
                data_source=DataSource.SIMULATION,
            )
        )
        self._tag_event(
            "settlement.created",
            settlement.id,
            {
                "expected_payout_paise": expected,
                "actual_payout_paise": actual,
                "transaction_count": len(transactions),
            },
        )
        for transaction in transactions:
            transaction_refund = refund_by_transaction[transaction.id]
            net = transaction.amount_paise - transaction.fee_paise - transaction.gst_paise - transaction_refund
            SettlementService(self.db).add_item(
                settlement.id,
                SettlementItemCreate(
                    transaction_id=transaction.id,
                    amount_paise=transaction.amount_paise,
                    fee_paise=transaction.fee_paise,
                    gst_paise=transaction.gst_paise,
                    refund_paise=transaction_refund,
                    net_amount_paise=net,
                ),
            )
        self._schedule(
            SimulationOperationType.PROCESS_SETTLEMENT,
            utcnow() + timedelta(seconds=rng.uniform(2, max(2, int(config["settlement_delay_seconds"]) - 2))),
            {
                "settlement_id": settlement.id,
                "should_fail": False,
                "preserve_discrepancy": bool(payload.get("discrepancy_paise")) or discrepancy > 0,
            },
            priority=60,
        )
        return settlement

    def _process_settlement(self, operation: SimulationScheduledOperation) -> None:
        settlement = self.db.scalar(
            select(Settlement).where(
                Settlement.id == operation.payload.get("settlement_id"),
                Settlement.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if settlement is None or settlement.settlement_status != SettlementStatus.PENDING:
            return
        service = SettlementService(self.db)
        service.transition_status(settlement.id, SettlementStatus.PROCESSING)
        self._tag_event(
            "settlement.processing",
            settlement.id,
            {"expected_payout_paise": settlement.expected_payout_paise},
        )
        if operation.payload.get("should_fail"):
            service.transition_status(settlement.id, SettlementStatus.FAILED)
            self._tag_event("settlement.failed", settlement.id, {})
            return
        if not operation.payload.get("preserve_discrepancy"):
            settlement.actual_payout_paise = settlement.expected_payout_paise
        self.db.flush()
        service.transition_status(settlement.id, SettlementStatus.COMPLETED)
        self._tag_event(
            "settlement.completed",
            settlement.id,
            {
                "expected_payout_paise": settlement.expected_payout_paise,
                "actual_payout_paise": settlement.actual_payout_paise,
            },
        )

    def _create_invoice(self, operation: SimulationScheduledOperation) -> None:
        rng = self._rng(operation)
        config = self._config()
        tax_rate = int(config["tax_rates_bps"][0])
        issued = utcnow()
        items = []
        for index in range(2):
            quantity = rng.randrange(1, 4)
            unit_price = rng.randrange(20_000, 120_000, 500)
            items.append(
                InvoiceItemCreate(
                    description=INVOICE_ITEMS[(index + rng.randrange(len(INVOICE_ITEMS))) % len(INVOICE_ITEMS)],
                    quantity=quantity,
                    unit_price_paise=unit_price,
                    tax_amount_paise=quantity * unit_price * tax_rate // 10_000,
                )
            )
        invoice = InvoiceService(self.db).create(
            InvoiceCreate(
                invoice_number=f"SIMINV-{uuid4().hex[:12]}",
                customer_reference=rng.choice(CUSTOMERS),
                items=items,
                invoice_status=InvoiceStatus.SENT,
                issued_at=issued,
                due_at=issued + timedelta(days=int(config["invoice_due_days"])),
                data_source=DataSource.SIMULATION,
            )
        )
        self._record(
            "invoice.created",
            invoice.id,
            {
                "invoice_number": invoice.invoice_number,
                "subtotal_paise": invoice.subtotal_paise,
                "tax_amount_paise": invoice.tax_amount_paise,
                "total_amount_paise": invoice.total_amount_paise,
            },
        )
        paid_bps = int(config["invoice_paid_bps"])
        overdue_bps = int(config["invoice_overdue_bps"])
        outcome = weighted_choice(
            rng,
            ("paid", "overdue", "open"),
            (paid_bps, overdue_bps, max(0, 10_000 - paid_bps - overdue_bps)),
        )
        if outcome == "open":
            return
        target = (
            SimulationOperationType.PAY_INVOICE if outcome == "paid" else SimulationOperationType.OVERDUE_INVOICE
        )
        self._schedule(
            target,
            utcnow() + timedelta(seconds=rng.uniform(3, 12)),
            {"invoice_id": invoice.id},
            priority=90,
        )

    def _invoice(self, invoice_id: str | None) -> Invoice | None:
        if not invoice_id:
            return None
        return self.db.scalar(
            select(Invoice).where(
                Invoice.id == invoice_id,
                Invoice.merchant_id == tenant_context.get_merchant_id(),
            )
        )

    def _pay_invoice(self, operation: SimulationScheduledOperation) -> None:
        invoice = self._invoice(operation.payload.get("invoice_id"))
        if invoice is None or invoice.invoice_status != InvoiceStatus.SENT:
            return
        paid_at = min(utcnow(), invoice.due_at)
        invoice.invoice_status = InvoiceStatus.PAID
        invoice.paid_at = paid_at
        self.db.flush()
        self._record(
            "invoice.paid",
            invoice.id,
            {"paid_at": paid_at.isoformat(), "total_amount_paise": invoice.total_amount_paise},
        )

    def _overdue_invoice(self, operation: SimulationScheduledOperation) -> None:
        invoice = self._invoice(operation.payload.get("invoice_id"))
        if invoice is None or invoice.invoice_status != InvoiceStatus.SENT:
            return
        now = utcnow()
        if invoice.due_at > now:
            invoice.issued_at = min(invoice.issued_at, now - timedelta(days=16))
            invoice.due_at = now - timedelta(days=1)
        invoice.invoice_status = InvoiceStatus.OVERDUE
        invoice.paid_at = None
        self.db.flush()
        self._record(
            "invoice.overdue",
            invoice.id,
            {"due_at": invoice.due_at.isoformat(), "total_amount_paise": invoice.total_amount_paise},
        )

    def _create_adjustment(self, operation: SimulationScheduledOperation) -> None:
        settlement = self.db.scalar(
            select(Settlement)
            .where(
                Settlement.merchant_id == tenant_context.get_merchant_id(),
                Settlement.data_source == DataSource.SIMULATION,
            )
            .order_by(desc(Settlement.created_at))
            .limit(1)
        )
        if settlement is None:
            return
        rng = self._rng(operation)
        signed_amount = rng.choice((-1, 1)) * rng.randrange(250, 4_000)
        adjustment = SettlementAdjustment(
            id=new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            settlement_id=settlement.id,
            adjustment_type=(
                AdjustmentType.FEE_CORRECTION if signed_amount > 0 else AdjustmentType.CHARGEBACK
            ),
            signed_amount_paise=signed_amount,
            reason="Simulated settlement reconciliation adjustment",
            reference=f"SIMADJ-{uuid4().hex[:12]}",
        )
        self.db.add(adjustment)
        settlement.adjustment_amount_paise += signed_amount
        settlement.expected_payout_paise = (
            settlement.gross_amount_paise
            - settlement.refund_amount_paise
            - settlement.fee_amount_paise
            - settlement.gst_amount_paise
            + settlement.adjustment_amount_paise
        )
        if settlement.expected_payout_paise < 0:
            settlement.expected_payout_paise = 0
        if settlement.settlement_status == SettlementStatus.COMPLETED:
            settlement.actual_payout_paise = settlement.expected_payout_paise
        self.db.flush()
        self._record(
            "adjustment.created",
            adjustment.id,
            {
                "settlement_id": settlement.id,
                "signed_amount_paise": signed_amount,
                "adjustment_type": adjustment.adjustment_type.value,
            },
        )

    def _alert(
        self,
        alert_type: AlertType,
        severity: AlertSeverity,
        title: str,
        description: str,
        entity_id: str,
    ) -> None:
        alert = AlertService(self.db).create(
            AlertCreate(
                alert_type=alert_type,
                severity=severity,
                title=title,
                description=description,
                entity_type="settlement" if alert_type == AlertType.SETTLEMENT_DISCREPANCY else "transaction",
                entity_id=entity_id,
                alert_status=AlertStatus.OPEN,
            )
        )
        self._record(
            "alert.created",
            alert.id,
            {"alert_type": alert.alert_type.value, "severity": alert.severity.value},
        )

    def _generate_anomaly(self, operation: SimulationScheduledOperation) -> None:
        scenario = operation.payload.get("scenario", "settlement_discrepancy")
        rng = self._rng(operation)
        if scenario not in SCENARIOS:
            scenario = "settlement_discrepancy"
        entity_id = ""
        if scenario == "settlement_discrepancy":
            settlement = self._create_settlement({"discrepancy_paise": rng.randrange(500, 5_000)})
            if settlement is None:
                return
            entity_id = settlement.id
            self._alert(
                AlertType.SETTLEMENT_DISCREPANCY,
                AlertSeverity.DANGER,
                "Settlement payout discrepancy",
                "Simulated actual payout is lower than the reconciled expected payout.",
                settlement.id,
            )
        elif scenario == "refund_spike":
            transaction = self._transaction(operation.payload.get("transaction_id"))
            if transaction is None:
                transaction = self.db.scalar(
                    select(Transaction)
                    .where(
                        Transaction.merchant_id == tenant_context.get_merchant_id(),
                        Transaction.data_source == DataSource.SIMULATION,
                        Transaction.payment_status.in_(CAPTURED_STATUSES),
                    )
                    .order_by(desc(Transaction.created_at))
                    .limit(1)
                )
            if transaction is None:
                return
            entity_id = transaction.id
            for index in range(3):
                self._schedule(
                    SimulationOperationType.CREATE_REFUND,
                    utcnow() + timedelta(seconds=index),
                    {"transaction_id": transaction.id},
                    priority=1,
                )
            self._alert(
                AlertType.REFUND_SPIKE,
                AlertSeverity.WARNING,
                "Refund spike detected",
                "Several refunds were queued for the same captured payment in a short window.",
                transaction.id,
            )
        else:
            transaction = self._transaction(operation.payload.get("transaction_id"))
            if transaction is None:
                transaction = self.db.scalar(
                    select(Transaction)
                    .where(
                        Transaction.merchant_id == tenant_context.get_merchant_id(),
                        Transaction.data_source == DataSource.SIMULATION,
                        Transaction.payment_status.in_(CAPTURED_STATUSES),
                        Transaction.id.not_in(
                            select(SettlementItem.transaction_id).where(
                                SettlementItem.merchant_id == tenant_context.get_merchant_id()
                            )
                        ),
                    )
                    .order_by(desc(Transaction.created_at))
                    .limit(1)
                )
            if transaction is None:
                return
            fee_delta = max(100, transaction.amount_paise * 5 // 1_000)
            transaction.fee_paise += fee_delta
            transaction.gst_paise += fee_delta * 18 // 100
            self.db.flush()
            entity_id = transaction.id
            self._alert(
                AlertType.FEE_VARIANCE,
                AlertSeverity.WARNING,
                "Processing fee variance",
                "Simulated processing fee exceeded the deterministic baseline for this payment.",
                transaction.id,
            )
        self._record(
            "anomaly.generated",
            entity_id,
            {"scenario": scenario},
        )
