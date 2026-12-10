import csv
import io
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import Response
from sqlalchemy import event, select

from app.core.config import settings
from app.core.enums import (
    DataSource,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
)
from app.models import (
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    Merchant,
    Refund,
    Settlement,
    SettlementItem,
    Transaction,
)
from app.services.financial import utcnow
from app.services.refund_intelligence import RefundIntelligenceService
from app.services.simulation.operations import OperationExecutor

IST = ZoneInfo("Asia/Kolkata")
SUMMARY_URL = "/api/v1/refunds/summary"
TRENDS_URL = "/api/v1/refunds/trends"
REASONS_URL = "/api/v1/refunds/reasons"
FAILURES_URL = "/api/v1/refunds/failures"
AGING_URL = "/api/v1/refunds/aging"
EXPLORER_URL = "/api/v1/refunds/explorer"
EXPORT_URL = "/api/v1/refunds/export"
ELIGIBILITY_URL = "/api/v1/refunds/eligibility"
TRANSACTION_ELIGIBILITY_URL = "/api/v1/transactions/{payment_id}/refund-eligibility"
LEGACY_REFUNDS_URL = "/api/v1/refunds"


@pytest.fixture()
def isolated_merchant(test_session_factory, monkeypatch):
    suffix = uuid4().hex[:10]
    merchant_id = f"merchant-ri-{suffix}"
    monkeypatch.setattr(settings, "demo_merchant_id", merchant_id)
    monkeypatch.setattr(settings, "demo_merchant_code", f"RI-{suffix}")
    with test_session_factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Fixture Demo Merchant",
                slug=f"fixture-demo-{suffix}",
                merchant_code=f"RI-{suffix}",
                business_name="Fixture Demo Merchant",
                business_category="Retail Commerce",
                email=f"demo-{suffix}@finsight.local",
                currency="INR",
                timezone="Asia/Kolkata",
                status=MerchantStatus.ACTIVE,
            )
        )
        db.commit()
    yield merchant_id


@pytest.fixture()
def db(test_session_factory):
    with test_session_factory() as session:
        try:
            yield session
        finally:
            session.rollback()


def _suffix() -> str:
    return uuid4().hex[:8]


def _window(**extra: object) -> dict[str, object]:
    today = utcnow().astimezone(IST).date()
    return {
        "range": "custom",
        "start_date": (today - timedelta(days=5)).isoformat(),
        "end_date": (today + timedelta(days=5)).isoformat(),
        **extra,
    }


def _tx(
    db,
    *,
    suffix: str,
    amount: int,
    status: PaymentStatus = PaymentStatus.CAPTURED,
    created_at=None,
    merchant_id: str | None = None,
    payment_id: str | None = None,
    order_id: str | None = None,
    customer_reference: str | None = None,
    method: PaymentMethod = PaymentMethod.UPI,
) -> Transaction:
    moment = created_at or utcnow() - timedelta(days=1)
    transaction = Transaction(
        id=f"tx-ri-{suffix}",
        merchant_id=merchant_id or settings.demo_merchant_id,
        payment_id=payment_id or f"pay-ri-{suffix}",
        order_id=order_id or f"ord-ri-{suffix}",
        customer_reference=customer_reference or f"cust-ri-{suffix}",
        amount_paise=amount,
        currency="INR",
        payment_method=method,
        payment_status=status,
        fee_paise=100,
        gst_paise=18,
        captured_at=moment,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


def _refund(
    db,
    transaction: Transaction,
    *,
    suffix: str,
    amount: int,
    status: RefundStatus = RefundStatus.PENDING,
    reason: str = "Customer requested cancellation",
    refund_type: str | None = None,
    failure_reason: str | None = None,
    initiated_at=None,
    processed_at=None,
    status_updated_at=None,
    reference: str | None = None,
    idempotency_key: str | None = None,
    request_hash: str | None = None,
) -> Refund:
    initiated = initiated_at or transaction.created_at + timedelta(minutes=10)
    refund = Refund(
        id=f"refund-ri-{suffix}",
        merchant_id=transaction.merchant_id,
        transaction_id=transaction.id,
        refund_reference=reference or f"RFND-RI-{suffix}",
        amount_paise=amount,
        refund_status=status,
        refund_reason=reason,
        failure_reason=failure_reason,
        refund_type=refund_type,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        initiated_at=initiated,
        processed_at=processed_at,
        status_updated_at=status_updated_at or (processed_at or initiated),
        created_at=initiated,
        data_source=DataSource.SYNTHETIC,
    )
    db.add(refund)
    db.commit()
    db.refresh(refund)
    return refund


def _settlement(
    db,
    transaction: Transaction,
    *,
    suffix: str,
    refund_paise: int,
    processed_at,
    status: SettlementStatus = SettlementStatus.COMPLETED,
) -> tuple[Settlement, SettlementItem]:
    updated = processed_at + timedelta(hours=1)
    settlement = Settlement(
        id=f"settle-ri-{suffix}",
        merchant_id=transaction.merchant_id,
        settlement_reference=f"SET-RI-{suffix}",
        gross_amount_paise=transaction.amount_paise,
        refund_amount_paise=refund_paise,
        fee_amount_paise=transaction.fee_paise,
        gst_amount_paise=transaction.gst_paise,
        adjustment_amount_paise=0,
        expected_payout_paise=max(0, transaction.amount_paise - refund_paise - transaction.fee_paise - transaction.gst_paise),
        actual_payout_paise=max(0, transaction.amount_paise - refund_paise - transaction.fee_paise - transaction.gst_paise),
        settlement_status=status,
        utr_reference=f"UTR-RI-{suffix}",
        settlement_date=updated,
        created_at=processed_at + timedelta(minutes=30),
        updated_at=updated,
        data_source=DataSource.SYNTHETIC,
    )
    db.add(settlement)
    db.flush()
    item = SettlementItem(
        id=f"item-ri-{suffix}",
        merchant_id=transaction.merchant_id,
        settlement_id=settlement.id,
        transaction_id=transaction.id,
        amount_paise=transaction.amount_paise,
        fee_paise=transaction.fee_paise,
        gst_paise=transaction.gst_paise,
        refund_paise=refund_paise,
        net_amount_paise=max(0, transaction.amount_paise - refund_paise - transaction.fee_paise - transaction.gst_paise),
        created_at=processed_at + timedelta(minutes=30),
    )
    db.add(item)
    db.commit()
    db.refresh(settlement)
    db.refresh(item)
    return settlement, item


def _invoice(db, transaction: Transaction, suffix: str) -> tuple[Invoice, InvoiceAllocation]:
    invoice = Invoice(
        id=f"invoice-ri-{suffix}",
        merchant_id=transaction.merchant_id,
        invoice_number=f"INV-RI-{suffix}",
        customer_reference=transaction.customer_reference,
        customer_email="customer@example.test",
        gstin="27AAPFU0939F1ZV",
        subtotal_paise=transaction.amount_paise,
        discount_paise=0,
        tax_amount_paise=0,
        total_amount_paise=transaction.amount_paise,
        invoice_status=InvoiceStatus.PAID,
        issued_at=transaction.created_at,
        due_at=transaction.created_at + timedelta(days=7),
        paid_at=transaction.created_at + timedelta(days=1),
        data_source=DataSource.SYNTHETIC,
        created_at=transaction.created_at,
        updated_at=transaction.created_at,
    )
    db.add(invoice)
    db.flush()
    allocation = InvoiceAllocation(
        id=f"alloc-ri-{suffix}",
        merchant_id=transaction.merchant_id,
        invoice_id=invoice.id,
        transaction_id=transaction.id,
        amount_paise=transaction.amount_paise,
        payment_reference=transaction.payment_id,
        payment_method=PaymentMethod.UPI.value,
        idempotency_key=f"alloc-ri-{suffix}",
        data_source=DataSource.SYNTHETIC,
        created_at=transaction.created_at,
        updated_at=transaction.created_at,
    )
    db.add(allocation)
    db.commit()
    db.refresh(invoice)
    db.refresh(allocation)
    return invoice, allocation


def _create_payload(
    transaction: Transaction,
    *,
    amount: int,
    reference: str,
    status: RefundStatus = RefundStatus.PENDING,
    idempotency_key: str | None = None,
    refund_type: str | None = None,
) -> dict[str, object]:
    moment = utcnow()
    payload: dict[str, object] = {
        "transaction_id": transaction.id,
        "refund_reference": reference,
        "amount_paise": amount,
        "refund_reason": "Customer requested cancellation",
        "refund_status": status.value,
        "initiated_at": moment.isoformat(),
        "processed_at": moment.isoformat() if status == RefundStatus.PROCESSED else None,
        "data_source": "synthetic",
    }
    if idempotency_key is not None:
        payload["idempotency_key"] = idempotency_key
    if refund_type is not None:
        payload["refund_type"] = refund_type
    return payload


def test_summary_calculations_and_cohorts(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    processed_at = utcnow() - timedelta(hours=2)
    _refund(
        db,
        tx,
        suffix=f"{suffix}-p",
        amount=30_000,
        status=RefundStatus.PROCESSED,
        initiated_at=processed_at - timedelta(hours=1),
        processed_at=processed_at,
    )
    _refund(db, tx, suffix=f"{suffix}-pending", amount=20_000, status=RefundStatus.PENDING)
    _refund(db, tx, suffix=f"{suffix}-failed", amount=10_000, status=RefundStatus.FAILED)

    response = client.get(SUMMARY_URL, params=_window())
    assert response.status_code == 200
    body = response.json()
    assert body["cohort"]["timezone"] == "Asia/Kolkata"
    assert body["date_basis"] == "created_at"
    assert body["rate_basis"] == "amount"
    assert body["kpis"]["processed_refund_amount_paise"] == 30_000
    assert body["kpis"]["processed_refund_count"] == 1
    assert body["kpis"]["pending_refund_amount_paise"] == 20_000
    assert body["kpis"]["refund_rate_bps"] == 3_000
    metrics = body["metrics"]
    assert metrics["request_count"] == 3
    assert metrics["failed_refund_count"] == 1
    assert metrics["failed_refund_amount_paise"] == 10_000
    assert metrics["full_refund_count"] == 0
    assert metrics["partial_refund_count"] == 3
    assert metrics["average_processed_refund_amount_paise"] == 30_000
    assert metrics["average_processing_duration_seconds"] == 3_600
    assert metrics["unique_refunded_payment_count"] == 1
    assert metrics["settlement_deduction_count"] == 0
    assert metrics["net_captured_revenue_paise"] == 70_000

    processed_response = client.get(
        SUMMARY_URL,
        params=_window(date_basis="processed_at", rate_basis="count"),
    )
    processed_body = processed_response.json()
    assert processed_body["metrics"]["request_count"] == 1
    assert processed_body["metrics"]["pending_refund_amount_paise"] == 0
    assert processed_body["metrics"]["count_refund_rate_bps"] == 10_000
    assert processed_body["kpis"]["refund_rate_bps"] == 10_000


def test_summary_processed_pending_failed_cohorts(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=50_000)
    processed_at = utcnow() - timedelta(hours=3)
    _refund(
        db,
        tx,
        suffix=f"{suffix}-processed",
        amount=15_000,
        status=RefundStatus.PROCESSED,
        processed_at=processed_at,
        initiated_at=processed_at - timedelta(minutes=30),
    )
    failed = _refund(
        db,
        tx,
        suffix=f"{suffix}-failed",
        amount=7_000,
        status=RefundStatus.FAILED,
        failure_reason="Gateway timeout",
    )
    body = client.get(SUMMARY_URL, params=_window(refund_status="failed")).json()
    assert body["metrics"]["request_count"] == 1
    assert body["metrics"]["failed_refund_count"] == 1
    assert body["kpis"]["processed_refund_amount_paise"] == 0
    assert body["metrics"]["net_captured_revenue_paise"] == 50_000
    assert failed.failure_reason == "Gateway timeout"


def test_full_partial_counts_and_zero_denominator(client, db, isolated_merchant):
    empty = client.get(SUMMARY_URL, params=_window()).json()
    assert empty["metrics"]["request_count"] == 0
    assert empty["kpis"]["refund_rate_bps"] == 0
    assert empty["metrics"]["average_processing_duration_seconds"] == 0
    full_tx = _tx(db, suffix=f"{_suffix()}-full", amount=40_000)
    full_at = utcnow() - timedelta(hours=1)
    _refund(
        db,
        full_tx,
        suffix=f"{_suffix()}-full",
        amount=40_000,
        status=RefundStatus.PROCESSED,
        refund_type="full",
        initiated_at=full_at - timedelta(minutes=5),
        processed_at=full_at,
    )
    partial_tx = _tx(db, suffix=f"{_suffix()}-partial", amount=80_000)
    partial_at = utcnow() - timedelta(hours=1)
    _refund(
        db,
        partial_tx,
        suffix=f"{_suffix()}-partial",
        amount=20_000,
        status=RefundStatus.PROCESSED,
        refund_type="partial",
        initiated_at=partial_at - timedelta(minutes=5),
        processed_at=partial_at,
    )
    metrics = client.get(SUMMARY_URL, params=_window()).json()["metrics"]
    assert metrics["full_refund_count"] == 1
    assert metrics["partial_refund_count"] == 1
    assert metrics["refund_rate_bps"] > 0


def test_trends_reconcile_with_summary(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    first = utcnow() - timedelta(days=2)
    second = utcnow() - timedelta(days=1)
    _refund(
        db,
        tx,
        suffix=f"{suffix}-a",
        amount=10_000,
        status=RefundStatus.PROCESSED,
        initiated_at=first - timedelta(minutes=10),
        processed_at=first,
    )
    _refund(
        db,
        tx,
        suffix=f"{suffix}-b",
        amount=5_000,
        status=RefundStatus.PENDING,
        initiated_at=second,
    )
    params = _window(granularity="day")
    summary = client.get(SUMMARY_URL, params=params).json()
    trends = client.get(TRENDS_URL, params=params).json()
    assert trends["granularity"] == "day"
    points = trends["points"]
    assert sum(point["processed_refund_amount_paise"] for point in points) == summary["kpis"]["processed_refund_amount_paise"]
    assert sum(point["request_count"] for point in points) == summary["metrics"]["request_count"]
    assert sum(point["processed_refund_count"] for point in points) == summary["kpis"]["processed_refund_count"]
    assert sum(point["pending_refund_count"] for point in points) == 1
    assert any(point["amount_refund_rate_bps"] >= 0 for point in points)


def test_reasons_failures_and_aging(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=200_000, method=PaymentMethod.CREDIT_CARD)
    processed_at = utcnow() - timedelta(hours=1)
    _refund(
        db,
        tx,
        suffix=f"{suffix}-reason",
        amount=25_000,
        status=RefundStatus.PROCESSED,
        reason="Duplicate payment",
        initiated_at=processed_at - timedelta(minutes=20),
        processed_at=processed_at,
    )
    _refund(
        db,
        tx,
        suffix=f"{suffix}-blank",
        amount=12_000,
        status=RefundStatus.PROCESSED,
        reason="   ",
        processed_at=processed_at,
    )
    _refund(
        db,
        tx,
        suffix=f"{suffix}-failure",
        amount=8_000,
        status=RefundStatus.FAILED,
        failure_reason="Insufficient balance",
    )
    _refund(
        db,
        tx,
        suffix=f"{suffix}-old",
        amount=9_000,
        status=RefundStatus.PENDING,
        initiated_at=utcnow() - timedelta(days=4),
    )
    reasons = client.get(REASONS_URL, params=_window()).json()
    labels = {item["label"]: item for item in reasons["items"]}
    assert "Duplicate payment" in labels
    assert labels["Duplicate payment"]["payment_methods"][0]["payment_method"] == "Credit Card"
    assert "Refund reason not recorded" in labels

    failures = client.get(FAILURES_URL, params=_window()).json()
    assert failures["total_failed_count"] == 1
    assert failures["failed_amount_paise"] == 8_000
    assert failures["items"][0]["label"] == "Insufficient balance"
    assert failures["recent_failed"][0]["payment_id"] == tx.payment_id

    aging = client.get(AGING_URL, params=_window()).json()
    assert aging["pending_count"] == 1
    assert aging["buckets"][-1]["key"] == "gt_3d"
    assert aging["buckets"][-1]["count"] == 1
    assert aging["oldest_refund_id"] == f"refund-ri-{suffix}-old"


def test_explorer_filters_sorting_and_pagination(client, db, isolated_merchant):
    suffix = _suffix()
    tx1 = _tx(db, suffix=f"{suffix}-1", amount=100_000, order_id=f"ord-ri-{suffix}-1")
    tx2 = _tx(db, suffix=f"{suffix}-2", amount=200_000, order_id=f"ord-ri-{suffix}-2")
    _refund(
        db,
        tx1,
        suffix=f"{suffix}-a",
        amount=10_000,
        status=RefundStatus.PROCESSED,
        refund_type="partial",
        reason="Duplicate payment",
    )
    _refund(
        db,
        tx1,
        suffix=f"{suffix}-b",
        amount=20_000,
        status=RefundStatus.PENDING,
        refund_type="partial",
        reason="Duplicate payment",
    )
    _refund(
        db,
        tx2,
        suffix=f"{suffix}-c",
        amount=30_000,
        status=RefundStatus.FAILED,
        refund_type="partial",
        reason="Product returned",
        failure_reason="Validation failed",
    )

    all_rows = client.get(EXPLORER_URL, params=_window()).json()
    assert all_rows["total"] == 3
    assert all_rows["page_size"] == 50
    row_keys = set(all_rows["items"][0])
    for field in (
        "captured_amount_paise",
        "previously_refunded_paise",
        "remaining_refundable_paise",
        "processing_duration_seconds",
        "deduction_status",
        "payment_method",
        "settlement_references",
    ):
        assert field in row_keys

    filtered = client.get(EXPLORER_URL, params=_window(payment_id=tx1.payment_id)).json()
    assert filtered["total"] == 2
    status_filtered = client.get(EXPLORER_URL, params=_window(refund_status="pending")).json()
    assert status_filtered["total"] == 1
    amount_filtered = client.get(EXPLORER_URL, params=_window(min_amount_paise=25_000)).json()
    assert amount_filtered["total"] == 1
    type_filtered = client.get(EXPLORER_URL, params=_window(refund_type="partial")).json()
    assert type_filtered["total"] == 3
    reason_filtered = client.get(EXPLORER_URL, params=_window(reason="Product")).json()
    assert reason_filtered["total"] == 1
    search_filtered = client.get(EXPLORER_URL, params=_window(search=f"refund-ri-{suffix}-c")).json()
    assert search_filtered["total"] == 1

    ascending = client.get(
        EXPLORER_URL,
        params=_window(sort_by="amount_paise", sort_order="asc"),
    ).json()
    assert [item["amount_paise"] for item in ascending["items"]] == [10_000, 20_000, 30_000]
    descending = client.get(
        EXPLORER_URL,
        params=_window(sort_by="amount_paise", sort_order="desc"),
    ).json()
    assert [item["amount_paise"] for item in descending["items"]] == [30_000, 20_000, 10_000]
    page1 = client.get(EXPLORER_URL, params=_window(page=1, page_size=2, sort_by="amount_paise", sort_order="asc")).json()
    page2 = client.get(EXPLORER_URL, params=_window(page=2, page_size=2, sort_by="amount_paise", sort_order="asc")).json()
    assert len(page1["items"]) == 2
    assert len(page2["items"]) == 1
    assert page1["total_pages"] == 2
    assert client.get(EXPLORER_URL, params=_window(deduction_status="deducted_current")).json()["total"] == 0


def test_eligibility_endpoints(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    processed_at = utcnow() - timedelta(hours=1)
    _refund(
        db,
        tx,
        suffix=f"{suffix}-p",
        amount=30_000,
        status=RefundStatus.PROCESSED,
        processed_at=processed_at,
        initiated_at=processed_at - timedelta(minutes=5),
    )
    _refund(db, tx, suffix=f"{suffix}-pending", amount=20_000, status=RefundStatus.PENDING)

    body = client.get(f"{ELIGIBILITY_URL}/{tx.payment_id}").json()
    assert body.get("captured_amount_paise") == 100_000, body
    assert body["processed_refund_amount_paise"] == 30_000
    assert body["active_pending_reservation_paise"] == 20_000
    assert body["available_refund_amount_paise"] == 50_000
    assert body["eligible"] is True
    alias = client.get(TRANSACTION_ELIGIBILITY_URL.format(payment_id=tx.payment_id)).json()
    assert alias["available_refund_amount_paise"] == 50_000

    full_tx = _tx(db, suffix=f"{suffix}-full", amount=50_000, status=PaymentStatus.REFUNDED)
    _refund(
        db,
        full_tx,
        suffix=f"{suffix}-full",
        amount=50_000,
        status=RefundStatus.PROCESSED,
        processed_at=utcnow(),
    )
    full_body = client.get(f"{ELIGIBILITY_URL}/{full_tx.payment_id}").json()
    assert full_body["available_refund_amount_paise"] == 0
    assert full_body["eligible"] is False
    assert client.get(f"{ELIGIBILITY_URL}/missing-payment").status_code == 404


def test_create_partial_and_full_refunds(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    partial_payload = _create_payload(
        tx,
        amount=30_000,
        reference=f"RFND-RI-CREATE-{suffix}-P",
        status=RefundStatus.PROCESSED,
        idempotency_key=f"idem-{suffix}-p",
    )
    partial_response = client.post(LEGACY_REFUNDS_URL, json=partial_payload)
    assert partial_response.status_code == 201, partial_response.text
    partial_id = partial_response.json()["id"]
    partial = db.get(Refund, partial_id)
    assert partial.refund_type == "partial"
    assert partial.data_source == DataSource.SYNTHETIC
    assert partial.status_updated_at == partial.initiated_at
    db.expire_all()
    assert db.get(Transaction, tx.id).payment_status == PaymentStatus.PARTIALLY_REFUNDED

    full_payload = _create_payload(
        tx,
        amount=70_000,
        reference=f"RFND-RI-CREATE-{suffix}-F",
        status=RefundStatus.PROCESSED,
        idempotency_key=f"idem-{suffix}-f",
    )
    full_response = client.post(LEGACY_REFUNDS_URL, json=full_payload)
    assert full_response.status_code == 201, full_response.text
    full = db.get(Refund, full_response.json()["id"])
    assert full.refund_type == "full"
    db.expire_all()
    assert db.get(Transaction, tx.id).payment_status == PaymentStatus.REFUNDED
    events = client.get(f"/api/v1/refunds/{full.id}/timeline").json()
    assert any(item["event_type"] == "refund.processed" for item in events["items"])


def test_create_emits_refund_created_event(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=50_000)
    response = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(
            tx,
            amount=10_000,
            reference=f"RFND-RI-EVENT-{suffix}",
            idempotency_key=f"idem-event-{suffix}",
        ),
    )
    assert response.status_code == 201, response.text
    refund_id = response.json()["id"]
    types = {
        item["event_type"]
        for item in client.get(f"{LEGACY_REFUNDS_URL}/{refund_id}/timeline").json()["items"]
        if item["source"] == "persisted_event"
    }
    assert "refund.created" in types
    assert "refund.pending" not in types


def test_simulation_refund_creates_refund_created_event(db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=50_000)
    executor = OperationExecutor(db, SimpleNamespace(id=f"simrun-ri-{suffix}"), "worker-ri")
    executor._schedule = lambda *args, **kwargs: None
    executor._create_refund(SimpleNamespace(id=f"op-ri-{suffix}", payload={"transaction_id": tx.id}))
    db.commit()

    refund = db.scalars(select(Refund).where(Refund.transaction_id == tx.id)).first()
    assert refund is not None
    event = db.scalars(
        select(FinancialEvent).where(
            FinancialEvent.entity_id == refund.id,
            FinancialEvent.event_type == "refund.created",
        )
    ).first()
    assert event is not None


def test_over_refund_rejection(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=50_000)
    response = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(
            tx,
            amount=60_000,
            reference=f"RFND-RI-OVER-{suffix}",
            idempotency_key=f"idem-{suffix}-over",
        ),
    )
    assert response.status_code == 409
    assert response.json()["error"] == "refund_exceeds_captured_amount"
    assert db.scalar(select(Refund).where(Refund.merchant_id == isolated_merchant)) is None


def test_available_amount_rejection_after_reservation(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    first = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(tx, amount=60_000, reference=f"RFND-RI-RESERVE-{suffix}"),
    )
    assert first.status_code == 201, first.text
    second = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(
            tx,
            amount=50_000,
            reference=f"RFND-RI-RESERVE-{suffix}-B",
            idempotency_key=f"idem-reserve-{suffix}",
        ),
    )
    assert second.status_code == 409
    assert second.json()["error"] == "refund_exceeds_available_amount"


def test_full_refund_amount_validation(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    payload = _create_payload(
        tx,
        amount=10_000,
        reference=f"RFND-RI-FULLVAL-{suffix}",
        refund_type="full",
        idempotency_key=f"idem-fullval-{suffix}",
    )
    response = client.post(LEGACY_REFUNDS_URL, json=payload)
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_full_refund_amount"


def test_duplicate_refund_reference(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    payload = _create_payload(tx, amount=10_000, reference=f"RFND-RI-DUP-{suffix}")
    first = client.post(LEGACY_REFUNDS_URL, json=payload)
    assert first.status_code == 201, first.text
    second = client.post(LEGACY_REFUNDS_URL, json=payload)
    assert second.status_code == 409
    assert second.json()["error"] == "duplicate_refund_reference"


def test_idempotent_replay_and_conflict(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    payload = _create_payload(
        tx,
        amount=10_000,
        reference=f"RFND-RI-IDEM-{suffix}",
        idempotency_key=f"idem-{suffix}",
    )
    first = client.post(LEGACY_REFUNDS_URL, json=payload)
    assert first.status_code == 201, first.text
    replay = client.post(LEGACY_REFUNDS_URL, json=payload)
    assert replay.status_code == 201
    assert replay.json()["id"] == first.json()["id"]
    changed = dict(payload)
    changed["amount_paise"] = 20_000
    changed["refund_reference"] = f"RFND-RI-IDEM-{suffix}-B"
    conflict_response = client.post(LEGACY_REFUNDS_URL, json=changed)
    assert conflict_response.status_code == 409
    assert conflict_response.json()["error"] == "idempotency_conflict"
    matches = db.scalars(
        select(Refund).where(
            Refund.merchant_id == isolated_merchant,
            Refund.idempotency_key == f"idem-{suffix}",
        )
    ).all()
    assert len(matches) == 1


def test_concurrent_refund_requests_cannot_exceed_available_amount(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    payloads = [
        _create_payload(
            tx,
            amount=60_000,
            reference=f"RFND-RI-CONC-{suffix}-{index}",
            idempotency_key=f"idem-conc-{suffix}-{index}",
        )
        for index in range(2)
    ]
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda payload: client.post(LEGACY_REFUNDS_URL, json=payload), payloads))
    assert sorted(response.status_code for response in responses) == [201, 409], [response.text for response in responses]
    rows = db.scalars(
        select(Refund).where(Refund.merchant_id == isolated_merchant, Refund.transaction_id == tx.id)
    ).all()
    assert len(rows) == 1
    assert sum(row.amount_paise for row in rows) <= 100_000


def test_concurrent_idempotent_requests_create_one_refund(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    payload = _create_payload(
        tx,
        amount=10_000,
        reference=f"RFND-RI-IDEM-CONC-{suffix}",
        idempotency_key=f"idem-conc-same-{suffix}",
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.post(LEGACY_REFUNDS_URL, json=payload), range(4)))
    assert [response.status_code for response in responses] == [201] * 4, [response.text for response in responses]
    assert len({response.json()["id"] for response in responses}) == 1
    rows = db.scalars(
        select(Refund).where(Refund.merchant_id == isolated_merchant, Refund.idempotency_key == payload["idempotency_key"])
    ).all()
    assert len(rows) == 1


def test_process_pending_to_processed(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    created = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(tx, amount=30_000, reference=f"RFND-RI-PROC-{suffix}"),
    )
    assert created.status_code == 201, created.text
    refund_id = created.json()["id"]
    response = client.post(f"{LEGACY_REFUNDS_URL}/{refund_id}/process")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["refund_status"] == "processed"
    assert body["payment_status"] == "Partially Refunded"
    assert body["event_type"] == "refund.processed"
    assert body["refund_type"] == "partial"
    assert db.get(Refund, refund_id).status_updated_at is not None
    events = client.get(f"/api/v1/refunds/{refund_id}/timeline").json()
    persisted = [item for item in events["items"] if item["source"] == "persisted_event"]
    assert any(item["event_type"] == "refund.processed" for item in persisted)
    assert '"transaction_id"' in next(item["description"] for item in persisted if item["event_type"] == "refund.processed")


def test_fail_pending_releases_reservation(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    created = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(tx, amount=40_000, reference=f"RFND-RI-FAIL-{suffix}"),
    )
    assert created.status_code == 201, created.text
    refund_id = created.json()["id"]
    response = client.post(
        f"{LEGACY_REFUNDS_URL}/{refund_id}/fail",
        json={"failure_reason": "Customer cancelled the request"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["refund_status"] == "failed"
    assert body["failure_reason"] == "Customer cancelled the request"
    assert "refund.reservation_released" in body["event_types"]
    assert "refund.failed" in body["event_types"]
    failure = client.get(FAILURES_URL, params=_window()).json()
    assert failure["items"][0]["label"] == "Customer cancelled the request"
    assert client.get(f"{ELIGIBILITY_URL}/{tx.payment_id}").json()["available_refund_amount_paise"] == 100_000


def test_no_double_processing(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    created = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(tx, amount=25_000, reference=f"RFND-RI-DBL-{suffix}"),
    )
    refund_id = created.json()["id"]
    first = client.post(f"{LEGACY_REFUNDS_URL}/{refund_id}/process")
    assert first.status_code == 200
    second = client.post(f"{LEGACY_REFUNDS_URL}/{refund_id}/process")
    assert second.status_code == 409
    assert second.json()["error"] == "invalid_refund_transition"

    fail_created = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(
            tx,
            amount=10_000,
            reference=f"RFND-RI-DBL-FAIL-{suffix}",
            idempotency_key=f"idem-dbl-fail-{suffix}",
        ),
    )
    fail_id = fail_created.json()["id"]
    assert client.post(f"{LEGACY_REFUNDS_URL}/{fail_id}/fail").status_code == 200
    assert client.post(f"{LEGACY_REFUNDS_URL}/{fail_id}/fail").status_code == 409


def test_settlement_deduction_derivation(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    processed_at = utcnow() - timedelta(hours=3)
    refund = _refund(
        db,
        tx,
        suffix=suffix,
        amount=40_000,
        status=RefundStatus.PROCESSED,
        refund_type="partial",
        initiated_at=processed_at - timedelta(minutes=30),
        processed_at=processed_at,
    )
    _settlement(db, tx, suffix=suffix, refund_paise=40_000, processed_at=processed_at)

    summary = client.get(SUMMARY_URL, params=_window()).json()
    assert summary["metrics"]["settlement_deduction_count"] == 1
    assert summary["metrics"]["unallocated_deduction_count"] == 0
    explorer = client.get(EXPLORER_URL, params=_window()).json()["items"][0]
    assert explorer["deduction_status"] == "deducted_current"
    assert explorer["deducted_amount_paise"] == 40_000
    assert explorer["settlement_references"]

    settlements = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/settlements").json()
    assert settlements["total"] == 1
    assert settlements["items"][0]["deduction_amount_paise"] == 40_000
    assert settlements["items"][0]["duplicate_prevention_evidence"] is True
    impact = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/financial-impact").json()
    assert impact["settlement_deduction_paise"] == 40_000
    assert impact["estimated_future_deduction_paise"] == 0


def test_invoice_linkage_and_evidence(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=90_000)
    invoice, allocation = _invoice(db, tx, suffix)
    refund = _refund(
        db,
        tx,
        suffix=suffix,
        amount=20_000,
        status=RefundStatus.PROCESSED,
        processed_at=utcnow() - timedelta(hours=1),
    )
    body = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/invoice").json()
    assert body["invoice"]["invoice_number"] == invoice.invoice_number
    assert body["allocations"][0]["id"] == allocation.id
    assert body["allocations"][0]["refunded_amount_paise"] == 20_000
    assert db.get(Invoice, invoice.id).invoice_status == InvoiceStatus.PAID

    evidence = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/evidence").json()
    types = {item["type"] for item in evidence}
    assert "refund" in types
    assert "payment" in types
    assert "invoice_allocation" in types
    assert all(item["navigation_action"] for item in evidence)
    detail = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/detail").json()
    assert detail["customer_context"]["invoice_reference"] == invoice.invoice_number
    assert detail["merchant_context"]["merchant_id"] == isolated_merchant
    assert detail["data_freshness_at"]


def test_invoice_refund_is_not_double_counted_across_allocations(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=90_000)
    invoice, first = _invoice(db, tx, suffix)
    first.amount_paise = 40_000
    second = InvoiceAllocation(
        id=f"alloc-ri-{suffix}-b",
        merchant_id=tx.merchant_id,
        invoice_id=invoice.id,
        transaction_id=tx.id,
        amount_paise=50_000,
        payment_reference=tx.payment_id,
        payment_method=PaymentMethod.UPI.value,
        idempotency_key=f"alloc-ri-{suffix}-b",
        data_source=DataSource.SYNTHETIC,
        created_at=tx.created_at + timedelta(seconds=1),
        updated_at=tx.created_at + timedelta(seconds=1),
    )
    db.add(second)
    db.commit()
    refund = _refund(
        db,
        tx,
        suffix=f"{suffix}-refund",
        amount=30_000,
        status=RefundStatus.PROCESSED,
        processed_at=utcnow() - timedelta(hours=1),
    )

    body = client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}/invoice").json()
    allocations = sorted(body["allocations"], key=lambda item: item["created_at"])
    assert [item["refunded_amount_paise"] for item in allocations] == [30_000, 0]
    assert body["invoice"]["refunded_amount_paise"] == 30_000
    assert body["invoice"]["collected_paise"] == 60_000
    assert body["invoice"]["outstanding_paise"] == 30_000


def test_csv_export_headers_and_sanitization(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=70_000)
    _refund(
        db,
        tx,
        suffix=suffix,
        amount=15_000,
        status=RefundStatus.PROCESSED,
        reason="=SUM(1+1)",
        processed_at=utcnow() - timedelta(hours=1),
    )
    response = client.get(EXPORT_URL, params=_window(refund_id=f"refund-ri-{suffix}"))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="refund_explorer.csv"' in response.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0][0] == "refund_id"
    assert "amount_paise" in rows[0]
    assert "deduction_status" in rows[0]
    assert rows[1][0] == f"refund-ri-{suffix}"
    assert "'=SUM(1+1)" in rows[1]


def test_merchant_isolation(client, db, isolated_merchant, monkeypatch):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=120_000)
    refund = _refund(db, tx, suffix=suffix, amount=10_000, status=RefundStatus.PROCESSED)
    other_id = f"merchant-other-{suffix}"
    monkeypatch.setattr(settings, "demo_merchant_id", other_id)
    monkeypatch.setattr(settings, "demo_merchant_code", f"OTHER-{suffix}")
    other_merchant = Merchant(
        id=other_id,
        name="Other Merchant",
        slug=f"other-{suffix}",
        merchant_code=f"OTHER-{suffix}",
        business_name="Other Merchant",
        business_category="Retail",
        email="other@example.test",
        currency="INR",
        timezone="Asia/Kolkata",
        status=MerchantStatus.ACTIVE,
    )
    db.add(other_merchant)
    db.commit()

    explorer = client.get(EXPLORER_URL, params=_window()).json()
    assert explorer["total"] == 0
    assert client.get(f"{LEGACY_REFUNDS_URL}/{refund.id}").status_code == 404
    summary = client.get(SUMMARY_URL, params=_window()).json()
    assert summary["metrics"]["request_count"] == 0


def test_legacy_route_compatibility(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=100_000)
    listing = client.get(LEGACY_REFUNDS_URL)
    assert listing.status_code == 200
    assert set(listing.json()) == {"items", "total", "page", "page_size", "total_pages"}
    created = client.post(
        LEGACY_REFUNDS_URL,
        json=_create_payload(tx, amount=20_000, reference=f"RFND-RI-LEGACY-{suffix}"),
    )
    assert created.status_code == 201
    assert set(created.json()) == {
        "id",
        "merchant_id",
        "transaction_id",
        "refund_reference",
        "amount_paise",
        "refund_status",
        "refund_reason",
        "initiated_at",
        "processed_at",
        "created_at",
        "data_source",
    }
    refund_id = created.json()["id"]
    detail = client.get(f"{LEGACY_REFUNDS_URL}/{refund_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == refund_id
    transition = client.post(f"{LEGACY_REFUNDS_URL}/{refund_id}/status", json={"refund_status": "processed"})
    assert transition.status_code == 200
    assert transition.json()["refund_status"] == "processed"
    refund = db.get(Refund, refund_id)
    assert refund.refund_type == "partial"
    assert refund.status_updated_at is not None


def test_deterministic_row_lock_path(db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=80_000)
    refund = _refund(db, tx, suffix=suffix, amount=15_000, status=RefundStatus.PENDING)
    captured: list[str] = []

    def capture(_conn, _cursor, statement, _parameters, _context, _many):
        captured.append(statement)

    event.listen(db.get_bind(), "before_cursor_execute", capture)
    try:
        RefundIntelligenceService(db).process_refund(refund.id)
        db.commit()
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", capture)
    lock_statements = [statement for statement in captured if "FOR UPDATE" in statement.upper()]
    assert any("refunds" in statement.lower() for statement in lock_statements)
    assert any("transactions" in statement.lower() for statement in lock_statements)


def test_export_sanitizes_injection_in_reference(client, db, isolated_merchant):
    suffix = _suffix()
    tx = _tx(db, suffix=suffix, amount=60_000)
    _refund(
        db,
        tx,
        suffix=suffix,
        amount=10_000,
        status=RefundStatus.PENDING,
        reference=f"+CMD-{suffix}",
    )
    response: Response = client.get(EXPORT_URL, params=_window(refund_id=f"refund-ri-{suffix}"))
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[1][3].startswith("'+CMD-")
