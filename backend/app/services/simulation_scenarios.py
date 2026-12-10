from __future__ import annotations

import math
import time
from datetime import timedelta
from typing import Any

from fastapi import BackgroundTasks
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    SimulationOperationStatus,
    SimulationOperationType,
    SimulationRunStatus,
)
from app.core.errors import APIError
from app.db.session import SessionLocal
from app.models import FinancialEvent, ScenarioExecution, SimulationRun
from app.models.common import new_id
from app.schemas.settings import SYNTHETIC_NOTICE
from app.services.financial import EventService, MerchantService, not_found, utcnow
from app.services import simulation_config as simulation_config_service
from app.services.simulation.operations import (
    OperationExecutor,
    acquire_advisory_lock,
    claim_operation,
    events_since,
    has_pending_operation,
    highest_sequence,
    schedule_operation,
)

scenarios_session_factory = SessionLocal
WORKER_ID = "phase15-scenario-worker"

SCENARIO_DEFINITIONS: dict[str, dict[str, Any]] = {
    "normal_business": {
        "name": "Normal business mix",
        "description": "Balanced payments, settlements and invoices using the saved simulation configuration.",
        "category": "baseline",
        "default_max_operations": 12,
        "default_speed": 1,
        "config_patch": {},
    },
    "high_volume": {
        "name": "High volume",
        "description": "Short burst of faster payments with a larger bounded operation queue.",
        "category": "volume",
        "default_max_operations": 24,
        "default_speed": 5,
        "config_patch": {
            "payment_success_bps": 9500,
            "payment_failure_bps": 500,
            "payment_pending_bps": 0,
            "max_queued_operations": 600,
        },
    },
    "payment_failure_spike": {
        "name": "Payment failure spike",
        "description": "Elevated payment failure basis points with unchanged financial arithmetic.",
        "category": "payments",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {
            "payment_success_bps": 4000,
            "payment_failure_bps": 6000,
            "payment_pending_bps": 0,
        },
    },
    "increased_refunds": {
        "name": "Increased refunds",
        "description": "More refunds, including a higher full-refund share and no simulated refund failures.",
        "category": "refunds",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {
            "refund_probability_bps": 9000,
            "full_refund_bps": 6000,
            "refund_failure_bps": 0,
        },
    },
    "settlement_delay": {
        "name": "Settlement delay",
        "description": "Smaller payout batches with a longer deterministic settlement delay.",
        "category": "settlements",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {"settlement_batch_size": 3, "settlement_delay_seconds": 30},
    },
    "settlement_discrepancy": {
        "name": "Settlement discrepancy",
        "description": "Payout shortfalls that remain explicitly reconciled against expected amounts.",
        "category": "settlements",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {"settlement_discrepancy_bps": 3000},
    },
    "overdue_invoices": {
        "name": "Overdue invoices",
        "description": "Short due dates and overdue outcomes for generated invoices.",
        "category": "invoices",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {
            "invoice_probability_bps": 9000,
            "invoice_due_days": 1,
            "invoice_paid_bps": 0,
            "invoice_overdue_bps": 10000,
        },
    },
    "unusual_amounts": {
        "name": "Unusual amounts",
        "description": "High-value payments inside a bounded demo run.",
        "category": "payments",
        "default_max_operations": 8,
        "default_speed": 1,
        "config_patch": {"min_amount_paise": 5_000_000, "max_amount_paise": 9_500_000},
    },
    "fee_variance": {
        "name": "Fee variance",
        "description": "Controlled processing-fee variance evidence for review.",
        "category": "integrity",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {"settlement_discrepancy_bps": 2000},
    },
    "tax_data_quality_review": {
        "name": "Tax data quality review",
        "description": "Tax-rate and evidence generation for a bounded data-quality review.",
        "category": "tax",
        "default_max_operations": 12,
        "default_speed": 2,
        "config_patch": {"tax_rates_bps": [1800], "invoice_probability_bps": 8000},
    },
    "mixed_anomalies": {
        "name": "Mixed anomalies",
        "description": "Combined payment, refund, invoice and settlement signals in one bounded run.",
        "category": "mixed",
        "default_max_operations": 16,
        "default_speed": 2,
        "config_patch": {
            "payment_success_bps": 6000,
            "payment_failure_bps": 4000,
            "payment_pending_bps": 0,
            "refund_probability_bps": 6000,
            "invoice_probability_bps": 8000,
            "invoice_paid_bps": 0,
            "invoice_overdue_bps": 10000,
            "settlement_discrepancy_bps": 2000,
        },
    },
}

ANOMALY_SCENARIOS = {
    "settlement_discrepancy": "settlement_discrepancy",
    "fee_variance": "fee_variance",
    "mixed_anomalies": "settlement_discrepancy",
    "tax_data_quality_review": "fee_variance",
    "increased_refunds": "refund_spike",
    "overdue_invoices": "fee_variance",
}

SCENARIO_METADATA: dict[str, dict[str, Any]] = {
    "normal_business": {
        "supported_effects": ["payments", "settlements", "invoices", "refunds"],
        "expected_behavior": "Balanced synthetic payments with bounded follow-on settlements, invoices and refunds using the saved configuration.",
        "estimated_operations": 12,
        "limitations": ["Uses saved configuration only", "Does not create real payments or payouts"],
        "confirmation_required": True,
        "anomaly_required": False,
    },
    "high_volume": {
        "supported_effects": ["payments", "settlements", "queue_capacity"],
        "expected_behavior": "A short bounded burst of faster payments with a larger, still limited, operation queue.",
        "estimated_operations": 24,
        "limitations": ["Queue remains bounded", "Throughput is simulated, not a real load test"],
        "confirmation_required": True,
        "anomaly_required": False,
    },
    "payment_failure_spike": {
        "supported_effects": ["payments", "failed_payments"],
        "expected_behavior": "Elevated payment failure basis points while amounts, fees and taxes keep deterministic arithmetic.",
        "estimated_operations": 12,
        "limitations": ["Failures are synthetic", "No gateway is contacted"],
        "confirmation_required": True,
        "anomaly_required": False,
    },
    "increased_refunds": {
        "supported_effects": ["refunds", "payment_status"],
        "expected_behavior": "More refunds with a higher full-refund share and no simulated refund failures.",
        "estimated_operations": 12,
        "limitations": ["Refunds are synthetic", "No bank or gateway refund is initiated"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
    "settlement_delay": {
        "supported_effects": ["settlements", "processing_delay"],
        "expected_behavior": "Smaller payout batches with a longer deterministic delay before settlement processing.",
        "estimated_operations": 12,
        "limitations": ["Delays are simulated", "Payout references are synthetic"],
        "confirmation_required": True,
        "anomaly_required": False,
    },
    "settlement_discrepancy": {
        "supported_effects": ["settlements", "reconciliation", "alerting"],
        "expected_behavior": "Payout shortfalls remain explicitly reconciled against expected amounts and produce review evidence.",
        "estimated_operations": 12,
        "limitations": ["Shortfalls are simulated", "Not a confirmed financial loss"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
    "overdue_invoices": {
        "supported_effects": ["invoices", "aging", "alerting"],
        "expected_behavior": "Short due dates and overdue outcomes generate bounded invoice aging evidence.",
        "estimated_operations": 12,
        "limitations": ["Invoices are synthetic", "No customer communication is sent"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
    "unusual_amounts": {
        "supported_effects": ["payments", "amount_distribution"],
        "expected_behavior": "High-value payments are generated inside the bounded demo run with deterministic fees and tax.",
        "estimated_operations": 8,
        "limitations": ["Amounts are synthetic", "No real funds move"],
        "confirmation_required": True,
        "anomaly_required": False,
    },
    "fee_variance": {
        "supported_effects": ["settlements", "processing_fees", "alerting"],
        "expected_behavior": "Controlled processing-fee variance evidence is generated for deterministic review.",
        "estimated_operations": 12,
        "limitations": ["Variance is simulated", "Not a confirmed discrepancy"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
    "tax_data_quality_review": {
        "supported_effects": ["tax", "invoices", "evidence"],
        "expected_behavior": "A single tax rate and invoice evidence are generated for a bounded data-quality review.",
        "estimated_operations": 12,
        "limitations": ["Tax records are informational", "Not official GST filings or tax advice"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
    "mixed_anomalies": {
        "supported_effects": ["payments", "refunds", "invoices", "settlements", "alerting"],
        "expected_behavior": "Combined payment, refund, invoice and settlement signals run together in one bounded scenario.",
        "estimated_operations": 16,
        "limitations": ["All signals are synthetic", "Findings require human review"],
        "confirmation_required": True,
        "anomaly_required": True,
    },
}


def definitions() -> dict[str, Any]:
    items = [
        {
            "id": key,
            "name": value["name"],
            "description": value["description"],
            "category": value["category"],
            "default_max_operations": value["default_max_operations"],
            "default_speed": value["default_speed"],
            "config_patch": value["config_patch"],
            **SCENARIO_METADATA[key],
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }
        for key, value in SCENARIO_DEFINITIONS.items()
    ]
    return {
        "items": items,
        "total": len(items),
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def _definition(scenario_type: str) -> dict[str, Any]:
    value = SCENARIO_DEFINITIONS.get(scenario_type)
    if value is None:
        raise APIError(422, "unsupported_scenario", "The requested scenario is not supported.")
    return value


def _config_snapshot(config: dict[str, Any]) -> dict[str, Any]:
    return {key: config.get(key) for key in simulation_config_service.DEFAULT_SIMULATION_CONFIG}


def _active_execution(db: Session) -> ScenarioExecution | None:
    return db.scalar(
        select(ScenarioExecution).where(
            ScenarioExecution.merchant_id == tenant_context.get_merchant_id(),
            ScenarioExecution.status.in_(("pending", "running")),
        )
    )


def queue_scenario(
    db: Session,
    background_tasks: BackgroundTasks,
    payload: Any,
) -> dict[str, Any]:
    scenario_type = payload.scenario_type
    definition = _definition(scenario_type)
    if not payload.confirm:
        raise APIError(422, "confirmation_required", "Scenario execution requires explicit confirmation.")
    if _active_execution(db) is not None:
        raise APIError(
            409,
            "scenario_already_active",
            "Only one synthetic scenario can run at a time.",
        )
    MerchantService(db).ensure_demo_merchant()
    config = simulation_config_service.get_config(db)
    previous_snapshot = _config_snapshot(config)
    selected_speed = int(payload.speed or definition["default_speed"])
    patch = dict(definition["config_patch"])
    patch["speed"] = selected_speed
    simulation_config_service.validate_patch(previous_snapshot, patch)
    max_operations = int(payload.max_operations or definition["default_max_operations"])
    duration_seconds = int(payload.duration_seconds or 30)
    snapshot = simulation_config_service.validate_patch(previous_snapshot, patch)
    expected_version = int(payload.expected_version or config["version"])
    snapshot["expected_version"] = expected_version
    execution = ScenarioExecution(
        id=new_id(),
        merchant_id=tenant_context.get_merchant_id(),
        scenario_type=scenario_type,
        status="pending",
        requested_by="local_demo",
        requested_operations=max_operations,
        speed=selected_speed,
        configuration_snapshot=snapshot,
        previous_configuration_snapshot=previous_snapshot,
        result={
            "duration_seconds": duration_seconds,
            "category": definition["category"],
            "generated_record_refs": [],
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
        generated_record_refs=[],
        simulation_run_id=None,
        confirmation_accepted=True,
    )
    db.add(execution)
    db.flush()
    EventService().record(
        db,
        "simulation.scenario_started",
        execution.id,
        {
            "execution_id": execution.id,
            "scenario_type": scenario_type,
            "requested_operations": max_operations,
            "speed": selected_speed,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
    )
    db.commit()
    background_tasks.add_task(_run_execution, execution.id)
    return {
        "id": execution.id,
        "scenario_type": scenario_type,
        "status": "pending",
        "speed": selected_speed,
        "requested_operations": max_operations,
        "expected_version": expected_version,
        "config_version": int(config["version"]),
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def _increment_run_counters(run: SimulationRun, operation: Any) -> None:
    if operation.operation_type == SimulationOperationType.CREATE_PAYMENT:
        run.generated_transactions += 1
    elif operation.operation_type in {
        SimulationOperationType.CREATE_REFUND,
        SimulationOperationType.PROCESS_REFUND,
    }:
        run.generated_refunds += 1
    elif operation.operation_type in {
        SimulationOperationType.CREATE_SETTLEMENT,
        SimulationOperationType.PROCESS_SETTLEMENT,
    }:
        run.generated_settlements += 1
    elif operation.operation_type in {
        SimulationOperationType.CREATE_INVOICE,
        SimulationOperationType.PAY_INVOICE,
        SimulationOperationType.OVERDUE_INVOICE,
    }:
        run.generated_invoices += 1
    elif operation.operation_type == SimulationOperationType.GENERATE_ANOMALY:
        run.generated_alerts += 1
    run.generated_operations += 1


def _generated_refs(db: Session, run_id: str) -> list[dict[str, Any]]:
    rows = db.execute(
        select(FinancialEvent.event_type, FinancialEvent.entity_id).where(
            FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
            FinancialEvent.simulation_run_id == run_id,
        ).order_by(desc(FinancialEvent.sequence_number))
    ).all()
    seen: set[tuple[str, str]] = set()
    refs: list[dict[str, Any]] = []
    for event_type, entity_id in rows:
        key = (str(event_type), str(entity_id))
        if key in seen:
            continue
        seen.add(key)
        refs.append({"event_type": key[0], "entity_id": key[1]})
        if len(refs) >= 100:
            break
    return refs


def _restore_configuration(db: Session, execution: ScenarioExecution) -> None:
    simulation_config_service.restore_snapshot(
        db,
        execution.previous_configuration_snapshot or {},
    )


def _cancellation_requested(db: Session, execution_id: str) -> bool:
    status = db.scalar(
        select(ScenarioExecution.status).where(
            ScenarioExecution.id == execution_id,
            ScenarioExecution.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    return status == "cancelled"


def _has_terminal_scenario_event(db: Session, execution_id: str) -> bool:
    total = db.scalar(
        select(func.count(FinancialEvent.event_id)).where(
            FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
            FinancialEvent.entity_id == execution_id,
            FinancialEvent.event_type.in_(
                ("simulation.scenario_failed", "simulation.scenario_cancelled")
            ),
        )
    )
    return int(total or 0) > 0


def _result_with_refs(execution: ScenarioExecution, refs: list[dict[str, Any]]) -> dict[str, Any]:
    result = dict(execution.result or {})
    result["generated_record_refs"] = refs
    result["synthetic_data_notice"] = SYNTHETIC_NOTICE
    return result


def _finish_cancelled(
    db: Session,
    execution: ScenarioExecution,
    run: SimulationRun | None,
    executed: int,
) -> None:
    refs = _generated_refs(db, run.id) if run is not None else []
    moment = utcnow()
    execution.status = "cancelled"
    execution.ended_at = moment
    execution.generated_record_refs = refs
    result = _result_with_refs(execution, refs)
    result.update(
        {
            "cancelled": True,
            "executed_operations": executed,
            "requested_operations": int(execution.requested_operations),
            "stop_reason": "scenario_cancelled",
        }
    )
    execution.result = result
    if run is not None:
        run.status = SimulationRunStatus.STOPPED
        run.stopped_at = moment
        run.stop_reason = "scenario_cancelled"
    if not _has_terminal_scenario_event(db, execution.id):
        EventService().record(
            db,
            "simulation.scenario_cancelled",
            execution.id,
            {
                "execution_id": execution.id,
                "scenario_type": execution.scenario_type,
                "reason": "cancelled",
                "executed_operations": executed,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            },
            simulation_run_id=run.id if run is not None else None,
        )
    _restore_configuration(db, execution)


def _fail_version_conflict(
    db: Session,
    execution: ScenarioExecution,
    expected_version: int,
    current_version: int,
) -> None:
    message = (
        f"configuration_version_conflict: expected version {expected_version}, "
        f"current version {current_version}"
    )[:500]
    execution.status = "failed"
    execution.ended_at = utcnow()
    execution.failure_message = message
    execution.generated_record_refs = []
    result = _result_with_refs(execution, [])
    result.update(
        {
            "failure_reason": "configuration_version_conflict",
            "expected_version": expected_version,
            "current_version": current_version,
        }
    )
    execution.result = result
    EventService().record(
        db,
        "simulation.scenario_failed",
        execution.id,
        {
            "execution_id": execution.id,
            "scenario_type": execution.scenario_type,
            "reason": message,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
    )
    db.commit()


def _run_execution(execution_id: str) -> None:
    db = scenarios_session_factory()
    started = time.monotonic()
    run: SimulationRun | None = None
    try:
        acquire_advisory_lock(db)
        execution = db.get(ScenarioExecution, execution_id)
        if execution is None:
            return
        if execution.status in {"completed", "failed", "cancelled"}:
            return
        execution.status = "running"
        execution.started_at = utcnow()
        db.commit()
        db.refresh(execution)

        patch = dict(execution.configuration_snapshot or {})
        expected_version = patch.pop("expected_version", None)
        config_row = simulation_config_service.get_row(db, create=False)
        current_version = int(config_row.version) if config_row is not None else 1
        if expected_version is not None and int(expected_version) != current_version:
            _fail_version_conflict(db, execution, int(expected_version), current_version)
            return
        simulation_config_service.apply_patch(
            db,
            patch,
            expected_version=None,
            source="scenario_worker",
        )
        now = utcnow()
        duration_seconds = int((execution.result or {}).get("duration_seconds") or 30)
        run = SimulationRun(
            id=new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            status=SimulationRunStatus.RUNNING,
            speed_multiplier=int(execution.speed),
            requested_by="local_demo",
            worker_id=WORKER_ID,
            max_runtime_minutes=max(1, math.ceil(duration_seconds / 60)),
            max_transactions=int(execution.requested_operations),
            started_at=now,
            parameters={
                "scenario_execution_id": execution.id,
                "scenario_type": execution.scenario_type,
                "speed": int(execution.speed),
                "config_version": int(
                    simulation_config_service.get_row(db).version
                    if simulation_config_service.get_row(db) is not None
                    else 1
                ),
                "phase15_metrics_tracked": True,
            },
            phase15_metrics_tracked=True,
        )
        db.add(run)
        db.flush()
        execution.simulation_run_id = run.id
        db.commit()

        scenario_key = ANOMALY_SCENARIOS.get(execution.scenario_type)
        if scenario_key:
            schedule_operation(
                db,
                run.id,
                SimulationOperationType.GENERATE_ANOMALY,
                now,
                {"scenario": scenario_key},
                priority=1,
            )
            db.commit()

        executed = 0
        deadline = started + max(10, min(duration_seconds, 300))
        while executed < int(execution.requested_operations) and time.monotonic() < deadline:
            if _cancellation_requested(db, execution.id):
                _finish_cancelled(db, execution, run, executed)
                return
            sequence_before = highest_sequence(db)
            operation = claim_operation(db, run.id, WORKER_ID)
            if operation is None:
                if not has_pending_operation(db, run.id, SimulationOperationType.CREATE_PAYMENT):
                    schedule_operation(
                        db,
                        run.id,
                        SimulationOperationType.CREATE_PAYMENT,
                        utcnow(),
                        {},
                        priority=10,
                    )
                db.commit()
                time.sleep(0.01)
                continue
            executor = OperationExecutor(db, run, WORKER_ID)
            executor.execute(operation)
            operation.status = SimulationOperationStatus.COMPLETED
            operation.completed_at = utcnow()
            operation.last_error = None
            events_added = events_since(db, sequence_before)
            _increment_run_counters(run, operation)
            run.generated_events += events_added
            executed += 1
            db.commit()
            if _cancellation_requested(db, execution.id):
                _finish_cancelled(db, execution, run, executed)
                return

        refs = _generated_refs(db, run.id)
        run.status = SimulationRunStatus.STOPPED
        run.stopped_at = utcnow()
        run.stop_reason = "scenario_completed"
        execution.status = "completed"
        execution.ended_at = utcnow()
        execution.generated_record_refs = refs
        result = _result_with_refs(execution, refs)
        result.update(
            {
                "executed_operations": executed,
                "requested_operations": int(execution.requested_operations),
                "generated_events": int(run.generated_events),
                "generated_transactions": int(run.generated_transactions),
                "generated_refunds": int(run.generated_refunds or 0),
                "generated_settlements": int(run.generated_settlements or 0),
                "generated_invoices": int(run.generated_invoices or 0),
                "generated_alerts": int(run.generated_alerts or 0),
                "duration_seconds": round(time.monotonic() - started, 3),
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            }
        )
        execution.result = result
        EventService().record(
            db,
            "simulation.scenario_completed",
            execution.id,
            {
                "execution_id": execution.id,
                "scenario_type": execution.scenario_type,
                "executed_operations": executed,
                "simulation_run_id": run.id,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            },
            simulation_run_id=run.id,
        )
        db.commit()
        _restore_configuration(db, execution)
    except Exception as exc:
        db.rollback()
        try:
            execution = db.get(ScenarioExecution, execution_id)
            if execution is not None:
                execution.status = "failed"
                execution.ended_at = utcnow()
                execution.failure_message = f"{type(exc).__name__}: {exc}"[:500]
                event_run = db.get(SimulationRun, execution.simulation_run_id) if execution.simulation_run_id else None
                refs = _generated_refs(db, event_run.id) if event_run is not None else []
                execution.generated_record_refs = refs
                execution.result = _result_with_refs(execution, refs)
                _restore_configuration(db, execution)
                if event_run is not None:
                    event_run.status = SimulationRunStatus.ERROR
                    event_run.last_error_message = execution.failure_message
                EventService().record(
                    db,
                    "simulation.scenario_failed",
                    execution.id,
                    {
                        "execution_id": execution.id,
                        "scenario_type": execution.scenario_type,
                        "reason": execution.failure_message,
                        "synthetic_data_notice": SYNTHETIC_NOTICE,
                    },
                )
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


def list_executions(
    db: Session,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
) -> dict[str, Any]:
    filters = [ScenarioExecution.merchant_id == tenant_context.get_merchant_id()]
    if status:
        filters.append(ScenarioExecution.status == status)
    total = int(db.scalar(select(func.count(ScenarioExecution.id)).where(*filters)) or 0)
    rows = list(
        db.scalars(
            select(ScenarioExecution)
            .where(*filters)
            .order_by(desc(ScenarioExecution.created_at), desc(ScenarioExecution.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return {
        "items": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def get_execution(db: Session, execution_id: str) -> ScenarioExecution:
    row = db.scalar(
        select(ScenarioExecution).where(
            ScenarioExecution.id == execution_id,
            ScenarioExecution.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if row is None:
        raise not_found("Scenario execution", execution_id)
    return row


def cancel_execution(db: Session, execution_id: str) -> dict[str, Any]:
    row = get_execution(db, execution_id)
    if row.status == "cancelled":
        return {
            "id": row.id,
            "status": row.status,
            "ended_at": row.ended_at,
            "generated_record_refs": list(row.generated_record_refs or []),
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }
    if row.status not in {"pending", "running"}:
        raise APIError(409, "scenario_not_cancellable", "Only pending or running scenarios can be cancelled.")
    row.status = "cancelled"
    row.ended_at = utcnow()
    row.result = _result_with_refs(row, list(row.generated_record_refs or []))
    row.result.update({"cancelled": True})
    EventService().record(
        db,
        "simulation.scenario_failed",
        row.id,
        {
            "execution_id": row.id,
            "scenario_type": row.scenario_type,
            "reason": "cancelled",
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
    )
    db.commit()
    return {
        "id": row.id,
        "status": row.status,
        "ended_at": row.ended_at,
        "generated_record_refs": list(row.generated_record_refs or []),
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }
