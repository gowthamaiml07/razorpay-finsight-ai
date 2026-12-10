from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services.dashboard import average_order_value, change_bps, safe_bps

OVERVIEW_URL = "/api/v1/dashboard/overview"
IST = ZoneInfo("Asia/Kolkata")
EXPECTED_KPIS = {
    "gross_sales",
    "net_payout",
    "fees",
    "refunds",
    "settlement_success_rate",
    "average_order_value",
}
NAMED_RANGES = (
    "today",
    "yesterday",
    "7d",
    "30d",
    "90d",
    "365d",
    "this_month",
    "last_month",
)
INSIGHT_CATEGORIES = {"Payments", "Settlements", "Refunds", "Risk", "Operations"}


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _next_month_start(value: datetime) -> datetime:
    local = value.astimezone(IST)
    year = local.year + (1 if local.month == 12 else 0)
    month = 1 if local.month == 12 else local.month + 1
    return datetime(year, month, 1, tzinfo=IST)


def _assert_contiguous(points: list[dict], granularity: str) -> None:
    assert points
    starts = [_parse(point["start"]) for point in points]
    assert starts == sorted(starts)
    for previous, current in zip(starts, starts[1:]):
        previous_local = previous.astimezone(IST)
        current_local = current.astimezone(IST)
        if granularity == "hour":
            expected = previous_local + timedelta(hours=1)
        elif granularity == "day":
            expected = previous_local + timedelta(days=1)
        elif granularity == "week":
            expected = previous_local + timedelta(days=7)
        else:
            expected = _next_month_start(previous_local)
        assert current_local == expected
    assert all(type(point["sales_paise"]) is int for point in points)
    assert all(type(point["net_payout_paise"]) is int for point in points)


def _assert_integer_money(payload: dict) -> None:
    for amount in payload["deductions"].values():
        assert type(amount) is int
    for point in payload["trend"]["points"]:
        for key in ("sales_paise", "refunds_paise", "fees_paise", "net_payout_paise", "transaction_count"):
            assert type(point[key]) is int
    for item in payload["payment_methods"]:
        for key in ("amount_paise", "transaction_count", "percentage_bps"):
            assert type(item[key]) is int
    for item in payload["settlement_breakdown"]:
        for key in ("settlement_count", "expected_payout_paise", "actual_payout_paise", "percentage_bps"):
            assert type(item[key]) is int


def test_default_overview_returns_authoritative_kpis(client: TestClient) -> None:
    response = client.get(OVERVIEW_URL)
    assert response.status_code == 200
    payload = response.json()

    assert set(payload["kpis"]) == EXPECTED_KPIS
    assert payload["kpis"]["gross_sales"]["value"] > 0
    for kpi in payload["kpis"].values():
        for key in ("value", "previous_value", "change_bps"):
            assert type(kpi[key]) is int
        assert kpi["unit"] in {"paise", "bps", "count"}
        assert kpi["key"] in EXPECTED_KPIS
    assert payload["data_mode"] == "synthetic"

    selected_range = payload["selected_range"]
    assert selected_range["key"] == "30d"
    assert selected_range["label"] == "Last 30 days"
    assert selected_range["timezone"] == "Asia/Kolkata"
    assert selected_range["granularity"] in {"hour", "day", "week", "month"}
    assert _parse(selected_range["start"]) < _parse(selected_range["end"])
    assert _parse(selected_range["comparison_start"]) < _parse(selected_range["comparison_end"])
    assert _parse(selected_range["comparison_end"]) == _parse(selected_range["start"])

    assert 0 < len(payload["trend"]["points"]) <= 400
    assert payload["trend"]["granularity"] == selected_range["granularity"]
    _assert_contiguous(payload["trend"]["points"], payload["trend"]["granularity"])
    _assert_integer_money(payload)


@pytest.mark.parametrize("range_key", NAMED_RANGES)
def test_named_presets_return_contiguous_trends(client: TestClient, range_key: str) -> None:
    response = client.get(OVERVIEW_URL, params={"range": range_key})
    assert response.status_code == 200
    payload = response.json()
    assert payload["selected_range"]["key"] == range_key
    assert 0 < len(payload["trend"]["points"]) <= 400
    _assert_contiguous(payload["trend"]["points"], payload["trend"]["granularity"])


def test_custom_range_and_validation(client: TestClient) -> None:
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=10)
    response = client.get(
        OVERVIEW_URL,
        params={"range": "custom", "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["selected_range"]["key"] == "custom"
    assert _parse(payload["selected_range"]["start"]) == start
    assert _parse(payload["selected_range"]["end"]) == end

    naive_response = client.get(
        OVERVIEW_URL,
        params={
            "range": "custom",
            "start_date": (end - timedelta(days=2)).replace(tzinfo=None).isoformat(),
            "end_date": end.replace(tzinfo=None).isoformat(),
        },
    )
    assert naive_response.status_code == 200
    naive_payload = naive_response.json()
    assert _parse(naive_payload["selected_range"]["start"]).utcoffset() == timedelta(0)
    assert _parse(naive_payload["selected_range"]["end"]) <= end + timedelta(seconds=1)

    invalid_cases = [
        {"range": "custom", "start_date": start.isoformat()},
        {"range": "custom", "end_date": end.isoformat()},
        {"start_date": start.isoformat()},
        {
            "range": "custom",
            "start_date": end.isoformat(),
            "end_date": start.isoformat(),
        },
        {
            "range": "custom",
            "start_date": (end - timedelta(days=367)).isoformat(),
            "end_date": end.isoformat(),
        },
        {
            "range": "30d",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    ]
    for params in invalid_cases:
        invalid = client.get(OVERVIEW_URL, params=params)
        assert invalid.status_code == 400
        body = invalid.json()
        assert body["error"] == "http_error"
        assert body["message"]
        assert "traceback" not in body["message"].lower()


def test_comparison_window_changes_and_values_are_integers(client: TestClient) -> None:
    short_response = client.get(OVERVIEW_URL, params={"range": "7d"})
    long_response = client.get(OVERVIEW_URL, params={"range": "30d"})
    assert short_response.status_code == 200
    assert long_response.status_code == 200

    short_range = short_response.json()["selected_range"]
    long_range = long_response.json()["selected_range"]
    assert _parse(long_range["comparison_start"]) < _parse(short_range["comparison_start"])
    assert _parse(long_range["start"]) < _parse(short_range["start"])
    assert long_range["comparison_label"] == "Previous 30 days"

    for kpi in long_response.json()["kpis"].values():
        assert type(kpi["value"]) is int
        assert type(kpi["previous_value"]) is int
        assert type(kpi["change_bps"]) is int


def test_merchant_isolation_for_all_nested_records(client: TestClient) -> None:
    response = client.get(OVERVIEW_URL)
    assert response.status_code == 200

    def check(value: object) -> None:
        if isinstance(value, dict):
            if "merchant_id" in value:
                assert value["merchant_id"] == settings.demo_merchant_id
            for nested in value.values():
                check(nested)
        elif isinstance(value, list):
            for nested in value:
                check(nested)

    check(response.json())


def test_insights_are_deterministic_without_generated_claims(client: TestClient) -> None:
    params = {"range": "30d"}
    first = client.get(OVERVIEW_URL, params=params)
    second = client.get(OVERVIEW_URL, params=params)
    assert first.status_code == 200
    assert second.status_code == 200

    first_insights = first.json()["insights"]
    second_insights = second.json()["insights"]
    assert [item["id"] for item in first_insights] == [item["id"] for item in second_insights]
    assert [item["rule_id"] for item in first_insights] == [item["rule_id"] for item in second_insights]

    ids = {item["id"] for item in first_insights}
    assert "refund-rate" in ids
    assert ids & {"settlement-reconciled", "settlement-discrepancy"}
    assert "top-payment-method" in ids
    for item in first_insights:
        assert item["rule_id"]
        assert item["category"] in INSIGHT_CATEGORIES
        assert item["severity"] in {"info", "warning", "danger"}
        assert item["href"].startswith("/")
        assert 1 <= len(item["evidence"]) <= 4
        assert all(isinstance(evidence, str) and evidence for evidence in item["evidence"])
        combined = f"{item['title']} {item['detail']} {' '.join(item['evidence'])}".lower()
        assert "verified" not in combined
        assert "gemini" not in combined


def test_zero_denominator_helpers_and_empty_merchant_context(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert safe_bps(0, 0) == 0
    assert safe_bps(500, 0) == 0
    assert safe_bps(500, 10_000) == 500
    assert average_order_value(0, 0) == 0
    assert average_order_value(1_000, 2) == 500
    assert change_bps(0, 0, "paise") == 0
    assert change_bps(500, 500, "bps") == 0

    monkeypatch.setattr(settings, "demo_merchant_id", f"merchant_empty_{uuid4().hex[:8]}")
    response = client.get(OVERVIEW_URL, params={"range": "30d"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["kpis"]["settlement_success_rate"]["value"] == 0
    assert payload["kpis"]["average_order_value"]["value"] == 0
    assert payload["kpis"]["gross_sales"]["value"] == 0
    assert payload["payment_methods"] == []
    assert payload["settlement_breakdown"] == []
    assert payload["recent_transactions"] == []
    assert payload["upcoming_settlements"] == []
    assert all(point["sales_paise"] == 0 for point in payload["trend"]["points"])
    assert any(item["id"] == "settlement-reconciled" for item in payload["insights"])
