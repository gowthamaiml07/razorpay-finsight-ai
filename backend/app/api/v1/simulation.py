import csv
import io
import re
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.api.v1.deps import DbSession, require_local_simulation_control
from app.core.enums import SimulationOperationStatus, SimulationRunStatus
from app.schemas.scenarios import (
    ScenarioDefinitionsOut,
    ScenarioExecutionOut,
    ScenarioExecutionsOut,
    ScenarioQueuedOut,
)
from app.schemas.settings import SYNTHETIC_NOTICE
from app.schemas.simulation import (
    CircuitBreakerResetIn,
    ScenarioRunIn,
    SimulationAnomalyTriggerIn,
    SimulationAnomalyTriggerOut,
    SimulationConfigIn,
    SimulationConfigPatchIn,
    SimulationEventsOut,
    SimulationMetricsOut,
    SimulationOperationOut,
    SimulationOperationsOut,
    SimulationRunOut,
    SimulationRunsOut,
    SimulationSessionOut,
    SimulationSessionsOut,
    SimulationStartIn,
    SimulationStatusOut,
)
from app.services import simulation_config as simulation_config_service
from app.services import simulation_scenarios as scenarios_service
from app.services.simulation import simulation_manager

router = APIRouter(prefix="/simulation", tags=["simulation"])

LocalControl = Annotated[None, Depends(require_local_simulation_control)]

CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"} and not CSV_NUMERIC_PATTERN.fullmatch(text):
        return "'" + text
    return text


@router.get("/status", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
def simulation_status(db: DbSession) -> SimulationStatusOut:
    return SimulationStatusOut.model_validate(simulation_manager.status(db))


@router.post("/start", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def start_simulation(
    payload: SimulationStartIn,
    db: DbSession,
    _: LocalControl,
) -> SimulationStatusOut:
    result = await simulation_manager.start(db, payload.speed, payload.max_transactions)
    return SimulationStatusOut.model_validate(result)


@router.post("/pause", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def pause_simulation(db: DbSession, _: LocalControl) -> SimulationStatusOut:
    result = await simulation_manager.pause(db)
    return SimulationStatusOut.model_validate(result)


@router.post("/resume", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def resume_simulation(db: DbSession, _: LocalControl) -> SimulationStatusOut:
    result = await simulation_manager.resume(db)
    return SimulationStatusOut.model_validate(result)


@router.post("/stop", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def stop_simulation(db: DbSession, _: LocalControl) -> SimulationStatusOut:
    result = await simulation_manager.stop(db)
    return SimulationStatusOut.model_validate(result)


@router.get("/config", response_model=dict[str, Any], description=SYNTHETIC_NOTICE)
def get_simulation_config(db: DbSession) -> dict[str, Any]:
    return simulation_config_service.get_config(db)


@router.patch("/config", response_model=dict[str, Any], description=SYNTHETIC_NOTICE)
async def patch_simulation_config(
    payload: SimulationConfigPatchIn,
    db: DbSession,
    _: LocalControl,
) -> dict[str, Any]:
    return await simulation_manager.patch_config(
        db,
        payload.model_dump(exclude_none=True),
        expected_version=payload.expected_version,
    )


@router.put("/config", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def update_simulation_config(
    payload: SimulationConfigIn,
    db: DbSession,
    _: LocalControl,
) -> SimulationStatusOut:
    result = await simulation_manager.update_config(db, payload.speed)
    return SimulationStatusOut.model_validate(result)


@router.post("/config/restore", response_model=dict[str, Any], description=SYNTHETIC_NOTICE)
def restore_simulation_config(
    db: DbSession,
    payload: CircuitBreakerResetIn,
    _: LocalControl,
) -> dict[str, Any]:
    return simulation_config_service.restore_snapshot(
        db,
        simulation_config_service.DEFAULT_SIMULATION_CONFIG,
    )


@router.post("/circuit-breaker/reset", response_model=SimulationStatusOut, description=SYNTHETIC_NOTICE)
async def reset_circuit_breaker(
    payload: CircuitBreakerResetIn,
    db: DbSession,
    _: LocalControl,
) -> SimulationStatusOut:
    result = await simulation_manager.reset_circuit_breaker(db, payload.confirm)
    return SimulationStatusOut.model_validate(result)


@router.get("/live-monitor", response_model=dict[str, Any], description=SYNTHETIC_NOTICE)
def live_monitor(db: DbSession) -> dict[str, Any]:
    return simulation_manager.live_monitor(db)


@router.get("/sessions", response_model=SimulationSessionsOut, description=SYNTHETIC_NOTICE)
def simulation_sessions(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
) -> SimulationSessionsOut:
    return SimulationSessionsOut.model_validate(
        simulation_manager.list_sessions(db, page=page, page_size=page_size)
    )


@router.get(
    "/sessions/export",
    response_class=Response,
    operation_id="simulation_sessions_export",
    description=SYNTHETIC_NOTICE,
)
def simulation_sessions_export(
    db: DbSession,
    status: SimulationRunStatus | None = Query(default=None),
    speed: str | None = Query(default=None, pattern="^[125]$"),
    requested_by: str | None = Query(default=None, max_length=64),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    limit: int = Query(default=5000, ge=1, le=10000),
) -> Response:
    rows = simulation_manager.export_sessions(
        db,
        status=status,
        speed=int(speed) if speed is not None else None,
        requested_by=requested_by,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
    columns = [
        "id",
        "status",
        "speed_multiplier",
        "requested_by",
        "worker_id",
        "started_at",
        "paused_at",
        "resumed_at",
        "stopped_at",
        "generated_transactions",
        "generated_operations",
        "generated_events",
        "failed_operations",
        "generated_refunds",
        "generated_settlements",
        "generated_invoices",
        "generated_alerts",
        "stop_reason",
        "last_error_message",
        "synthetic_data_notice",
    ]
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_csv_cell(row.get(column)) for column in columns])
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="phase15-simulation-sessions.csv"'},
    )


@router.get("/sessions/{run_id}", response_model=SimulationSessionOut, description=SYNTHETIC_NOTICE)
def simulation_session(db: DbSession, run_id: str) -> SimulationSessionOut:
    return SimulationSessionOut.model_validate(simulation_manager.get_session(db, run_id))


@router.get("/scenarios", response_model=ScenarioDefinitionsOut, description=SYNTHETIC_NOTICE)
def scenario_definitions() -> ScenarioDefinitionsOut:
    return ScenarioDefinitionsOut.model_validate(scenarios_service.definitions())


@router.post("/scenarios", response_model=ScenarioQueuedOut, description=SYNTHETIC_NOTICE)
def queue_scenario(
    background_tasks: BackgroundTasks,
    db: DbSession,
    payload: ScenarioRunIn,
    _: LocalControl,
) -> ScenarioQueuedOut:
    return ScenarioQueuedOut.model_validate(
        scenarios_service.queue_scenario(db, background_tasks, payload)
    )


@router.get("/scenarios/executions", response_model=ScenarioExecutionsOut, description=SYNTHETIC_NOTICE)
def scenario_executions(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    status: str | None = Query(default=None, max_length=24),
) -> ScenarioExecutionsOut:
    return ScenarioExecutionsOut.model_validate(
        scenarios_service.list_executions(db, page=page, page_size=page_size, status=status)
    )


@router.get("/scenarios/{execution_id}", response_model=ScenarioExecutionOut, description=SYNTHETIC_NOTICE)
def scenario_execution(db: DbSession, execution_id: str) -> ScenarioExecutionOut:
    return ScenarioExecutionOut.model_validate(scenarios_service.get_execution(db, execution_id))


@router.post("/scenarios/{execution_id}/cancel", response_model=dict[str, Any], description=SYNTHETIC_NOTICE)
def cancel_scenario(
    db: DbSession,
    execution_id: str,
    _: LocalControl,
) -> dict[str, Any]:
    return scenarios_service.cancel_execution(db, execution_id)


@router.post("/anomaly/trigger", response_model=SimulationAnomalyTriggerOut, description=SYNTHETIC_NOTICE)
async def trigger_anomaly(
    payload: SimulationAnomalyTriggerIn,
    db: DbSession,
    _: LocalControl,
) -> SimulationAnomalyTriggerOut:
    result = await simulation_manager.trigger_anomaly(db, payload.scenario)
    return SimulationAnomalyTriggerOut.model_validate(result)


@router.get("/metrics", response_model=SimulationMetricsOut, description=SYNTHETIC_NOTICE)
def simulation_metrics(db: DbSession) -> SimulationMetricsOut:
    return SimulationMetricsOut.model_validate(simulation_manager.metrics(db))


@router.get("/events", response_model=SimulationEventsOut, description=SYNTHETIC_NOTICE)
def simulation_events(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    event_type: Annotated[str | None, Query(max_length=64)] = None,
    simulation_run_id: Annotated[str | None, Query(max_length=36)] = None,
    cursor: Annotated[str | None, Query(max_length=32)] = None,
) -> SimulationEventsOut:
    result = simulation_manager.list_events(db, limit, event_type, simulation_run_id, cursor)
    return SimulationEventsOut.model_validate(result)


@router.get("/runs", response_model=SimulationRunsOut, description=SYNTHETIC_NOTICE)
def simulation_runs(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
) -> SimulationRunsOut:
    result = simulation_manager.list_runs(db, limit)
    return SimulationRunsOut.model_validate(result)


@router.get("/operations", response_model=SimulationOperationsOut, description=SYNTHETIC_NOTICE)
def simulation_operations(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    status: SimulationOperationStatus | None = None,
) -> SimulationOperationsOut:
    result = simulation_manager.list_operations(db, limit, status)
    return SimulationOperationsOut.model_validate(result)
