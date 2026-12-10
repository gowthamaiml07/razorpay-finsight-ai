from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings

client = TestClient(app)


def test_root_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["time_zone"] == "UTC"
    assert body["app_name"] == "Razorpay FinSight AI"


def test_versioned_health() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_config_has_no_secrets(monkeypatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "super-secret-value")
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    body = response.json()
    assert body["api_version"] == "v1"
    assert body["simulation_timezone"] == "Asia/Kolkata"
    assert "super-secret-value" not in response.text
    assert "gemini_api_key" not in body
    assert isinstance(body["gemini_configured"], bool)
