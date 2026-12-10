from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.services.transaction_intelligence import TransactionIntelligenceService

TRANSACTION_URL = "/api/v1/transactions"


def _params() -> dict[str, str]:
    now = datetime.now(timezone.utc)
    return {
        "range": "custom",
        "start_date": (now - timedelta(days=30)).date().isoformat(),
        "end_date": (now + timedelta(days=1)).date().isoformat(),
        "granularity": "day",
    }


def test_analytics_endpoints_do_not_load_full_related_records(
    client: TestClient,
    monkeypatch,
) -> None:
    def forbidden_records(self, transactions):
        raise AssertionError("full related record loading is not allowed in analytics endpoints")

    monkeypatch.setattr(TransactionIntelligenceService, "_records", forbidden_records)
    for path in ("/summary", "/trends", "/payment-methods", "/failures"):
        response = client.get(f"{TRANSACTION_URL}{path}", params=_params())
        assert response.status_code == 200, response.text
