import csv
import io
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
)
from app.models import (
    Alert,
    Invoice,
    Merchant,
    Refund,
    Settlement,
    SettlementItem,
    Transaction,
)
from app.services.financial import EventService, utcnow

IST = ZoneInfo("Asia/Kolkata")
SUMMARY_URL = "/api/v1/transactions/summary"
TRENDS_URL = "/api/v1/transactions/trends"
METHODS_URL = "/api/v1/transactions/payment-methods"
FAILURES_URL = "/api/v1/transactions/failures"
EXPLORER_URL = "/api/v1/transactions/explorer"
EXPORT_URL = "/api/v1/transactions/export"


def _uid() -> str:
    return uuid4().hex[:8]


def _today() -> date:
    return utcnow().astimezone(IST).date()


def _custom(start: date, end: date, **extra: object) -> dict[str, object]:
    return {"range": "custom", "start_date": start.isoformat(), "end_date": end.isoformat(), **extra}


def _window(**extra: object) -> dict[str, object]:
    return _custom(_today() - timedelta(days=3), _today() + timedelta(days=3), **extra)


def _midnight(value: date) -> datetime:
    return datetime(value.year, value.month, value.day, tzinfo=IST).astimezone(timezone.utc)


def _make_transaction(
    db,
    *,
    suffix: str,
    amount: int,
    fee: int = 0,
    gst: int = 0,
    method: PaymentMethod = PaymentMethod.UPI,
    status: PaymentStatus = PaymentStatus.CAPTURED,
    payment_id: str | None = None,
    order_id: str | None = None,
    customer_reference: str | None = None,
    captured_at: datetime | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
    merchant_id: str | None = None,
) -> Transaction:
    moment = created_at or utcnow()
    transaction = Transaction(
        id=f"tx-intel-{suffix}",
        merchant_id=merchant_id or settings.demo_merchant_id,
        payment_id=payment_id or f"pay-intel-{suffix}",
        order_id=order_id or f"ord-intel-{suffix}",
        customer_reference=customer_reference or f"cust-intel-{suffix}",
        amount_paise=amount,
        currency="INR",
        payment_method=method,
        payment_status=status,
        fee_paise=fee,
        gst_paise=gst,
        captured_at=captured_at if captured_at is not None else moment,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=updated_at or moment,
    )
    db.add(transaction)
    db.flush()
    return transaction


def _make_refund(
    db,
    transaction: Transaction,
    *,
    suffix: str,
    amount: int,
    status: RefundStatus,
    processed_at: datetime | None = None,
) -> Refund:
    refund = Refund(
        id=f"refund-intel-{suffix}",
        merchant_id=transaction.merchant_id,
        transaction_id=transaction.id,
        refund_reference=f"RFND-INTEL-{suffix}",
        amount_paise=amount,
        refund_status=status,
        refund_reason="Transaction intelligence test",
        initiated_at=transaction.created_at + timedelta(minutes=1),
        processed_at=processed_at,
        created_at=transaction.created_at + timedelta(minutes=1),
        data_source=DataSource.SYNTHETIC,
    )
    db.add(refund)
    db.flush()
    return refund


def _make_settlement(
    db,
    transaction: Transaction,
    *,
    suffix: str,
    status: SettlementStatus = SettlementStatus.COMPLETED,
    expected: int | None = None,
    actual: int | None = None,
    reference: str | None = None,
) -> Settlement:
    expected_value = transaction.amount_paise if expected is None else expected
    settlement = Settlement(
        id=f"settlement-intel-{suffix}",
        merchant_id=transaction.merchant_id,
        settlement_reference=reference or f"SET-INTEL-{suffix}",
        gross_amount_paise=transaction.amount_paise,
        refund_amount_paise=0,
        fee_amount_paise=transaction.fee_paise,
        gst_amount_paise=transaction.gst_paise,
        adjustment_amount_paise=0,
        expected_payout_paise=expected_value,
        actual_payout_paise=expected_value if actual is None else actual,
        settlement_status=status,
        utr_reference=f"UTR-INTEL-{suffix}",
        settlement_date=transaction.created_at + timedelta(days=1),
        created_at=transaction.created_at + timedelta(minutes=5),
        updated_at=transaction.created_at + timedelta(minutes=10),
        data_source=DataSource.SYNTHETIC,
    )
    db.add(settlement)
    db.flush()
    return settlement


def _make_item(
    db,
    transaction: Transaction,
    settlement: Settlement,
    *,
    suffix: str,
    amount: int | None = None,
    refund: int = 0,
) -> SettlementItem:
    allocated = transaction.amount_paise if amount is None else amount
    item = SettlementItem(
        id=f"item-intel-{suffix}",
        merchant_id=transaction.merchant_id,
        settlement_id=settlement.id,
        transaction_id=transaction.id,
        amount_paise=allocated,
        fee_paise=transaction.fee_paise,
        gst_paise=transaction.gst_paise,
        refund_paise=refund,
        net_amount_paise=allocated - transaction.fee_paise - transaction.gst_paise - refund,
        created_at=settlement.created_at,
    )
    db.add(item)
    db.flush()
    return item


def _make_invoice(
    db,
    transaction: Transaction,
    *,
    suffix: str,
    number: str | None = None,
    total: int | None = None,
) -> Invoice:
    amount = transaction.amount_paise if total is None else total
    invoice = Invoice(
        id=f"invoice-intel-{suffix}",
        merchant_id=transaction.merchant_id,
        invoice_number=number or f"INV-INTEL-{suffix}",
        customer_reference=transaction.customer_reference,
        subtotal_paise=amount,
        tax_amount_paise=0,
        total_amount_paise=amount,
        invoice_status=InvoiceStatus.PAID,
        issued_at=transaction.created_at - timedelta(hours=1),
        due_at=transaction.created_at + timedelta(days=7),
        paid_at=transaction.created_at,
        data_source=DataSource.SYNTHETIC,
        created_at=transaction.created_at - timedelta(hours=1),
        updated_at=transaction.created_at,
    )
    db.add(invoice)
    db.flush()
    return invoice


def _csv_rows(response) -> list[list[str]]:
    return list(csv.reader(io.StringIO(response.text)))


def test_summary_formulas_and_breakdowns(client: TestClient, test_session_factory) -> None:
    start, end = _today() - timedelta(days=2), _today() + timedelta(days=2)
    suffix = _uid()
    with test_session_factory() as db:
        captured = _make_transaction(db, suffix=f"{suffix}cap", amount=100_000, fee=1_000, gst=180)
        failed = _make_transaction(
            db,
            suffix=f"{suffix}failed",
            amount=20_000,
            status=PaymentStatus.FAILED,
            captured_at=None,
        )
        pending = _make_transaction(
            db,
            suffix=f"{suffix}pending",
            amount=30_000,
            status=PaymentStatus.CREATED,
            captured_at=None,
        )
        _make_refund(db, captured, suffix=f"{suffix}processed", amount=5_000, status=RefundStatus.PROCESSED)
        _make_refund(db, captured, suffix=f"{suffix}pendingrefund", amount=2_000, status=RefundStatus.PENDING)
        db.commit()
        failed_id = failed.payment_id
        pending_id = pending.payment_id

    response = client.get(SUMMARY_URL, params=_window(search=suffix))
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {
        "selected_range",
        "kpis",
        "metrics",
        "status_breakdown",
        "payment_method_breakdown",
        "refund_status_breakdown",
        "settlement_status_breakdown",
        "generated_at",
        "data_mode",
    }
    assert set(payload["kpis"]) == {
        "total_transactions",
        "successful_payments",
        "failed_payments",
        "pending_payments",
    }
    metrics = {key: item["value"] for key, item in payload["metrics"].items()}
    assert metrics == {
        "gross_captured_paise": 100_000,
        "captured_count": 1,
        "failed_count": 1,
        "pending_count": 1,
        "success_rate_bps": 3_333,
        "failure_rate_bps": 3_333,
        "average_captured_paise": 100_000,
        "refunded_count": 1,
        "processed_refund_paise": 5_000,
        "processing_fees_paise": 1_000,
        "processing_gst_paise": 180,
        "expected_net_contribution_paise": 93_820,
        "unsettled_payment_paise": 100_000,
    }
    assert payload["kpis"]["total_transactions"]["value"] == 3
    assert payload["kpis"]["failed_payments"]["value"] == 1
    assert all(item["unit"] in {"paise", "bps", "count"} for item in payload["metrics"].values())
    assert all(item["failure_reason"] is None for item in client.get(EXPLORER_URL, params=_window(search=suffix)).json()["items"] if item["payment_status"] == "Failed")
    assert failed_id and pending_id
    assert {item["key"] for item in payload["status_breakdown"]} == {
        "Created",
        "Authorized",
        "Captured",
        "Failed",
        "Partially Refunded",
        "Refunded",
    }
    assert len(payload["payment_method_breakdown"]) == 5
    assert payload["selected_range"]["timezone"] == "Asia/Kolkata"
    assert payload["data_mode"] == "synthetic"
    assert start < end


def test_date_boundaries_and_range_validation(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    today = _today()
    start = today - timedelta(days=2)
    end = today + timedelta(days=2)
    with test_session_factory() as db:
        _make_transaction(db, suffix=f"{suffix}start", amount=10_000, created_at=_midnight(start))
        _make_transaction(
            db,
            suffix=f"{suffix}end",
            amount=10_001,
            created_at=_midnight(end),
        )
        _make_transaction(
            db,
            suffix=f"{suffix}yesterday",
            amount=10_002,
            created_at=_midnight(today - timedelta(days=1)) + timedelta(hours=12),
        )
        db.commit()

    params = _custom(start, end, search=suffix)
    response = client.get(EXPLORER_URL, params=params)
    assert response.status_code == 200
    refs = {item["payment_id"] for item in response.json()["items"]}
    assert f"pay-intel-{suffix}start" in refs
    assert f"pay-intel-{suffix}end" not in refs

    by_basis = client.get(EXPLORER_URL, params=_custom(start, end, date_basis="captured_at", search=suffix))
    assert by_basis.status_code == 200
    assert f"pay-intel-{suffix}start" in {item["payment_id"] for item in by_basis.json()["items"]}

    invalid_cases = [
        {"range": "custom", "start_date": start.isoformat()},
        {"range": "custom", "end_date": end.isoformat()},
        {"range": "30d", "start_date": start.isoformat(), "end_date": end.isoformat()},
        {"range": "custom", "start_date": end.isoformat(), "end_date": start.isoformat()},
        {
            "range": "custom",
            "start_date": (today - timedelta(days=400)).isoformat(),
            "end_date": today.isoformat(),
        },
    ]
    for params in invalid_cases:
        response = client.get(EXPLORER_URL, params=params)
        assert response.status_code == 400
        assert response.json()["error"] == "invalid_range"

    invalid_amounts = client.get(
        EXPLORER_URL,
        params=_window(min_amount_paise=500, max_amount_paise=100),
    )
    assert invalid_amounts.status_code == 422


def test_filters_merchant_isolation_and_failure_category(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    other_merchant = f"merchant-other-{suffix}"
    with test_session_factory() as db:
        db.add(
            Merchant(
                id=other_merchant,
                name="Other Merchant",
                slug=f"other-{suffix}",
                merchant_code=f"OTHER-{suffix}",
                business_name="Other Merchant",
                business_category="Retail",
                email=f"other-{suffix}@example.invalid",
                currency="INR",
                timezone="Asia/Kolkata",
                status=MerchantStatus.ACTIVE,
            )
        )
        db.flush()
        valid = _make_transaction(
            db,
            suffix=f"{suffix}valid",
            amount=50_000,
            method=PaymentMethod.CREDIT_CARD,
        )
        failed = _make_transaction(
            db,
            suffix=f"{suffix}failed",
            amount=60_000,
            method=PaymentMethod.WALLET,
            status=PaymentStatus.FAILED,
            captured_at=None,
        )
        _make_refund(db, valid, suffix=f"{suffix}refund", amount=1_000, status=RefundStatus.PROCESSED)
        settlement = _make_settlement(db, valid, suffix=f"{suffix}settle", actual=49_000)
        _make_item(db, valid, settlement, suffix=f"{suffix}item")
        _make_invoice(db, valid, suffix=f"{suffix}invoice")
        foreign = _make_transaction(
            db,
            suffix=f"{suffix}foreign",
            amount=70_000,
            merchant_id=other_merchant,
        )
        db.commit()
        foreign_payment_id = foreign.payment_id

    base = _window(search=suffix)
    response = client.get(EXPLORER_URL, params=base)
    assert response.status_code == 200
    assert all(item["merchant_id"] == settings.demo_merchant_id for item in response.json()["items"])
    assert foreign_payment_id not in {item["payment_id"] for item in response.json()["items"]}

    ignored = client.get(EXPLORER_URL, params={**base, "merchant_id": other_merchant})
    assert ignored.status_code == 200
    assert all(item["merchant_id"] == settings.demo_merchant_id for item in ignored.json()["items"])

    foreign_detail = client.get(f"/api/v1/transactions/{foreign_payment_id}/detail")
    assert foreign_detail.status_code == 404
    assert foreign_detail.json()["error"] == "not_found"

    assert client.get(EXPLORER_URL, params=_window(search=suffix, payment_id=valid.payment_id)).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, order_id=valid.order_id)).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, customer_reference=valid.customer_reference)).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, invoice_reference=f"INV-INTEL-{suffix}invoice")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, settlement_reference=f"SET-INTEL-{suffix}settle")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, payment_method="Credit Card")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, status="Failed")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, refund_status="processed")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, settlement_status="completed")).json()["total"] == 1
    assert client.get(EXPLORER_URL, params=_window(search=suffix, min_amount_paise=55_000, max_amount_paise=65_000)).json()["total"] == 1

    failure = client.get(EXPLORER_URL, params=_window(search=suffix, failure_category="Failure reason not recorded"))
    assert failure.status_code == 200
    assert failure.json()["total"] == 1
    assert failure.json()["items"][0]["failure_reason"] is None
    assert failure.json()["items"][0]["failure_category"] == "Failure reason not recorded"
    invalid_category = client.get(EXPLORER_URL, params=_window(failure_category="gateway declined"))
    assert invalid_category.status_code == 400
    assert invalid_category.json()["error"] == "invalid_failure_category"

    associated = client.get(EXPLORER_URL, params=_window(discrepancy="associated"))
    assert associated.status_code == 200
    assert valid.payment_id in {item["payment_id"] for item in associated.json()["items"]}
    none = client.get(EXPLORER_URL, params=_window(discrepancy="none"))
    assert failed.payment_id in {item["payment_id"] for item in none.json()["items"]}


def test_trends_payment_methods_and_failures_reconcile(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    with test_session_factory() as db:
        _make_transaction(
            db,
            suffix=f"{suffix}a",
            amount=100_000,
            fee=1_000,
            gst=180,
            created_at=utcnow() - timedelta(days=1),
            captured_at=utcnow() - timedelta(days=1),
        )
        _make_transaction(
            db,
            suffix=f"{suffix}b",
            amount=50_000,
            method=PaymentMethod.NET_BANKING,
            status=PaymentStatus.FAILED,
            captured_at=None,
            created_at=utcnow() - timedelta(days=2),
        )
        db.commit()

    params = _window(search=suffix, granularity="day")
    summary = client.get(SUMMARY_URL, params=params)
    trends = client.get(TRENDS_URL, params=params)
    methods = client.get(METHODS_URL, params=params)
    failures = client.get(FAILURES_URL, params=params)
    assert summary.status_code == trends.status_code == methods.status_code == failures.status_code == 200

    points = trends.json()["points"]
    assert points
    assert sum(point["transaction_count"] for point in points) == summary.json()["kpis"]["total_transactions"]["value"]
    assert sum(point["captured_amount_paise"] for point in points) == summary.json()["metrics"]["gross_captured_paise"]["value"]
    assert sum(point["failed_count"] for point in points) == 1
    assert sum(point["processing_fees_paise"] for point in points) == 1_000
    assert sum(point["processing_gst_paise"] for point in points) == 180
    assert trends.json()["granularity"] == "day"
    assert trends.json()["selected_range"]["granularity"] == "day"

    method_items = {item["key"]: item for item in methods.json()["items"]}
    assert len(method_items) == 5
    assert method_items["UPI"]["transaction_count"] == 1
    assert method_items["Net Banking"]["failed_count"] == 1
    assert method_items["UPI"]["percentage_bps"] == 5_000

    failure_payload = failures.json()
    assert failure_payload["total_failed_count"] == 1
    assert failure_payload["failure_rate_bps"] == 5_000
    assert failure_payload["categories"] == [
        {
            "key": "failure_reason_not_recorded",
            "label": "Failure reason not recorded",
            "count": 1,
            "percentage_bps": 10_000,
        }
    ]
    assert "not persisted" in failure_payload["note"]
    assert failure_payload["recent_failed"][0]["failure_category"] == "Failure reason not recorded"
    assert failure_payload["recent_failed"][0]["failure_reason"] is None


def test_explorer_sorting_pagination_and_page_size(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    with test_session_factory() as db:
        for index, amount in enumerate((30_000, 10_000, 20_000, 20_000)):
            _make_transaction(db, suffix=f"{suffix}{index}", amount=amount)
        db.commit()

    base = _window(search=suffix)
    first = client.get(
        EXPLORER_URL,
        params={**base, "sort_by": "amount_paise", "sort_order": "asc", "page": 1, "page_size": 2},
    )
    second = client.get(
        EXPLORER_URL,
        params={**base, "sort_by": "amount_paise", "sort_order": "asc", "page": 2, "page_size": 2},
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["total"] == 4
    assert first.json()["total_pages"] == 2
    assert [item["amount_paise"] for item in first.json()["items"]] == [10_000, 20_000]
    assert [item["amount_paise"] for item in second.json()["items"]] == [20_000, 30_000]

    tie = client.get(EXPLORER_URL, params={**base, "sort_by": "amount_paise", "sort_order": "desc"})
    tied_ids = [item["id"] for item in tie.json()["items"] if item["amount_paise"] == 20_000]
    assert tied_ids == sorted(tied_ids, reverse=False)

    oversized = client.get(EXPLORER_URL, params={**base, "page_size": 201})
    assert oversized.status_code == 422


def test_detail_and_all_subviews(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    created = utcnow() - timedelta(days=1)
    with test_session_factory() as db:
        transaction = _make_transaction(
            db,
            suffix=suffix,
            amount=120_000,
            fee=1_200,
            gst=216,
            created_at=created,
            captured_at=created + timedelta(minutes=5),
            updated_at=created + timedelta(minutes=20),
        )
        _make_refund(
            db,
            transaction,
            suffix=f"{suffix}processed",
            amount=2_000,
            status=RefundStatus.PROCESSED,
            processed_at=created + timedelta(minutes=15),
        )
        _make_refund(db, transaction, suffix=f"{suffix}pending", amount=1_000, status=RefundStatus.PENDING)
        settlement = _make_settlement(db, transaction, suffix=suffix)
        _make_item(db, transaction, settlement, suffix=suffix, refund=2_000)
        _make_invoice(db, transaction, suffix=suffix)
        db.add(
            Alert(
                id=f"alert-intel-{suffix}",
                merchant_id=settings.demo_merchant_id,
                alert_type=AlertType.FEE_VARIANCE,
                severity=AlertSeverity.WARNING,
                title="Fee variance",
                description="Linked to payment id",
                entity_type="payment",
                entity_id=transaction.payment_id,
                alert_status=AlertStatus.OPEN,
                created_at=created + timedelta(minutes=30),
            )
        )
        db.flush()
        EventService().record(db, "payment.captured", transaction.id, {"data_source": "synthetic"}, occurred_at=created)
        EventService().record(
            db,
            "payment.refunded",
            transaction.payment_id,
            {"data_source": "synthetic"},
            occurred_at=created + timedelta(minutes=10),
        )
        EventService().record(
            db,
            "settlement.created",
            transaction.order_id,
            {"data_source": "synthetic"},
            occurred_at=created + timedelta(minutes=20),
        )
        db.commit()
        payment_id = transaction.payment_id

    base_path = f"/api/v1/transactions/{payment_id}"
    detail = client.get(f"{base_path}/detail")
    assert detail.status_code == 200
    body = detail.json()
    assert body["payment_id"] == payment_id
    assert body["authorized_at"] is None
    assert body["failed_at"] is None
    assert body["failure_reason"] is None
    assert body["net_paise"] == 118_584
    assert body["refund_amount_paise"] == 2_000
    assert body["net_contribution_paise"] == 116_584
    assert body["allocated_amount_paise"] == 120_000
    assert body["settlement_allocation_status"] == "allocated"
    assert body["invoice_reference"] == f"INV-INTEL-{suffix}"
    assert body["data_freshness_at"]

    timeline = client.get(f"{base_path}/timeline")
    assert timeline.status_code == 200
    sources = {item["source"] for item in timeline.json()}
    assert sources == {"persisted_event", "recorded_timestamp"}
    assert any(item["entity_id"] == payment_id for item in timeline.json())
    assert all(item["description"] and item["title"] for item in timeline.json())

    breakdown = client.get(f"{base_path}/breakdown")
    assert breakdown.status_code == 200
    values = breakdown.json()
    assert values["gross_captured_paise"] == 120_000
    assert values["processing_fees_paise"] == 1_200
    assert values["processing_gst_paise"] == 216
    assert values["processed_refund_paise"] == 2_000
    assert values["pending_refund_paise"] == 1_000
    assert values["eligible_settlement_refund_deduction_paise"] == 2_000
    assert values["signed_adjustment_paise"] == 0
    assert values["expected_net_contribution_paise"] == 116_584
    assert values["total_allocated_settlement_contribution_paise"] == 116_584
    assert values["remaining_unallocated_paise"] == 0
    assert any("cannot be attributed" in note for note in values["notes"])

    settlements = client.get(f"{base_path}/settlements")
    assert settlements.status_code == 200
    settlement_items = settlements.json()["items"]
    assert len(settlement_items) == 1
    assert settlement_items[0]["settlement_reference"] == f"SET-INTEL-{suffix}"
    assert settlement_items[0]["actual_payout_paise"] == 120_000
    assert settlement_items[0]["detail_url"] == f"/settlements/settlement-intel-{suffix}/detail"
    assert "cannot be attributed" in settlements.json()["note"]

    refunds = client.get(f"{base_path}/refunds")
    assert refunds.status_code == 200
    refund_payload = refunds.json()
    assert refund_payload["processed_refund_paise"] == 2_000
    assert refund_payload["pending_refund_paise"] == 1_000
    assert refund_payload["remaining_refundable_paise"] == 117_000
    assert any(item["settlement_deduction_paise"] == 2_000 for item in refund_payload["items"])

    invoice = client.get(f"{base_path}/invoice")
    assert invoice.status_code == 200
    assert invoice.json()["invoice"]["invoice_number"] == f"INV-INTEL-{suffix}"
    assert invoice.json()["invoice"]["payment_contribution_paise"] == 120_000

    evidence = client.get(f"{base_path}/evidence")
    assert evidence.status_code == 200
    evidence_types = {item["type"] for item in evidence.json()}
    assert {"transaction", "financial_event", "refund", "settlement_allocation", "invoice", "alert"} <= evidence_types
    assert all(item["navigation"] for item in evidence.json())
    assert all("anomaly" not in str(item["field"]).lower() for item in evidence.json())


def test_missing_payment_id_returns_friendly_404(client: TestClient) -> None:
    for suffix in ("detail", "timeline", "breakdown", "settlements", "refunds", "invoice", "evidence"):
        response = client.get(f"/api/v1/transactions/missing-payment-id/{suffix}")
        assert response.status_code == 404
        assert response.json() == {
            "error": "not_found",
            "message": "Payment was not found.",
            "details": {"id": "missing-payment-id"},
        }


def test_invoice_and_settlement_missing_records_are_null_or_empty(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    with test_session_factory() as db:
        transaction = _make_transaction(db, suffix=suffix, amount=10_000)
        db.commit()
        payment_id = transaction.payment_id

    invoice = client.get(f"/api/v1/transactions/{payment_id}/invoice")
    assert invoice.status_code == 200
    assert invoice.json()["invoice"] is None
    assert "customer_reference" in invoice.json()["note"]

    settlements = client.get(f"/api/v1/transactions/{payment_id}/settlements")
    assert settlements.status_code == 200
    assert settlements.json()["items"] == []

    refunds = client.get(f"/api/v1/transactions/{payment_id}/refunds")
    assert refunds.json()["remaining_refundable_paise"] == 10_000


def test_csv_headers_filters_and_injection_sanitization(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    payment_id = f'=HYPERLINK("http://example.invalid","{suffix}")'
    order_id = f"+CMD-{suffix}"
    with test_session_factory() as db:
        transaction = _make_transaction(
            db,
            suffix=suffix,
            amount=12_345,
            fee=100,
            gst=18,
            payment_id=payment_id,
            order_id=order_id,
        )
        settlement = _make_settlement(db, transaction, suffix=suffix)
        _make_item(db, transaction, settlement, suffix=suffix)
        db.commit()

    response = client.get(EXPORT_URL, params=_window(search=suffix, sort_by="created_at", sort_order="asc"))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    rows = _csv_rows(response)
    header = rows[0]
    row = next(item for item in rows[1:] if suffix in "".join(item))
    values = dict(zip(header, row))
    assert "payment_id" in header
    assert "settlement_references" in header
    assert "amount_paise" in header
    assert "failure_reason" in header
    assert values["payment_id"].startswith("'=HYPERLINK")
    assert values["order_id"].startswith("'+CMD")
    assert values["currency"] == "INR"
    assert values["amount_paise"] == "12345"
    assert values["amount_inr"] == "123.45"
    assert values["settlement_references"] == f"SET-INTEL-{suffix}"
    assert values["failure_reason"] == ""


def test_routes_are_static_before_dynamic_and_server_scoped(client: TestClient) -> None:
    for path in (SUMMARY_URL, TRENDS_URL, METHODS_URL, FAILURES_URL, EXPLORER_URL, EXPORT_URL):
        response = client.get(path)
        assert response.status_code == 200

    summary = client.get(SUMMARY_URL).json()
    assert summary["selected_range"]["key"] in {"30d", "today", "yesterday", "7d", "90d", "365d"}

    explorer = client.get(EXPLORER_URL).json()
    assert all(item["merchant_id"] == settings.demo_merchant_id for item in explorer["items"])


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/transactions/bad-id/detail",
        "/api/v1/transactions/bad-id/breakdown",
        "/api/v1/transactions/bad-id/timeline",
    ],
)
def test_dynamic_routes_do_not_shadow_static_routes(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
