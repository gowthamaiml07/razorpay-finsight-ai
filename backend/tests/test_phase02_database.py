from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient


def test_dashboard_summary_uses_seeded_postgresql_totals(client: TestClient) -> None:
    response = client.get("/api/v1/dashboard/summary?period_days=365")
    assert response.status_code == 200
    body = response.json()
    assert body["data_mode"] == "synthetic"
    assert body["gross_sales_paise"] == 11_020_000
    assert body["expected_payout_paise"] == 10_829_943
    assert body["actual_payout_paise"] == 10_828_193
    assert body["settlement_difference_paise"] == -1_750
    assert body["transaction_count"] == 42
    assert body["settlement_count"] == 6


def test_transaction_net_amounts_are_integer_paise(client: TestClient) -> None:
    response = client.get("/api/v1/transactions?page=1&page_size=200")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 48
    for item in items:
        assert isinstance(item["amount_paise"], int)
        assert item["net_paise"] == item["amount_paise"] - item["fee_paise"] - item["gst_paise"]
        assert item["merchant_id"] == "merchant_finsight_demo"


def test_settlement_differences_are_deterministic(client: TestClient) -> None:
    response = client.get("/api/v1/settlements?page=1&page_size=200")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 6
    discrepancies = [item for item in items if item["difference_paise"] != 0]
    assert len(discrepancies) == 1
    assert discrepancies[0]["difference_paise"] == -1_750
    for item in items:
        assert item["difference_paise"] == item["actual_payout_paise"] - item["expected_payout_paise"]


def test_tax_summary_components_sum_to_total(client: TestClient) -> None:
    period = datetime.now(timezone.utc).strftime("%Y-%m")
    response = client.get(f"/api/v1/tax/summary?period={period}")
    assert response.status_code == 200
    body = response.json()
    assert body["record_count"] > 0
    assert body["total_tax_paise"] == (
        body["processing_fee_gst_paise"] + body["sales_gst_paise"] + body["invoice_gst_paise"]
    )


def test_refund_cannot_exceed_captured_amount(client: TestClient) -> None:
    suffix = uuid4().hex[:10]
    transaction_response = client.post(
        "/api/v1/transactions",
        json={
            "payment_id": f"pay_test_{suffix}",
            "order_id": f"ord_test_{suffix}",
            "customer_reference": "Phase 02 Test",
            "amount_paise": 10_000,
            "payment_method": "UPI",
            "payment_status": "Captured",
            "fee_paise": 100,
            "gst_paise": 18,
            "captured_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert transaction_response.status_code == 201
    transaction_id = transaction_response.json()["id"]

    refund_response = client.post(
        "/api/v1/refunds",
        json={
            "transaction_id": transaction_id,
            "refund_reference": f"RFND-TEST-{suffix}",
            "amount_paise": 10_001,
            "refund_reason": "Integrity test",
            "refund_status": "processed",
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert refund_response.status_code == 409
    assert refund_response.json()["error"] == "refund_exceeds_captured_amount"
