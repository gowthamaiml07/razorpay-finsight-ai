import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DetectionMethod,
)
from app.models import Alert, AlertEvidence, AlertNotification, EventPublication
from app.models.common import new_id
from app.services import alert_ml, alerts as alerts_service
from app.services.events.event_dispatcher import event_dispatcher
from app.services.financial import utcnow

BASE_URL = "/api/v1/alerts"
ANOMALIES_URL = "/api/v1/anomalies"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations "
    "for review and are not confirmed fraud, financial loss or compliance findings."
)


@pytest.fixture()
def alerts_client(client, test_session_factory, monkeypatch, tmp_path):
    monkeypatch.setattr(alerts_service, "alerts_session_factory", test_session_factory)
    monkeypatch.setattr(alert_ml, "ARTIFACT_DIR", tmp_path / "models")
    monkeypatch.setattr(alert_ml, "PROJECT_ROOT", tmp_path)
    return client


def _seed_alerts(factory):
    created = []
    token = uuid4().hex[:8]
    with factory() as db:
        for index, (severity, category, status) in enumerate(
            [
                ("critical", "payments", "open"),
                ("high", "settlements", "open"),
                ("medium", "refunds", "resolved"),
            ]
        ):
            alert_id = new_id()
            now = utcnow() - timedelta(days=index)
            alert = Alert(
                id=alert_id,
                merchant_id=settings.demo_merchant_id,
                alert_type=AlertType.SETTLEMENT_DISCREPANCY,
                severity=AlertSeverity.DANGER,
                title=f"Phase14 deterministic alert {token} {index}",
                description="Seeded directly by tests.",
                entity_type="settlement",
                entity_id=f"phase14-entity-{token}-{index}",
                alert_status=AlertStatus(status),
                category=category,
                detection_method=DetectionMethod.RULE,
                fingerprint=f"phase14-fingerprint-{token}-{index}",
                severity_level=severity,
                observed_value_paise=10_000 + index,
                threshold_value=100,
                last_occurred_at=now,
                occurrence_count=1,
                alert_metadata={"synthetic_data_notice": SYNTHETIC_NOTICE},
            )
            db.add(alert)
            db.flush()
            db.add(
                AlertNotification(
                    id=new_id(),
                    merchant_id=settings.demo_merchant_id,
                    alert_id=alert_id,
                    is_read=False,
                )
            )
            db.add(
                AlertEvidence(
                    id=new_id(),
                    merchant_id=settings.demo_merchant_id,
                    alert_id=alert_id,
                    evidence_id=f"phase14-evidence-{index}",
                    record_type="settlement",
                    entity_reference=f"phase14-entity-{index}",
                    recorded_field="expected_payout_paise",
                    observed_value=str(10_000 + index),
                    baseline_value="9000",
                    evaluation_period="test window",
                    detection_method=DetectionMethod.RULE,
                    rule_or_model_version="phase14-v1",
                    source_resource=f"/api/v1/settlements/phase14-entity-{index}",
                    occurred_at=now,
                )
            )
            created.append(alert_id)
        db.commit()
    return created, token


def test_phase14_openapi_operations_carry_exact_synthetic_notice(alerts_client):
    schema = alerts_client.get("/openapi.json").json()
    expected = [
        ("/api/v1/alerts/summary", "get"),
        ("/api/v1/alerts", "get"),
        ("/api/v1/alerts/trends", "get"),
        ("/api/v1/alerts/categories", "get"),
        ("/api/v1/alerts/severity", "get"),
        ("/api/v1/alerts/rules", "get"),
        ("/api/v1/alerts/rules/{rule_id}", "get"),
        ("/api/v1/alerts/rules/{rule_id}", "patch"),
        ("/api/v1/alerts/rules/{rule_id}/test", "post"),
        ("/api/v1/alerts/rules/{rule_id}/restore", "post"),
        ("/api/v1/alerts/notifications", "get"),
        ("/api/v1/alerts/notifications/read-all", "post"),
        ("/api/v1/alerts/notifications/{alert_id}/read", "post"),
        ("/api/v1/alerts/export", "get"),
        ("/api/v1/alerts/{alert_id}", "get"),
        ("/api/v1/alerts/{alert_id}/evidence", "get"),
        ("/api/v1/alerts/{alert_id}/timeline", "get"),
        ("/api/v1/alerts/{alert_id}/assistant-context", "get"),
        ("/api/v1/alerts/{alert_id}/acknowledge", "post"),
        ("/api/v1/alerts/{alert_id}/review", "post"),
        ("/api/v1/alerts/{alert_id}/resolve", "post"),
        ("/api/v1/alerts/{alert_id}/dismiss", "post"),
        ("/api/v1/alerts/{alert_id}/reopen", "post"),
        ("/api/v1/alerts/{alert_id}/notes", "post"),
        ("/api/v1/anomalies/detect", "post"),
        ("/api/v1/anomalies", "get"),
        ("/api/v1/anomalies/summary", "get"),
        ("/api/v1/anomalies/model/status", "get"),
        ("/api/v1/anomalies/model/metrics", "get"),
        ("/api/v1/anomalies/model/train", "post"),
    ]
    for path, method in expected:
        operation = schema["paths"][path][method]
        assert operation["description"] == SYNTHETIC_NOTICE, (path, method)


def test_summary_explorer_analytics_and_export(alerts_client, test_session_factory):
    alert_ids, token = _seed_alerts(test_session_factory)
    unique_title = f"Phase14 deterministic alert {token} 0"

    summary = alerts_client.get(f"{BASE_URL}/summary")
    assert summary.status_code == 200, summary.text
    payload = summary.json()
    assert payload["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert payload["total_alerts"] >= 3
    assert payload["open_alerts"] >= 2
    assert payload["rule_version"] == "phase14-v1"
    assert payload["model_version"] == "phase14-iforest-v1"

    listing = alerts_client.get(
        f"{BASE_URL}",
        params={"search": unique_title, "category": "payments", "severity": "critical", "page_size": 10},
    )
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert [item["id"] for item in items] == [alert_ids[0]]
    assert items[0]["synthetic_data_notice"] == SYNTHETIC_NOTICE

    trends = alerts_client.get(f"{BASE_URL}/trends", params={"granularity": "day"})
    assert trends.status_code == 200, trends.text
    assert trends.json()["timezone"] == "Asia/Kolkata"
    assert trends.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    categories = alerts_client.get(f"{BASE_URL}/categories")
    severity = alerts_client.get(f"{BASE_URL}/severity")
    assert categories.status_code == 200
    assert severity.status_code == 200
    assert categories.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert severity.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    exported = alerts_client.get(
        f"{BASE_URL}/export",
        params={"search": unique_title},
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers["X-Synthetic-Data-Notice"] == SYNTHETIC_NOTICE
    text = exported.content.decode("utf-8")
    assert SYNTHETIC_NOTICE in text
    assert unique_title in text


def test_alert_lifecycle_evidence_timeline_and_events(alerts_client, test_session_factory, sse_state):
    alert_ids, _ = _seed_alerts(test_session_factory)
    alert_id = alert_ids[1]

    evidence = alerts_client.get(f"{BASE_URL}/{alert_id}/evidence")
    assert evidence.status_code == 200, evidence.text
    assert len(evidence.json()) == 1
    assert evidence.json()[0]["source_resource"].startswith("/api/v1/settlements/")

    context = alerts_client.get(f"{BASE_URL}/{alert_id}/assistant-context")
    assert context.status_code == 200, context.text
    payload = context.json()
    assert payload["ai_status"] == "development_not_configured"
    assert payload["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert len(payload["suggested_questions"]) >= 5
    assert payload["context"]["evidence_count"] == 1

    acknowledged = alerts_client.post(
        f"{BASE_URL}/{alert_id}/acknowledge",
        json={"note": "Acknowledged by test", "actor": "reviewer"},
    )
    assert acknowledged.status_code == 200, acknowledged.text
    assert acknowledged.json()["alert_status"] == "acknowledged"

    resolved = alerts_client.post(
        f"{BASE_URL}/{alert_id}/resolve",
        json={"note": "Resolved by test", "actor": "reviewer"},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["alert_status"] == "resolved"
    assert resolved.json()["resolved_at"]

    invalid = alerts_client.post(f"{BASE_URL}/{alert_id}/acknowledge", json={})
    assert invalid.status_code == 409, invalid.text
    assert invalid.json()["error"] == "invalid_alert_transition"

    note = alerts_client.post(f"{BASE_URL}/{alert_id}/notes", json={"note": "Reviewed entries"})
    assert note.status_code == 201, note.text

    timeline = alerts_client.get(f"{BASE_URL}/{alert_id}/timeline")
    assert timeline.status_code == 200, timeline.text
    statuses = [item["new_status"] for item in timeline.json()]
    assert {"acknowledged", "resolved"}.issubset(statuses)

    asyncio.run(event_dispatcher.publish_pending())
    with test_session_factory() as db:
        types = set(db.scalars(select(EventPublication.event_type).where(EventPublication.merchant_id == settings.demo_merchant_id)).all())
    assert {"alert.acknowledged", "alert.resolved", "alert.note_added"}.issubset(types)

    recent = alerts_client.get("/api/v1/events/recent", params={"limit": 100})
    assert recent.status_code == 200
    assert any(item.get("event_type", "").startswith("alert.") for item in recent.json().get("items", []))


def test_notifications_and_rules_lifecycle(alerts_client, test_session_factory):
    alert_ids, _ = _seed_alerts(test_session_factory)
    before = alerts_client.get(f"{BASE_URL}/summary").json()["unread_notifications"]
    notifications = alerts_client.get(f"{BASE_URL}/notifications")
    assert notifications.status_code == 200, notifications.text
    assert any(item["alert_id"] in alert_ids for item in notifications.json())

    read = alerts_client.post(f"{BASE_URL}/notifications/{alert_ids[0]}/read")
    assert read.status_code == 200, read.text
    assert read.json()["is_read"] is True

    read_all = alerts_client.post(f"{BASE_URL}/notifications/read-all")
    assert read_all.status_code == 200, read_all.text
    after = alerts_client.get(f"{BASE_URL}/summary").json()["unread_notifications"]
    assert after <= before

    rules = alerts_client.get(f"{BASE_URL}/rules")
    assert rules.status_code == 200, rules.text
    assert len(rules.json()) == 12
    rule = next(item for item in rules.json() if item["rule_key"] == "payment_failure_spike")

    patched = alerts_client.patch(
        f"{BASE_URL}/rules/{rule['id']}",
        json={"threshold_value": 9999, "enabled": False},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["threshold_value"] == 9999
    assert patched.json()["enabled"] is False

    versions = alerts_client.get(f"{BASE_URL}/rules/{rule['id']}/versions")
    assert versions.status_code == 200, versions.text
    assert len(versions.json()) >= 2

    preview = alerts_client.post(f"{BASE_URL}/rules/{rule['id']}/test")
    assert preview.status_code == 200, preview.text
    assert preview.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert preview.json()["observations_evaluated"] >= 0

    restored = alerts_client.post(f"{BASE_URL}/rules/{rule['id']}/restore")
    assert restored.status_code == 200, restored.text
    assert restored.json()["threshold_value"] == 2500
    assert restored.json()["enabled"] is True

    invalid = alerts_client.patch(f"{BASE_URL}/rules/{rule['id']}", json={"category": "unknown"})
    assert invalid.status_code == 422, invalid.text


def test_anomaly_model_training_detection_and_export(alerts_client, test_session_factory):
    status_before = alerts_client.get(f"{ANOMALIES_URL}/model/status")
    assert status_before.status_code == 200, status_before.text
    assert status_before.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    train = alerts_client.post(f"{ANOMALIES_URL}/model/train", json={"limit_records": 500})
    assert train.status_code == 200, train.text
    trained = train.json()
    assert trained["trained"] is True
    assert trained["execution_backend"] in {"scikit-learn", "deterministic_fallback"}
    assert trained["training_samples"] > 0
    assert trained["evaluation_samples"] > 0

    metrics = alerts_client.get(f"{ANOMALIES_URL}/model/metrics")
    assert metrics.status_code == 200, metrics.text
    metrics_payload = metrics.json()
    assert metrics_payload["metrics"]["supervised"]["labels_used_as_features"] is False
    assert metrics_payload["synthetic_data_notice"] == SYNTHETIC_NOTICE

    detection = alerts_client.post(
        f"{ANOMALIES_URL}/detect",
        json={"trigger_type": "test", "rule_keys": [], "include_ml": True, "limit_records": 500},
    )
    assert detection.status_code == 200, detection.text
    execution = detection.json()
    assert execution["status"] in {"completed", "partial"}
    assert execution["records_evaluated"] > 0
    assert execution["synthetic_data_notice"] == SYNTHETIC_NOTICE

    notifications = alerts_client.get(f"{BASE_URL}/notifications")
    assert notifications.status_code == 200, notifications.text
    assert any(not item["is_read"] for item in notifications.json())

    anomalies = alerts_client.get(f"{ANOMALIES_URL}", params={"page_size": 50})
    assert anomalies.status_code == 200, anomalies.text
    assert anomalies.json()["total"] > 0

    summary = alerts_client.get(f"{ANOMALIES_URL}/summary")
    assert summary.status_code == 200, summary.text
    summary_payload = summary.json()
    assert summary_payload["total_detections"] > 0
    assert summary_payload["by_kind"]
    assert summary_payload["synthetic_data_notice"] == SYNTHETIC_NOTICE

    exported = alerts_client.get(f"{BASE_URL}/export", params={"page_size": 10})
    assert exported.status_code == 200
    assert SYNTHETIC_NOTICE in exported.content.decode("utf-8")
