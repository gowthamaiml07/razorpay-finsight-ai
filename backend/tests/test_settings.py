import csv
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.version import APP_VERSION
from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DetectionMethod,
    SimulationOperationType,
    SimulationRunStatus,
)
from app.models import Alert, AlertNotification, AlertRuleEvaluation, FinancialEvent, SimulationRun
from app.models.common import new_id
from app.schemas.settings import ANOMALY_DEFAULTS, SYNTHETIC_NOTICE
from app.schemas.simulation import ScenarioRunIn
from app.services import alert_rules, alerts as alerts_service
from app.services import simulation_config as simulation_config_service
from app.services import simulation_scenarios as scenarios_service
from app.services.financial import MerchantService, utcnow
from app.services.simulation import operations as simulation_operations

SETTINGS_URL = "/api/v1/settings"
SIMULATION_URL = "/api/v1/simulation"


def test_phase15_openapi_operations_carry_exact_notice(client):
    schema = client.get("/openapi.json").json()
    operations = [
        ("/api/v1/settings", "get"),
        ("/api/v1/settings/restore-defaults", "post"),
        ("/api/v1/settings/export", "get"),
        ("/api/v1/settings/export", "post"),
        ("/api/v1/settings/activity", "get"),
        ("/api/v1/settings/activity/{change_id}", "get"),
        ("/api/v1/settings/system-health", "get"),
        ("/api/v1/settings/data-summary", "get"),
        ("/api/v1/settings/diagnostics", "get"),
        ("/api/v1/settings/model-management", "get"),
        ("/api/v1/settings/model-management/train", "post"),
        ("/api/v1/settings/model-management/{metadata_id}/activate", "post"),
        ("/api/v1/settings/model-management/{metadata_id}/restore", "post"),
        ("/api/v1/settings/{category}", "get"),
        ("/api/v1/settings/{category}", "patch"),
        ("/api/v1/simulation/status", "get"),
        ("/api/v1/simulation/start", "post"),
        ("/api/v1/simulation/pause", "post"),
        ("/api/v1/simulation/resume", "post"),
        ("/api/v1/simulation/stop", "post"),
        ("/api/v1/simulation/config", "get"),
        ("/api/v1/simulation/config", "patch"),
        ("/api/v1/simulation/config", "put"),
        ("/api/v1/simulation/config/restore", "post"),
        ("/api/v1/simulation/circuit-breaker/reset", "post"),
        ("/api/v1/simulation/live-monitor", "get"),
        ("/api/v1/simulation/sessions", "get"),
        ("/api/v1/simulation/sessions/export", "get"),
        ("/api/v1/simulation/sessions/{run_id}", "get"),
        ("/api/v1/simulation/scenarios", "get"),
        ("/api/v1/simulation/scenarios", "post"),
        ("/api/v1/simulation/scenarios/executions", "get"),
        ("/api/v1/simulation/scenarios/{execution_id}", "get"),
        ("/api/v1/simulation/scenarios/{execution_id}/cancel", "post"),
        ("/api/v1/simulation/anomaly/trigger", "post"),
        ("/api/v1/simulation/metrics", "get"),
        ("/api/v1/simulation/events", "get"),
        ("/api/v1/simulation/runs", "get"),
        ("/api/v1/simulation/operations", "get"),
    ]
    for path, method in operations:
        assert schema["paths"][path][method]["description"] == SYNTHETIC_NOTICE, (path, method)


def test_settings_aggregate_patch_activity_export_and_restore(client):
    aggregate = client.get(SETTINGS_URL)
    assert aggregate.status_code == 200, aggregate.text
    payload = aggregate.json()
    assert payload["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert payload["timezone"] == "Asia/Kolkata"
    assert payload["currency"] == "INR"
    assert payload["general"]["preferred_financial_period"] == "Apr-Mar"
    version = int(payload["configuration_version"])

    patched = client.patch(
        f"{SETTINGS_URL}/general",
        json={"expected_version": version, "page_size": 50},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["page_size"] == 50
    assert patched.json()["configuration_version"] == version + 1

    conflict = client.patch(
        f"{SETTINGS_URL}/general",
        json={"expected_version": version, "page_size": 30},
    )
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["error"] == "configuration_version_conflict"

    category = client.get(f"{SETTINGS_URL}/general")
    assert category.status_code == 200, category.text
    assert category.json()["page_size"] == 50

    activity = client.get(f"{SETTINGS_URL}/activity", params={"category": "general"})
    assert activity.status_code == 200, activity.text
    assert activity.json()["total"] >= 1
    assert all(item["category"] == "general" for item in activity.json()["items"])

    exported = client.post(f"{SETTINGS_URL}/export", json={"categories": ["general"]})
    assert exported.status_code == 200, exported.text
    exported_payload = exported.json()
    assert exported_payload["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert exported_payload["general"]["page_size"] == 50
    assert exported_payload["simulation_config"]["speed"] in {1, 2, 5}

    restored = client.post(
        f"{SETTINGS_URL}/restore-defaults",
        json={"categories": ["general"], "confirm": True},
    )
    assert restored.status_code == 200, restored.text
    assert "general" in restored.json()["restored_categories"]
    assert client.get(f"{SETTINGS_URL}/general").json()["page_size"] == 25

    for path in ("system-health", "data-summary", "diagnostics", "model-management"):
        response = client.get(f"{SETTINGS_URL}/{path}")
        assert response.status_code == 200, response.text
        assert response.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert client.get(f"{SETTINGS_URL}/system-health").json()["version"] == APP_VERSION


def test_simulation_config_sessions_and_scenario_definitions(client):
    config = client.get(f"{SIMULATION_URL}/config")
    assert config.status_code == 200, config.text
    assert config.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE
    version = int(config.json()["version"])
    new_batch_size = 7 if int(config.json()["settlement_batch_size"]) != 7 else 8

    patched = client.patch(
        f"{SIMULATION_URL}/config",
        json={"expected_version": version, "settlement_batch_size": new_batch_size},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["settlement_batch_size"] == new_batch_size
    assert patched.json()["version"] >= version + 1
    assert patched.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    invalid = client.patch(
        f"{SIMULATION_URL}/config",
        json={"payment_success_bps": 5000, "payment_failure_bps": 800},
    )
    assert invalid.status_code == 422, invalid.text
    assert invalid.json()["error"] == "invalid_payment_outcomes"

    restored = client.post(
        f"{SIMULATION_URL}/config/restore",
        json={"confirm": True},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["speed"] == 1

    sessions = client.get(f"{SIMULATION_URL}/sessions")
    assert sessions.status_code == 200, sessions.text
    assert sessions.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE
    assert sessions.json()["total"] >= 0
    assert sessions.json()["page_size"] == 25

    monitor = client.get(f"{SIMULATION_URL}/live-monitor")
    assert monitor.status_code == 200, monitor.text
    assert monitor.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    definitions = client.get(f"{SIMULATION_URL}/scenarios")
    assert definitions.status_code == 200, definitions.text
    assert definitions.json()["total"] == 11
    assert definitions.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE

    unconfirmed = client.post(
        f"{SIMULATION_URL}/scenarios",
        json={"scenario_type": "normal_business", "confirm": False},
    )
    assert unconfirmed.status_code == 422, unconfirmed.text
    assert unconfirmed.json()["error"] == "confirmation_required"

    executions = client.get(f"{SIMULATION_URL}/scenarios/executions")
    assert executions.status_code == 200, executions.text
    assert executions.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE


class _ImmediateBackgroundTasks:
    def __init__(self) -> None:
        self.tasks: list[tuple[object, tuple[object, ...]]] = []

    def add_task(self, function: object, *args: object) -> None:
        self.tasks.append((function, args))


def test_scenario_worker_executes_bounded_operations_and_restores_config(client, test_session_factory, monkeypatch):
    monkeypatch.setattr(scenarios_service, "scenarios_session_factory", test_session_factory)
    tasks = _ImmediateBackgroundTasks()
    with test_session_factory() as db:
        initial = simulation_config_service.get_config(db)
        queued = scenarios_service.queue_scenario(
            db,
            tasks,
            ScenarioRunIn(
                scenario_type="normal_business",
                confirm=True,
                max_operations=2,
                duration_seconds=10,
            ),
        )
    assert queued["status"] == "pending"

    worker_function, worker_args = tasks.tasks[0]
    worker_function(*worker_args)

    with test_session_factory() as db:
        execution = scenarios_service.get_execution(db, queued["id"])
        assert execution.status == "completed"
        assert execution.result["executed_operations"] >= 1
        assert execution.result["synthetic_data_notice"] == SYNTHETIC_NOTICE
        assert execution.generated_record_refs
        assert execution.result["generated_record_refs"] == execution.generated_record_refs
        restored = simulation_config_service.get_config(db)
        assert restored["speed"] == initial["speed"]
        assert restored["version"] >= initial["version"]
    detail = client.get(f"{SIMULATION_URL}/scenarios/{queued['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["generated_record_refs"] == execution.generated_record_refs


def test_notification_preferences_filter_notifications_but_not_alerts(client, test_session_factory):
    patched = client.patch(f"{SETTINGS_URL}/notifications", json={"in_app_enabled": False})
    assert patched.status_code == 200, patched.text
    assert patched.json()["in_app_enabled"] is False

    token = uuid4().hex[:8]
    alert_id = new_id()
    with test_session_factory() as db:
        db.add(
            Alert(
                id=alert_id,
                merchant_id=settings.demo_merchant_id,
                alert_type=AlertType.SETTLEMENT_DISCREPANCY,
                severity=AlertSeverity.DANGER,
                title=f"phase15 notification preference {token}",
                description="Seeded directly by tests.",
                entity_type="settlement",
                entity_id=f"phase15-notification-{token}",
                alert_status=AlertStatus.OPEN,
                category="settlements",
                detection_method=DetectionMethod.RULE,
                fingerprint=f"phase15-notification-{token}",
                severity_level="critical",
                observed_value_paise=10_000,
                last_occurred_at=utcnow(),
                occurrence_count=1,
                alert_metadata={"synthetic_data_notice": SYNTHETIC_NOTICE},
            )
        )
        db.add(
            AlertNotification(
                id=new_id(),
                merchant_id=settings.demo_merchant_id,
                alert_id=alert_id,
                is_read=False,
            )
        )
        db.commit()

    notifications = client.get("/api/v1/alerts/notifications")
    assert notifications.status_code == 200, notifications.text
    assert alert_id not in {item["alert_id"] for item in notifications.json()}

    alerts = client.get("/api/v1/alerts", params={"search": token})
    assert alerts.status_code == 200, alerts.text
    assert alert_id in {item["id"] for item in alerts.json()["items"]}

    enabled = client.patch(f"{SETTINGS_URL}/notifications", json={"in_app_enabled": True})
    assert enabled.status_code == 200, enabled.text
    notifications = client.get("/api/v1/alerts/notifications")
    assert alert_id in {item["alert_id"] for item in notifications.json()}


def test_anomaly_preferences_are_persisted_and_bounded(client):
    patched = client.patch(
        f"{SETTINGS_URL}/anomaly-detection",
        json={
            "enabled_categories": ["payments"],
            "include_ml": False,
            "min_sample_size": 5,
        },
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["enabled_categories"] == ["payments"]
    assert patched.json()["include_ml"] is False
    assert patched.json()["min_sample_size"] == 5
    assert patched.json()["model_threshold_note"] == "Anomaly scores are not fraud probabilities."
    assert patched.json()["synthetic_data_notice"] == SYNTHETIC_NOTICE


@pytest.mark.parametrize("category", ["general", "notifications", "anomaly-detection"])
def test_settings_category_uses_server_controlled_merchant(client, category):
    payload = client.get(f"{SETTINGS_URL}/{category}").json()
    assert "merchant_id" not in payload
    assert payload["data_mode"] == "synthetic"
    assert payload["synthetic_data_notice"] == SYNTHETIC_NOTICE


def test_scenario_definitions_expose_user_facing_fields(client):
    response = client.get(f"{SIMULATION_URL}/scenarios")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 11
    required = {
        "supported_effects": list,
        "expected_behavior": str,
        "estimated_operations": int,
        "limitations": list,
        "confirmation_required": bool,
        "anomaly_required": bool,
    }
    for item in items:
        for field, expected_type in required.items():
            assert field in item, item["id"]
            assert isinstance(item[field], expected_type), (item["id"], field)
        assert item["supported_effects"], item["id"]
        assert item["expected_behavior"], item["id"]
        assert item["estimated_operations"] > 0, item["id"]
        assert item["limitations"], item["id"]
        assert item["confirmation_required"] is True, item["id"]
    assert {item["id"] for item in items if item["anomaly_required"]} == set(
        scenarios_service.ANOMALY_SCENARIOS
    )


def test_simulation_sessions_export_returns_filtered_csv(client, test_session_factory):
    now = utcnow()
    with test_session_factory() as db:
        for status, speed, requested_by, started_at in [
            (SimulationRunStatus.STOPPED, 1, "export_alpha", now - timedelta(minutes=5)),
            (SimulationRunStatus.RUNNING, 2, "export_alpha", now - timedelta(minutes=4)),
            (SimulationRunStatus.STOPPED, 2, "export_beta", now - timedelta(minutes=3)),
        ]:
            db.add(
                SimulationRun(
                    id=new_id(),
                    merchant_id=settings.demo_merchant_id,
                    status=status,
                    speed_multiplier=speed,
                    requested_by=requested_by,
                    worker_id="phase15_export_test",
                    max_runtime_minutes=1,
                    max_transactions=100,
                    started_at=started_at,
                    parameters={},
                )
            )
        db.commit()

    response = client.get(
        f"{SIMULATION_URL}/sessions/export",
        params={
            "status": "stopped",
            "speed": 1,
            "requested_by": "export_alpha",
            "start_date": (now - timedelta(minutes=10)).isoformat(),
            "end_date": (now + timedelta(minutes=1)).isoformat(),
            "limit": 50,
        },
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="phase15-simulation-sessions.csv"' in response.headers["content-disposition"]
    rows = list(csv.DictReader(response.text.splitlines()))
    assert rows
    assert all(row["status"] == "stopped" for row in rows)
    assert all(row["speed_multiplier"] == "1" for row in rows)
    assert all(row["requested_by"] == "export_alpha" for row in rows)
    assert all(row["synthetic_data_notice"] == SYNTHETIC_NOTICE for row in rows)


def test_scenario_cancellation_is_idempotent_and_never_completes(client, test_session_factory, monkeypatch):
    monkeypatch.setattr(scenarios_service, "scenarios_session_factory", test_session_factory)
    with test_session_factory() as db:
        initial = simulation_config_service.get_config(db)
    queued = None
    with test_session_factory() as db:
        tasks = _ImmediateBackgroundTasks()
        queued = scenarios_service.queue_scenario(
            db,
            tasks,
            ScenarioRunIn(
                scenario_type="normal_business",
                confirm=True,
                max_operations=6,
                duration_seconds=30,
            ),
        )
    worker_function, worker_args = tasks.tasks[0]
    first_cancel = client.post(f"{SIMULATION_URL}/scenarios/{queued['id']}/cancel")
    assert first_cancel.status_code == 200, first_cancel.text
    worker_function(*worker_args)
    with test_session_factory() as db:
        execution = scenarios_service.get_execution(db, queued["id"])
        assert execution.status == "cancelled"
        assert execution.result["cancelled"] is True
        assert "generated_record_refs" in execution.result
        completed = db.scalar(
            select(FinancialEvent.event_id).where(
                FinancialEvent.entity_id == queued["id"],
                FinancialEvent.event_type == "simulation.scenario_completed",
            )
        )
        assert completed is None
        terminal = db.scalars(
            select(FinancialEvent.event_id).where(
                FinancialEvent.entity_id == queued["id"],
                FinancialEvent.event_type.in_(
                    ("simulation.scenario_failed", "simulation.scenario_cancelled")
                ),
            )
        ).all()
        assert len(terminal) == 1
        restored = simulation_config_service.get_config(db)
        assert restored["speed"] == initial["speed"]
    second_cancel = client.post(f"{SIMULATION_URL}/scenarios/{queued['id']}/cancel")
    assert second_cancel.status_code == 200, second_cancel.text
    assert second_cancel.json()["status"] == "cancelled"
    with test_session_factory() as db:
        terminal_after = db.scalars(
            select(FinancialEvent.event_id).where(
                FinancialEvent.entity_id == queued["id"],
                FinancialEvent.event_type.in_(
                    ("simulation.scenario_failed", "simulation.scenario_cancelled")
                ),
            )
        ).all()
        assert len(terminal_after) == 1


def test_scenario_worker_stops_cooperatively_on_cancellation(client, test_session_factory, monkeypatch):
    monkeypatch.setattr(scenarios_service, "scenarios_session_factory", test_session_factory)
    original_claim = scenarios_service.claim_operation
    calls = {"count": 0}

    def _cancel_on_second_claim(db, run_id, worker_id):
        calls["count"] += 1
        if calls["count"] == 2:
            response = client.post(f"{SIMULATION_URL}/scenarios/{execution_id}/cancel")
            assert response.status_code == 200, response.text
        return original_claim(db, run_id, worker_id)

    monkeypatch.setattr(scenarios_service, "claim_operation", _cancel_on_second_claim)
    with test_session_factory() as db:
        tasks = _ImmediateBackgroundTasks()
        queued = scenarios_service.queue_scenario(
            db,
            tasks,
            ScenarioRunIn(
                scenario_type="normal_business",
                confirm=True,
                max_operations=8,
                duration_seconds=30,
            ),
        )
    execution_id = queued["id"]
    worker_function, worker_args = tasks.tasks[0]
    worker_function(*worker_args)
    with test_session_factory() as db:
        execution = scenarios_service.get_execution(db, execution_id)
        assert execution.status == "cancelled"
        assert execution.result["executed_operations"] < 8
        assert execution.generated_record_refs
        assert execution.result["generated_record_refs"] == execution.generated_record_refs
        run = db.get(SimulationRun, execution.simulation_run_id)
        assert run.stop_reason == "scenario_cancelled"
        completed = db.scalar(
            select(FinancialEvent.event_id).where(
                FinancialEvent.entity_id == execution_id,
                FinancialEvent.event_type == "simulation.scenario_completed",
            )
        )
        assert completed is None


def test_scheduler_uses_authoritative_configured_queue_limit(test_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "simulation_max_queued_operations", 5000)
    with test_session_factory() as db:
        run_id = new_id()
        db.add(
            SimulationRun(
                id=run_id,
                merchant_id=settings.demo_merchant_id,
                status=SimulationRunStatus.RUNNING,
                speed_multiplier=1,
                requested_by="phase15_test",
                worker_id="phase15_test",
                max_runtime_minutes=1,
                max_transactions=100,
                started_at=utcnow(),
                parameters={},
            )
        )
        db.commit()
        simulation_config_service.apply_patch(db, {"max_queued_operations": 20}, source="phase15_test")
        created = [
            item
            for item in (
                simulation_operations.schedule_operation(
                    db, run_id, SimulationOperationType.CREATE_PAYMENT, utcnow(), {}, 100
                )
                for _ in range(25)
            )
            if item is not None
        ]
        db.commit()
        assert len(created) == 20
        assert simulation_operations.count_pending_operations(db, run_id) == 20
        simulation_config_service.restore_snapshot(
            db, simulation_config_service.DEFAULT_SIMULATION_CONFIG
        )

    monkeypatch.setattr(simulation_config_service, "get_row", lambda db, create=True: None)
    monkeypatch.setattr(settings, "simulation_max_queued_operations", 3)
    with test_session_factory() as db:
        legacy_run_id = new_id()
        db.add(
            SimulationRun(
                id=legacy_run_id,
                merchant_id=settings.demo_merchant_id,
                status=SimulationRunStatus.RUNNING,
                speed_multiplier=1,
                requested_by="phase15_test",
                worker_id="phase15_test",
                max_runtime_minutes=1,
                max_transactions=100,
                started_at=utcnow(),
                parameters={},
            )
        )
        db.commit()
        created_legacy = [
            item
            for item in (
                simulation_operations.schedule_operation(
                    db, legacy_run_id, SimulationOperationType.CREATE_PAYMENT, utcnow(), {}, 100
                )
                for _ in range(5)
            )
            if item is not None
        ]
        db.commit()
        assert len(created_legacy) == 3


def test_scenario_expected_version_conflict_fails_without_patch(client, test_session_factory, monkeypatch):
    monkeypatch.setattr(scenarios_service, "scenarios_session_factory", test_session_factory)
    with test_session_factory() as db:
        before = simulation_config_service.get_config(db)
    with test_session_factory() as db:
        tasks = _ImmediateBackgroundTasks()
        queued = scenarios_service.queue_scenario(
            db,
            tasks,
            ScenarioRunIn(
                scenario_type="high_volume",
                confirm=True,
                max_operations=2,
                expected_version=int(before["version"]) + 1,
            ),
        )
    worker_function, worker_args = tasks.tasks[0]
    worker_function(*worker_args)
    with test_session_factory() as db:
        execution = scenarios_service.get_execution(db, queued["id"])
        assert execution.status == "failed"
        assert "configuration_version_conflict" in (execution.failure_message or "")
        assert execution.generated_record_refs == []
        assert execution.result["generated_record_refs"] == []
        current = simulation_config_service.get_config(db)
        assert current["version"] == before["version"]
        assert current["speed"] == before["speed"]
        event = db.scalar(
            select(FinancialEvent.event_id).where(
                FinancialEvent.entity_id == queued["id"],
                FinancialEvent.event_type == "simulation.scenario_failed",
            )
        )
        assert event is not None


def test_anomaly_window_preference_filters_detection_observations(client, test_session_factory, monkeypatch):
    patched = client.patch(
        f"{SETTINGS_URL}/anomaly-detection",
        json={
            "enabled_categories": ["payments"],
            "include_ml": False,
            "min_sample_size": 1,
            "statistical_window_days": 7,
        },
    )
    assert patched.status_code == 200, patched.text
    now = utcnow()
    stale = alerts_service.Observation(
        value=100,
        sample_size=1,
        window_start=now - timedelta(days=9),
        window_end=now - timedelta(days=9) + timedelta(seconds=1),
        entity_type="transaction",
        entity_id="phase15-window-stale",
        details={},
        evidence=[],
    )
    fresh = alerts_service.Observation(
        value=100,
        sample_size=1,
        window_start=now - timedelta(days=2),
        window_end=now - timedelta(days=2) + timedelta(seconds=1),
        entity_type="transaction",
        entity_id="phase15-window-fresh",
        details={},
        evidence=[],
    )
    monkeypatch.setattr(
        alerts_service,
        "build_observations",
        lambda db, rule, end=None, limit=5000: [stale, fresh],
    )
    with test_session_factory() as db:
        result = alerts_service.detect(
            db,
            trigger_type="manual",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        evaluations = db.scalars(
            select(AlertRuleEvaluation).where(AlertRuleEvaluation.execution_id == result["id"])
        ).all()
        assert result["status"] == "completed"
        assert len(evaluations) == 1
        assert evaluations[0].window_start == fresh.window_start


def test_default_detection_preferences_keep_manual_detection_immediate(client, test_session_factory, monkeypatch):
    restored = client.post(
        f"{SETTINGS_URL}/restore-defaults",
        json={"categories": ["anomaly-detection"], "confirm": True},
    )
    assert restored.status_code == 200, restored.text
    preferences = client.get(f"{SETTINGS_URL}/anomaly-detection").json()
    assert preferences["statistical_window_days"] == ANOMALY_DEFAULTS["statistical_window_days"]
    assert preferences["evaluation_interval_minutes"] == ANOMALY_DEFAULTS["evaluation_interval_minutes"]
    assert preferences["detection_cooldown_minutes"] == ANOMALY_DEFAULTS["detection_cooldown_minutes"]
    now = utcnow()
    recent = alerts_service.Observation(
        value=100,
        sample_size=1,
        window_start=now - timedelta(days=1),
        window_end=now - timedelta(days=1) + timedelta(seconds=1),
        entity_type="transaction",
        entity_id="phase15-default-window",
        details={},
        evidence=[],
    )
    monkeypatch.setattr(
        alerts_service,
        "build_observations",
        lambda db, rule, end=None, limit=5000: [recent],
    )
    with test_session_factory() as db:
        client.patch(
            f"{SETTINGS_URL}/anomaly-detection",
            json={"include_ml": False, "min_sample_size": 1},
        )
        first = alerts_service.detect(
            db,
            trigger_type="manual",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        second = alerts_service.detect(
            db,
            trigger_type="test",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        assert first["status"] == "completed"
        assert second["status"] == "completed"
        assert first["records_evaluated"] == second["records_evaluated"] == 1


def test_default_detection_finds_recent_eligible_anomaly_and_notifies(client, test_session_factory, monkeypatch):
    for category in ("anomaly-detection", "notifications"):
        restored = client.post(
            f"{SETTINGS_URL}/restore-defaults",
            json={"categories": [category], "confirm": True},
        )
        assert restored.status_code == 200, restored.text
    now = utcnow()
    stale = alerts_service.Observation(
        value=200,
        sample_size=200,
        window_start=now - timedelta(days=40),
        window_end=now - timedelta(days=40) + timedelta(seconds=1),
        entity_type="merchant",
        entity_id="phase15-default-overdue-stale",
        details={},
        evidence=[],
    )
    baseline = alerts_service.Observation(
        value=2,
        sample_size=2,
        window_start=now - timedelta(days=5),
        window_end=now - timedelta(days=5) + timedelta(seconds=1),
        entity_type="merchant",
        entity_id="phase15-default-overdue-baseline",
        details={},
        evidence=[],
    )
    spike = alerts_service.Observation(
        value=60,
        sample_size=60,
        window_start=now - timedelta(days=4),
        window_end=now - timedelta(days=4) + timedelta(seconds=1),
        entity_type="merchant",
        entity_id="phase15-default-overdue-spike",
        details={},
        evidence=[],
    )
    latest_small = alerts_service.Observation(
        value=1,
        sample_size=1,
        window_start=now - timedelta(days=1),
        window_end=now - timedelta(days=1) + timedelta(seconds=1),
        entity_type="merchant",
        entity_id="phase15-default-overdue-latest",
        details={},
        evidence=[],
    )
    monkeypatch.setattr(
        alerts_service,
        "build_observations",
        lambda db, rule, end=None, limit=5000: [stale, baseline, spike, latest_small],
    )
    with test_session_factory() as db:
        result = alerts_service.detect(
            db,
            trigger_type="test",
            rule_keys=["overdue_invoice"],
            include_ml=False,
            limit_records=40,
        )
        evaluations = db.scalars(
            select(AlertRuleEvaluation).where(AlertRuleEvaluation.execution_id == result["id"])
        ).all()
    assert result["status"] == "completed"
    assert result["alerts_created"] == 1
    assert result["records_evaluated"] == 1
    assert [item.window_start for item in evaluations] == [spike.window_start]
    notifications = client.get("/api/v1/alerts/notifications").json()
    assert any(not item["is_read"] and item["title"] == "Overdue invoice" for item in notifications)


def test_detection_cooldown_preference_overrides_rule_cooldown(client, test_session_factory):
    patched = client.patch(
        f"{SETTINGS_URL}/anomaly-detection",
        json={"detection_cooldown_minutes": 600},
    )
    assert patched.status_code == 200, patched.text
    with test_session_factory() as db:
        rule = next(
            item
            for item in alert_rules.ensure_default_rules(db)
            if item.rule_key == "payment_failure_spike"
        )
        now = utcnow()
        observation = alerts_service.Observation(
            value=100,
            sample_size=1,
            window_start=now - timedelta(days=1),
            window_end=now - timedelta(days=1) + timedelta(seconds=1),
            entity_type="transaction",
            entity_id=f"phase15-cooldown-{uuid4().hex[:8]}",
            details={},
            evidence=[],
        )
        kwargs = {
            "rule": rule,
            "observation": observation,
            "detection_method": DetectionMethod.RULE,
            "anomaly_score": 0.0,
            "threshold": 0.0,
            "severity": rule.severity,
            "version": rule.rule_version,
            "now": now,
            "events": [],
        }
        alert_id, created = alerts_service._persist_detection(db, **kwargs)
        assert created is True
        kwargs["now"] = now + timedelta(minutes=61)
        alerts_service._persist_detection(db, **kwargs)
        suppressed = db.get(Alert, alert_id)
        assert suppressed.occurrence_count == 1
        db.commit()
    relaxed = client.patch(
        f"{SETTINGS_URL}/anomaly-detection",
        json={"detection_cooldown_minutes": 10},
    )
    assert relaxed.status_code == 200, relaxed.text
    with test_session_factory() as db:
        rule = next(
            item
            for item in alert_rules.ensure_default_rules(db)
            if item.rule_key == "payment_failure_spike"
        )
        alert = db.scalar(select(Alert).where(Alert.id == alert_id))
        fingerprint = alert.fingerprint
        observation = alerts_service.Observation(
            value=100,
            sample_size=1,
            window_start=alert.last_occurred_at - timedelta(days=1),
            window_end=alert.last_occurred_at - timedelta(days=1) + timedelta(seconds=1),
            entity_type=observation.entity_type,
            entity_id=observation.entity_id,
            details={},
            evidence=[],
        )
        alerts_service._persist_detection(
            db,
            rule=rule,
            observation=observation,
            detection_method=DetectionMethod.RULE,
            anomaly_score=0.0,
            threshold=0.0,
            severity=rule.severity,
            version=rule.rule_version,
            now=alert.last_occurred_at + timedelta(minutes=61),
            events=[],
        )
        db.flush()
        assert int(alert.occurrence_count) == 2
        assert alert.fingerprint == fingerprint


def test_evaluation_interval_preference_skips_only_automatic_detection(client, test_session_factory, monkeypatch):
    patched = client.patch(
        f"{SETTINGS_URL}/anomaly-detection",
        json={
            "enabled_categories": ["payments"],
            "include_ml": False,
            "min_sample_size": 1,
            "evaluation_interval_minutes": 15,
        },
    )
    assert patched.status_code == 200, patched.text
    now = utcnow()
    observation = alerts_service.Observation(
        value=100,
        sample_size=1,
        window_start=now - timedelta(days=1),
        window_end=now - timedelta(days=1) + timedelta(seconds=1),
        entity_type="transaction",
        entity_id="phase15-evaluation-interval",
        details={},
        evidence=[],
    )
    monkeypatch.setattr(
        alerts_service,
        "build_observations",
        lambda db, rule, end=None, limit=5000: [observation],
    )
    with test_session_factory() as db:
        first = alerts_service.detect(
            db,
            trigger_type="scheduled",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        skipped = alerts_service.detect(
            db,
            trigger_type="scheduled",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        manual = alerts_service.detect(
            db,
            trigger_type="manual",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        test_run = alerts_service.detect(
            db,
            trigger_type="test",
            rule_keys=["unusual_transaction_amount"],
            include_ml=False,
        )
        assert first["status"] == "completed"
        assert skipped["status"] == "completed"
        skipped_execution = alerts_service.get_execution(db, skipped["id"])
        assert skipped_execution.details["skipped"] is True
        assert skipped_execution.details["skipped_reason"] == "evaluation_interval_minutes"
        assert skipped["records_evaluated"] == 0
        assert manual["status"] == "completed"
        assert test_run["status"] == "completed"
        assert manual["records_evaluated"] == test_run["records_evaluated"] == 1


def test_group_similar_notification_preference_groups_without_losing_detail(client, test_session_factory):
    alert_ids: list[str] = []
    token = uuid4().hex[:8]
    with test_session_factory() as db:
        for index in range(2):
            alert_id = new_id()
            alert_ids.append(alert_id)
            db.add(
                Alert(
                    id=alert_id,
                    merchant_id=settings.demo_merchant_id,
                    alert_type=AlertType.SETTLEMENT_DISCREPANCY,
                    severity=AlertSeverity.DANGER,
                    title=f"phase15 grouped notification {token} {index}",
                    description="Seeded directly by tests.",
                    entity_type="settlement",
                    entity_id=f"phase15-group-{token}-{index}",
                    alert_status=AlertStatus.OPEN,
                    category="settlements",
                    detection_method=DetectionMethod.RULE,
                    fingerprint=f"phase15-group-{token}-{index}",
                    severity_level="high",
                    observed_value_paise=10_000,
                    last_occurred_at=utcnow(),
                    occurrence_count=1,
                    alert_metadata={"synthetic_data_notice": SYNTHETIC_NOTICE},
                )
            )
            db.add(
                AlertNotification(
                    id=new_id(),
                    merchant_id=settings.demo_merchant_id,
                    alert_id=alert_id,
                    is_read=False,
                )
            )
        db.commit()

    enabled = client.patch(f"{SETTINGS_URL}/notifications", json={"group_similar": True})
    assert enabled.status_code == 200, enabled.text
    grouped = client.get("/api/v1/alerts/notifications")
    assert grouped.status_code == 200, grouped.text
    group = next(
        (item for item in grouped.json() if item.get("group_key") == "settlements|high"),
        None,
    )
    assert group is not None
    assert group["group_count"] >= 2
    assert set(alert_ids).issubset(set(group["grouped_alert_ids"]))
    assert set(group) >= {
        "id",
        "alert_id",
        "title",
        "severity",
        "is_read",
        "read_at",
        "created_at",
        "updated_at",
        "synthetic_data_notice",
    }

    disabled = client.patch(f"{SETTINGS_URL}/notifications", json={"group_similar": False})
    assert disabled.status_code == 200, disabled.text
    flat = client.get("/api/v1/alerts/notifications")
    assert flat.status_code == 200, flat.text
    assert set(alert_ids).issubset({item["alert_id"] for item in flat.json()})
    assert all("group_key" not in item and "group_count" not in item for item in flat.json())
