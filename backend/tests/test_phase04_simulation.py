import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models import EventOutbox, FinancialEvent

RunId = str


def _wait_until(predicate: Callable[[], bool], timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.15)
    return False


def _stop(client: TestClient) -> None:
    client.post("/api/v1/simulation/stop")


def _start(client: TestClient) -> str:
    _stop(client)
    response = client.post("/api/v1/simulation/start", json={"speed": 5, "max_transactions": 80})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] in {"starting", "running"}
    run_id = payload["active_run_id"]
    assert run_id
    assert _wait_until(lambda: client.get("/api/v1/simulation/status").json()["status"] == "running")
    return run_id


def _run_events(client: TestClient, run_id: RunId) -> list[dict[str, Any]]:
    response = client.get("/api/v1/simulation/events", params={"simulation_run_id": run_id, "limit": 200})
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_phase04_simulation_lifecycle(client: TestClient) -> None:
    run_id = _start(client)
    assert _wait_until(
        lambda: client.get("/api/v1/simulation/status").json()["generated_transactions"] >= 1,
        timeout=12,
    )

    paused = client.post("/api/v1/simulation/pause")
    assert paused.status_code == 200, paused.text
    assert paused.json()["status"] == "paused"
    paused_events = len(_run_events(client, run_id))
    time.sleep(1.0)
    assert len(_run_events(client, run_id)) == paused_events

    resumed = client.post("/api/v1/simulation/resume")
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "running"

    configured = client.put("/api/v1/simulation/config", json={"speed": 2})
    assert configured.status_code == 200, configured.text
    assert configured.json()["speed"] == 2

    stopped = client.post("/api/v1/simulation/stop")
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["status"] == "stopped"
    stopped_events = len(_run_events(client, run_id))
    time.sleep(1.0)
    assert len(_run_events(client, run_id)) == stopped_events


def test_phase04_simulation_events_are_merchant_scoped_and_sequenced(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    run_id = _start(client)
    assert _wait_until(lambda: len(_run_events(client, run_id)) >= 2, timeout=12)

    events = _run_events(client, run_id)
    assert all(event["merchant_id"] == settings.demo_merchant_id for event in events)
    assert all(event["schema_version"] == "1.0" for event in events)
    assert all(event["simulation_run_id"] == run_id for event in events)
    sequences = [int(event["sequence_number"]) for event in events]
    assert sequences == sorted(sequences, reverse=True)
    assert len(set(sequences)) == len(sequences)

    with test_session_factory() as db:
        pairs = list(
            db.execute(
                select(FinancialEvent.sequence_number, EventOutbox.sequence_number).where(
                    FinancialEvent.merchant_id == settings.demo_merchant_id,
                    FinancialEvent.simulation_run_id == run_id,
                    EventOutbox.event_id == FinancialEvent.event_id,
                )
            ).all()
        )
    assert pairs
    assert all(event_sequence == outbox_sequence for event_sequence, outbox_sequence in pairs)

    _stop(client)


def test_phase04_simulation_rejects_invalid_speed(client: TestClient) -> None:
    _stop(client)
    invalid_start = client.post("/api/v1/simulation/start", json={"speed": 3})
    assert invalid_start.status_code == 422

    invalid_config = client.put("/api/v1/simulation/config", json={"speed": 4})
    assert invalid_config.status_code == 422

    status = client.get("/api/v1/simulation/status")
    assert status.status_code == 200
    assert status.json()["status"] == "stopped"


def test_phase04_metrics_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/simulation/metrics")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] in {"stopped", "starting", "running", "pausing", "paused", "stopping", "error"}
    assert payload["db_pool"]["size"] >= 0
    assert payload["circuit_breaker_state"] in {"closed", "half_open", "open"}


def test_phase04_anomaly_trigger_schedules_operation(client: TestClient) -> None:
    _stop(client)
    inactive = client.post("/api/v1/simulation/anomaly/trigger", json={"scenario": "refund_spike"})
    assert inactive.status_code == 200
    assert inactive.json()["scheduled"] is False

    run_id = _start(client)
    assert _wait_until(
        lambda: any(
            event["event_type"] == "payment.captured"
            for event in _run_events(client, run_id)
        ),
        timeout=15,
    )
    triggered = client.post(
        "/api/v1/simulation/anomaly/trigger",
        json={"scenario": "settlement_discrepancy"},
    )
    assert triggered.status_code == 200, triggered.text
    assert triggered.json()["scheduled"] is True

    assert _wait_until(
        lambda: any(
            event["event_type"] == "anomaly.generated"
            for event in _run_events(client, run_id)
        ),
        timeout=12,
    )

    operations = client.get("/api/v1/simulation/operations", params={"limit": 200})
    assert operations.status_code == 200, operations.text
    assert any(
        operation["operation_type"] == "generate_anomaly"
        for operation in operations.json()["items"]
    )

    _stop(client)
