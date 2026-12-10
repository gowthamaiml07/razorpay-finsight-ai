from fastapi.testclient import TestClient


def test_metrics_endpoint_uses_authoritative_counts(client: TestClient) -> None:
    response = client.get("/api/v1/metrics", params={"range": "365d"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_mode"] == "synthetic"
    assert payload["refund_count"] >= 0
    assert payload["invoice_count"] >= 0
    assert payload["alert_count"] >= 0
    assert payload["refund_count"] == (
        payload["processed_refund_count"] + payload["pending_refund_count"] + payload["failed_refund_count"]
    )
    assert payload["invoice_count"] == payload["paid_invoice_count"] + payload["outstanding_invoice_count"]


def test_named_ranges_change_summary_window(client: TestClient) -> None:
    long_range = client.get("/api/v1/dashboard/summary", params={"range": "365d"})
    today = client.get("/api/v1/dashboard/summary", params={"range": "today"})
    assert long_range.status_code == 200
    assert today.status_code == 200
    assert today.json()["period_start"] > long_range.json()["period_start"]


def test_collection_endpoints_expose_real_pagination(client: TestClient) -> None:
    response = client.get(
        "/api/v1/transactions",
        params={"page": 2, "page_size": 2, "sort_by": "created_at", "sort_order": "desc"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["page"] == 2
    assert payload["page_size"] == 2
    assert payload["total"] >= len(payload["items"])
    assert len(payload["items"]) <= 2
