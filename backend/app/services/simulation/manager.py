from __future__ import annotations

import asyncio
import logging
import os
import socket
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy import desc, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    SimulationOperationStatus,
    SimulationOperationType,
    SimulationRunStatus,
    SimulationStateStatus,
    SimulationWorkerStatus,
)
from app.core.errors import APIError
from app.db.session import SessionLocal, engine
from app.models import (
    FinancialEvent,
    SimulationRun,
    SimulationScheduledOperation,
    SimulationState,
    SimulationWorkerLease,
)
from app.services.data_generation.config import DEFAULT_SEED
from app.services.data_generation.utils import deterministic_rng
from app.services.financial import EventService, MerchantService, not_found
import app.services.simulation_config as simulation_config_service
from app.services.simulation.operations import (
    SUPPORTED_EVENT_TYPES,
    OperationExecutor,
    acquire_advisory_lock,
    claim_operation,
    count_pending_operations,
    event_interval_ms,
    events_since,
    has_pending_operation,
    highest_sequence,
    payment_delay_seconds,
    schedule_operation,
    utcnow,
)

logger = logging.getLogger(__name__)

ACTIVE_RUN_STATUSES = {
    SimulationRunStatus.STARTING,
    SimulationRunStatus.RUNNING,
    SimulationRunStatus.PAUSING,
    SimulationRunStatus.PAUSED,
    SimulationRunStatus.STOPPING,
}
TERMINAL_RUN_STATUSES = {
    SimulationRunStatus.STOPPED,
    SimulationRunStatus.ERROR,
}


@dataclass
class _ManagerState:
    status: SimulationStateStatus = SimulationStateStatus.STOPPED
    speed: int = 1
    event_interval_ms: int = event_interval_ms(1)
    active_run_id: str | None = None
    queued_operations: int = 0
    generated_transactions: int = 0
    generated_operations: int = 0
    failed_operations: int = 0
    total_events_generated: int = 0
    circuit_breaker_state: str = "closed"
    last_error_message: str | None = None
    started_at: datetime | None = None
    paused_at: datetime | None = None
    stopped_at: datetime | None = None
    last_event_at: datetime | None = None
    max_transactions: int = settings.simulation_max_transactions_per_run
    failure_count: int = 0
    circuit_opened_until: float = 0.0
    half_open_inflight: bool = False
    last_successful_operation_at: datetime | None = None
    generated_refunds: int = 0
    generated_settlements: int = 0
    generated_invoices: int = 0
    generated_alerts: int = 0
    phase15_metrics_tracked: bool = False
    operation_timestamps: deque[float] = field(default_factory=deque)
    event_timestamps: deque[float] = field(default_factory=deque)


class SimulationManager:
    def __init__(self) -> None:
        self.worker_id = str(uuid4())
        self.hostname = socket.gethostname()
        self.process_id = os.getpid()
        self._lock = threading.RLock()
        self._state = _ManagerState()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._shutting_down = False
        self.session_factory: Callable[[], Session] = SessionLocal

    def _new_session(self) -> Session:
        return self.session_factory()

    async def startup(self) -> None:
        with self._lock:
            self._loop = asyncio.get_running_loop()
            self._shutting_down = False
        self._ensure_worker_task()
        if settings.simulation_enable_on_startup:
            db = self._new_session()
            try:
                await self.start(db, speed=1)
            finally:
                db.close()

    async def shutdown(self) -> None:
        with self._lock:
            self._shutting_down = True
            stop_event = self._stop_event
            task = self._task
        if stop_event is not None:
            stop_event.set()
        if task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.cancel()
        await asyncio.to_thread(self._shutdown_sync)

    def _shutdown_sync(self) -> None:
        db = self._new_session()
        try:
            with self._lock:
                run_id = self._state.active_run_id
            if run_id:
                self._finalize_run(db, run_id, "shutdown")
            self._release_lease(db)
        except Exception:
            db.rollback()
            logger.exception("Simulation shutdown cleanup failed")
        finally:
            db.close()

    def _finalize_run(self, db: Session, run_id: str, reason: str) -> None:
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            run = db.get(SimulationRun, run_id)
            now = utcnow()
            if run is not None and run.merchant_id == tenant_context.get_merchant_id():
                if run.status not in TERMINAL_RUN_STATUSES:
                    run.status = SimulationRunStatus.STOPPED
                    run.stopped_at = now
                    run.stop_reason = reason
                db.execute(
                    sa.update(SimulationScheduledOperation)
                    .where(
                        SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id(),
                        SimulationScheduledOperation.run_id == run.id,
                        SimulationScheduledOperation.status.in_(
                            (SimulationOperationStatus.PENDING, SimulationOperationStatus.PROCESSING)
                        ),
                    )
                    .values(status=SimulationOperationStatus.CANCELLED, completed_at=now)
                )
            if state is not None:
                state.simulation_status = SimulationStateStatus.STOPPED
                state.active_run_id = None
                state.last_stopped_at = now
            db.commit()
            with self._lock:
                self._state.status = SimulationStateStatus.STOPPED
                self._state.active_run_id = None
                self._state.stopped_at = now
                self._state.queued_operations = 0
        except Exception:
            db.rollback()
            raise

    def _ensure_worker_task(self) -> None:
        with self._lock:
            if self._task is not None and not self._task.done():
                return
            try:
                loop = self._loop or asyncio.get_running_loop()
            except RuntimeError:
                return
            self._loop = loop
            self._stop_event = asyncio.Event()
            self._task = loop.create_task(self._worker_loop(), name="finsight-simulation-worker")

    async def _worker_loop(self) -> None:
        poll_seconds = settings.simulation_worker_poll_ms / 1000
        while True:
            with self._lock:
                stop_event = self._stop_event
                shutting_down = self._shutting_down
            if stop_event is None or shutting_down:
                return
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=poll_seconds)
                return
            except asyncio.TimeoutError:
                pass
            try:
                await asyncio.to_thread(self._cycle_with_retry)
            except asyncio.CancelledError:
                return
            except Exception:
                logger.exception("Simulation worker cycle failed")

    def _cycle_with_retry(self) -> None:
        attempts = settings.simulation_db_retry_attempts
        for attempt in range(attempts):
            try:
                self._cycle()
                return
            except SQLAlchemyError as exc:
                if attempt >= attempts - 1:
                    self._record_db_failure(exc)
                    return
                delay = settings.simulation_db_retry_backoff_seconds * (2**attempt)
                time.sleep(delay)

    def _record_db_failure(self, exc: Exception) -> None:
        db = self._new_session()
        try:
            self._handle_cycle_failure(db, None, exc)
        finally:
            db.close()

    def _cycle(self) -> None:
        db = self._new_session()
        operation: SimulationScheduledOperation | None = None
        try:
            with self._lock:
                if self._shutting_down or self._state.status != SimulationStateStatus.RUNNING:
                    return
                run_id = self._state.active_run_id
            if run_id is None:
                return
            if not self._acquire_lease(db):
                return
            self._heartbeat(db)
            self._recover_circuit(db)
            if self._state.status != SimulationStateStatus.RUNNING:
                return
            if not self._allow_operation():
                return
            run = db.get(SimulationRun, run_id)
            if run is None or run.merchant_id != tenant_context.get_merchant_id():
                return
            if run.status != SimulationRunStatus.RUNNING:
                return

            acquire_advisory_lock(db)
            sequence_before = highest_sequence(db)
            operation = claim_operation(db, run_id, self.worker_id)
            if operation is None:
                self._schedule_initial_payment(db, run)
                db.commit()
                self._refresh_snapshot(db)
                return

            executor = OperationExecutor(db, run, self.worker_id)
            executor.execute(operation)
            operation.status = SimulationOperationStatus.COMPLETED
            operation.completed_at = utcnow()
            operation.last_error = None
            events_added = events_since(db, sequence_before)
            self._apply_success(db, run, operation, events_added, sequence_before)
            if operation.operation_type == SimulationOperationType.CREATE_PAYMENT:
                self._schedule_next_payment(db, run)
            db.commit()
            self._refresh_snapshot(db)
            with self._lock:
                now = time.monotonic()
                self._state.operation_timestamps.append(now)
                self._state.event_timestamps.extend([now] * events_added)
                self._trim_timestamps(now)
        except SQLAlchemyError:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            self._handle_cycle_failure(db, operation, exc)
        finally:
            db.close()

    def _trim_timestamps(self, now: float) -> None:
        with self._lock:
            for series in (self._state.operation_timestamps, self._state.event_timestamps):
                while series and now - series[0] > 60:
                    series.popleft()

    def _recover_circuit(self, db: Session) -> None:
        with self._lock:
            if self._state.circuit_breaker_state != "open":
                return
            if time.monotonic() < self._state.circuit_opened_until:
                return
            self._state.circuit_breaker_state = "half_open"
            self._state.failure_count = 0
            self._state.half_open_inflight = False
            self._state.last_error_message = None
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            run = self._active_run(db, state)
            if state is not None:
                state.simulation_status = SimulationStateStatus.RUNNING
                state.last_error_message = None
            if run is not None and run.status == SimulationRunStatus.ERROR:
                run.status = SimulationRunStatus.RUNNING
                run.last_error_message = None
            db.commit()
            self._refresh_snapshot(db)
        except Exception:
            db.rollback()
            logger.exception("Simulation circuit recovery failed")

    def _allow_operation(self) -> bool:
        now = time.monotonic()
        with self._lock:
            if self._state.circuit_breaker_state == "open":
                if now < self._state.circuit_opened_until:
                    return False
                self._state.circuit_breaker_state = "half_open"
            if self._state.circuit_breaker_state == "half_open":
                if self._state.half_open_inflight:
                    return False
                self._state.half_open_inflight = True
            recent = [stamp for stamp in self._state.operation_timestamps if now - stamp <= 1]
            if len(recent) >= settings.simulation_max_operations_per_second:
                if self._state.circuit_breaker_state == "half_open":
                    self._state.half_open_inflight = False
                return False
            return True

    def _apply_success(
        self,
        db: Session,
        run: SimulationRun,
        operation: SimulationScheduledOperation,
        events_added: int,
        sequence_before: int,
    ) -> None:
        state = self._get_state(db)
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
        run.generated_events += events_added
        if state is not None:
            state.total_events_generated += events_added
            state.last_error_message = None
            if events_added:
                last_event = db.scalar(
                    select(func.max(FinancialEvent.occurred_at)).where(
                        FinancialEvent.merchant_id == tenant_context.get_merchant_id(),
                        FinancialEvent.sequence_number > sequence_before,
                    )
                )
                state.last_event_at = last_event or utcnow()
            if state.simulation_status == SimulationStateStatus.ERROR:
                state.simulation_status = SimulationStateStatus.RUNNING
                run.status = SimulationRunStatus.RUNNING
        with self._lock:
            self._state.last_successful_operation_at = utcnow()
            if self._state.circuit_breaker_state != "closed":
                self._state.failure_count = 0
                self._state.circuit_breaker_state = "closed"
                self._state.half_open_inflight = False
                self._state.circuit_opened_until = 0.0

    def _handle_cycle_failure(
        self,
        db: Session,
        operation: SimulationScheduledOperation | None,
        exc: Exception,
    ) -> None:
        message = f"{type(exc).__name__}: {exc}"[:500]
        now = utcnow()
        try:
            acquire_advisory_lock(db)
            if operation is not None:
                stored = db.get(SimulationScheduledOperation, operation.id)
                if stored is not None:
                    stored.status = SimulationOperationStatus.FAILED
                    stored.last_error = message
                    stored.completed_at = now
                    stored.attempts += 1
            state = self._get_state(db)
            run_id = state.active_run_id if state is not None else None
            run = db.get(SimulationRun, run_id) if run_id else None
            if run is not None:
                run.failed_operations += 1
                run.last_error_message = message
            if state is not None:
                state.last_error_message = message
            with self._lock:
                self._state.failure_count += 1
                self._state.last_error_message = message
                self._state.failed_operations += 1
                if (
                    self._state.failure_count >= settings.simulation_circuit_breaker_threshold
                    or self._state.circuit_breaker_state == "half_open"
                ):
                    self._state.circuit_breaker_state = "open"
                    self._state.circuit_opened_until = time.monotonic() + settings.simulation_circuit_breaker_cooldown_seconds
                    self._state.half_open_inflight = False
                    if state is not None:
                        state.simulation_status = SimulationStateStatus.ERROR
                        state.last_error_message = message
                    if run is not None:
                        run.status = SimulationRunStatus.ERROR
                        run.last_error_message = message
                elif self._state.circuit_breaker_state == "half_open":
                    self._state.half_open_inflight = False
            db.commit()
            self._refresh_snapshot(db)
        except Exception:
            db.rollback()
            logger.exception("Simulation failure bookkeeping failed")

    def _schedule_initial_payment(self, db: Session, run: SimulationRun) -> None:
        if run.generated_transactions >= run.max_transactions:
            return
        if has_pending_operation(db, run.id, SimulationOperationType.CREATE_PAYMENT):
            return
        schedule_operation(
            db,
            run.id,
            SimulationOperationType.CREATE_PAYMENT,
            utcnow(),
            {},
            priority=10,
        )

    def _schedule_next_payment(self, db: Session, run: SimulationRun) -> None:
        if run.generated_transactions >= run.max_transactions:
            return
        if has_pending_operation(db, run.id, SimulationOperationType.CREATE_PAYMENT):
            return
        rng = deterministic_rng(
            DEFAULT_SEED,
            "simulation_engine",
            "payment_interval",
            run.id,
            run.generated_transactions,
        )
        delay = payment_delay_seconds(run.speed_multiplier, rng)
        schedule_operation(
            db,
            run.id,
            SimulationOperationType.CREATE_PAYMENT,
            utcnow() + timedelta(seconds=delay),
            {},
            priority=10,
        )

    def _get_state(self, db: Session) -> SimulationState | None:
        return db.scalar(
            select(SimulationState).where(SimulationState.merchant_id == tenant_context.get_merchant_id())
        )

    def _active_run(self, db: Session, state: SimulationState | None = None) -> SimulationRun | None:
        if state is not None and state.active_run_id:
            run = db.get(SimulationRun, state.active_run_id)
            if run is not None and run.merchant_id == tenant_context.get_merchant_id():
                return run
        return db.scalar(
            select(SimulationRun)
            .where(
                SimulationRun.merchant_id == tenant_context.get_merchant_id(),
                SimulationRun.status.in_(ACTIVE_RUN_STATUSES),
            )
            .order_by(desc(SimulationRun.started_at))
            .limit(1)
        )

    def _record_lifecycle_event(
        self,
        db: Session,
        event_type: str,
        run: SimulationRun | None,
        state: SimulationState | None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        if run is None:
            return
        complete = {
            "run_id": run.id,
            "simulation": True,
            "worker_id": self.worker_id,
        }
        complete.update(payload or {})
        event = EventService().record(
            db,
            event_type,
            run.id,
            complete,
            simulation_run_id=run.id,
        )
        run.generated_events += 1
        if state is not None:
            state.total_events_generated += 1
            state.last_event_at = event.occurred_at
        with self._lock:
            self._state.total_events_generated = int(state.total_events_generated) if state is not None else self._state.total_events_generated
            self._state.last_event_at = event.occurred_at

    def _sync_snapshot(self, state: SimulationState | None, run: SimulationRun | None, queued: int) -> None:
        with self._lock:
            if state is not None:
                self._state.status = state.simulation_status
                self._state.speed = int(state.speed_multiplier)
                self._state.event_interval_ms = int(state.event_interval_ms)
                self._state.active_run_id = state.active_run_id
                self._state.total_events_generated = int(state.total_events_generated)
                self._state.last_error_message = state.last_error_message
                self._state.started_at = state.last_started_at
                self._state.stopped_at = state.last_stopped_at
                self._state.last_event_at = state.last_event_at
            if run is not None:
                self._state.paused_at = run.paused_at
                self._state.generated_transactions = int(run.generated_transactions)
                self._state.generated_operations = int(run.generated_operations)
                self._state.failed_operations = int(run.failed_operations)
                self._state.max_transactions = int(run.max_transactions)
                self._state.generated_refunds = int(run.generated_refunds or 0)
                self._state.generated_settlements = int(run.generated_settlements or 0)
                self._state.generated_invoices = int(run.generated_invoices or 0)
                self._state.generated_alerts = int(run.generated_alerts or 0)
                self._state.phase15_metrics_tracked = bool(run.phase15_metrics_tracked)
            self._state.queued_operations = queued

    def _refresh_snapshot(self, db: Session) -> None:
        state = self._get_state(db)
        run = self._active_run(db, state)
        if run is None and state is not None and state.active_run_id:
            run = db.get(SimulationRun, state.active_run_id)
        queued = 0
        if state is not None:
            queued = count_pending_operations(db, state.active_run_id)
        self._sync_snapshot(state, run, queued)

    async def start(
        self,
        db: Session,
        speed: int | None = None,
        max_transactions: int | None = None,
    ) -> dict[str, Any]:
        result = await asyncio.to_thread(self._start_sync, db, speed, max_transactions)
        self._ensure_worker_task()
        return result

    def _start_sync(
        self,
        db: Session,
        speed: int | None,
        max_transactions: int | None,
    ) -> dict[str, Any]:
        with self._lock:
            if self._shutting_down:
                raise APIError(503, "simulation_unavailable", "The simulation worker is shutting down.")
            current = self._state.status
            if current in {SimulationStateStatus.STARTING, SimulationStateStatus.RUNNING}:
                if speed is not None:
                    return self._update_config_sync(db, speed)
                return self._status_sync(db)
            if current == SimulationStateStatus.PAUSED:
                return self._resume_sync(db)
        try:
            acquire_advisory_lock(db)
            MerchantService(db).ensure_demo_merchant()
            state = self._get_state(db)
            if state is None:
                raise APIError(503, "simulation_state_missing", "Simulation state has not been initialized.")
            previous = self._active_run(db, state)
            now = utcnow()
            if previous is not None and previous.status not in TERMINAL_RUN_STATUSES:
                previous.status = SimulationRunStatus.STOPPED
                previous.stopped_at = now
                previous.stop_reason = "superseded"
                db.execute(
                    sa.update(SimulationScheduledOperation)
                    .where(
                        SimulationScheduledOperation.run_id == previous.id,
                        SimulationScheduledOperation.status.in_(
                            (SimulationOperationStatus.PENDING, SimulationOperationStatus.PROCESSING)
                        ),
                    )
                    .values(status=SimulationOperationStatus.CANCELLED, completed_at=now)
                )
            selected_speed = int(speed or self._state.speed or 1)
            selected_max = int(max_transactions or settings.simulation_max_transactions_per_run)
            config_row = simulation_config_service.get_row(db)
            run = SimulationRun(
                id=str(uuid4()),
                merchant_id=tenant_context.get_merchant_id(),
                status=SimulationRunStatus.STARTING,
                speed_multiplier=selected_speed,
                requested_by="local_developer",
                worker_id=self.worker_id,
                max_runtime_minutes=settings.simulation_max_runtime_minutes,
                max_transactions=selected_max,
                started_at=now,
                parameters={
                    "speed": selected_speed,
                    "max_transactions": selected_max,
                    "config_version": int(config_row.version) if config_row is not None else None,
                    "phase15_metrics_tracked": True,
                },
                phase15_metrics_tracked=True,
            )
            db.add(run)
            db.flush()
            state.simulation_status = SimulationStateStatus.STARTING
            state.speed_multiplier = selected_speed
            state.event_interval_ms = event_interval_ms(selected_speed)
            state.active_run_id = run.id
            state.last_started_at = now
            state.last_error_message = None
            state.last_stopped_at = None
            with self._lock:
                self._state.failure_count = 0
                self._state.circuit_breaker_state = "closed"
                self._state.half_open_inflight = False
                self._state.circuit_opened_until = 0.0
                self._state.generated_transactions = 0
                self._state.generated_operations = 0
                self._state.failed_operations = 0
                self._state.generated_refunds = 0
                self._state.generated_settlements = 0
                self._state.generated_invoices = 0
                self._state.generated_alerts = 0
                self._state.phase15_metrics_tracked = True
                self._state.last_successful_operation_at = None
                self._state.started_at = now
                self._state.paused_at = None
                self._state.stopped_at = None
            self._record_lifecycle_event(
                db,
                "simulation.started",
                run,
                state,
                {"speed": selected_speed, "max_transactions": selected_max},
            )
            self._schedule_initial_payment(db, run)
            run.status = SimulationRunStatus.RUNNING
            state.simulation_status = SimulationStateStatus.RUNNING
            db.commit()
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except APIError:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            raise APIError(503, "simulation_start_failed", "The simulation could not be started.", {"detail": str(exc)[:300]})

    async def pause(self, db: Session) -> dict[str, Any]:
        return await asyncio.to_thread(self._pause_sync, db)

    def _pause_sync(self, db: Session) -> dict[str, Any]:
        with self._lock:
            if self._state.status in {SimulationStateStatus.STOPPED, SimulationStateStatus.STOPPING}:
                return self._status_sync(db)
            if self._state.status == SimulationStateStatus.PAUSED:
                return self._status_sync(db)
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            if state is None:
                return self._status_sync(db)
            run = self._active_run(db, state)
            state.simulation_status = SimulationStateStatus.PAUSING
            if run is not None:
                run.status = SimulationRunStatus.PAUSING
            db.flush()
            now = utcnow()
            self._record_lifecycle_event(db, "simulation.paused", run, state, {"paused_at": now.isoformat()})
            state.simulation_status = SimulationStateStatus.PAUSED
            if run is not None:
                run.status = SimulationRunStatus.PAUSED
                run.paused_at = now
            db.commit()
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except Exception:
            db.rollback()
            raise

    async def resume(self, db: Session) -> dict[str, Any]:
        result = await asyncio.to_thread(self._resume_sync, db)
        self._ensure_worker_task()
        return result

    def _resume_sync(self, db: Session) -> dict[str, Any]:
        with self._lock:
            status = self._state.status
        if status in {SimulationStateStatus.STOPPED, SimulationStateStatus.STOPPING, SimulationStateStatus.ERROR}:
            return self._start_sync(db, None, None)
        if status != SimulationStateStatus.PAUSED:
            return self._status_sync(db)
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            if state is None:
                return self._status_sync(db)
            run = self._active_run(db, state)
            if run is None:
                return self._start_sync(db, None, None)
            state.simulation_status = SimulationStateStatus.RUNNING
            run.status = SimulationRunStatus.RUNNING
            run.resumed_at = utcnow()
            self._record_lifecycle_event(db, "simulation.resumed", run, state, {"resumed_at": run.resumed_at.isoformat()})
            self._schedule_initial_payment(db, run)
            db.commit()
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except Exception:
            db.rollback()
            raise

    async def stop(self, db: Session) -> dict[str, Any]:
        return await asyncio.to_thread(self._stop_sync, db)

    def _stop_sync(self, db: Session) -> dict[str, Any]:
        with self._lock:
            if self._state.status == SimulationStateStatus.STOPPED:
                return self._status_sync(db)
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            if state is None:
                return self._status_sync(db)
            run = self._active_run(db, state)
            now = utcnow()
            state.simulation_status = SimulationStateStatus.STOPPING
            if run is not None:
                run.status = SimulationRunStatus.STOPPING
            db.flush()
            self._record_lifecycle_event(db, "simulation.stopped", run, state, {"stopped_at": now.isoformat()})
            if run is not None:
                db.execute(
                    sa.update(SimulationScheduledOperation)
                    .where(
                        SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id(),
                        SimulationScheduledOperation.run_id == run.id,
                        SimulationScheduledOperation.status.in_(
                            (SimulationOperationStatus.PENDING, SimulationOperationStatus.PROCESSING)
                        ),
                    )
                    .values(status=SimulationOperationStatus.CANCELLED, completed_at=now)
                )
                run.status = SimulationRunStatus.STOPPED
                run.stopped_at = now
                run.stop_reason = "manual_stop"
            state.simulation_status = SimulationStateStatus.STOPPED
            state.active_run_id = None
            state.last_stopped_at = now
            self._release_lease(db, commit=False)
            db.commit()
            with self._lock:
                self._state.status = SimulationStateStatus.STOPPED
                self._state.active_run_id = None
                self._state.stopped_at = now
                self._state.queued_operations = 0
                self._state.paused_at = None
                self._state.last_error_message = None
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except Exception:
            db.rollback()
            raise

    async def update_config(self, db: Session, speed: int) -> dict[str, Any]:
        def apply() -> dict[str, Any]:
            simulation_config_service.apply_patch(db, {"speed": speed}, publish=False)
            return self._update_config_sync(db, speed)

        return await asyncio.to_thread(apply)

    async def patch_config(
        self,
        db: Session,
        patch: dict[str, Any],
        *,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        return await asyncio.to_thread(self._patch_config_sync, db, patch, expected_version)

    def _patch_config_sync(
        self,
        db: Session,
        patch: dict[str, Any],
        expected_version: int | None,
    ) -> dict[str, Any]:
        previous = simulation_config_service.raw_config(db)
        result = simulation_config_service.apply_patch(
            db,
            patch,
            expected_version=expected_version,
        )
        if "speed" in patch and int(previous["speed"]) != int(result["speed"]):
            self._update_config_sync(db, int(result["speed"]))
        return result

    def _update_config_sync(self, db: Session, speed: int) -> dict[str, Any]:
        with self._lock:
            if self._shutting_down:
                raise APIError(503, "simulation_unavailable", "The simulation worker is shutting down.")
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            if state is None:
                return self._status_sync(db)
            run = self._active_run(db, state)
            state.speed_multiplier = speed
            state.event_interval_ms = event_interval_ms(speed)
            if run is not None:
                run.speed_multiplier = speed
                self._record_lifecycle_event(
                    db,
                    "simulation.speed_changed",
                    run,
                    state,
                    {"speed": speed, "event_interval_ms": event_interval_ms(speed)},
                )
            db.commit()
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except Exception:
            db.rollback()
            raise

    async def trigger_anomaly(self, db: Session, scenario: str) -> dict[str, Any]:
        return await asyncio.to_thread(self._trigger_anomaly_sync, db, scenario)

    def _trigger_anomaly_sync(self, db: Session, scenario: str) -> dict[str, Any]:
        with self._lock:
            if self._shutting_down:
                return {"scheduled": False, "operation_id": None}
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            run = self._active_run(db, state) if state is not None else None
            if run is None or run.status in TERMINAL_RUN_STATUSES:
                return {"scheduled": False, "operation_id": None}
            operation = schedule_operation(
                db,
                run.id,
                SimulationOperationType.GENERATE_ANOMALY,
                utcnow(),
                {"scenario": scenario},
                priority=1,
            )
            if operation is None:
                return {"scheduled": False, "operation_id": None}
            db.commit()
            self._refresh_snapshot(db)
            return {"scheduled": True, "operation_id": operation.id}
        except Exception:
            db.rollback()
            raise

    def _acquire_lease(self, db: Session) -> bool:
        now = utcnow()
        expires = now + timedelta(seconds=settings.simulation_lease_seconds)
        try:
            lease = db.scalar(
                select(SimulationWorkerLease)
                .where(SimulationWorkerLease.merchant_id == tenant_context.get_merchant_id())
                .with_for_update()
            )
            if lease is None:
                db.add(
                    SimulationWorkerLease(
                        id=str(uuid4()),
                        merchant_id=tenant_context.get_merchant_id(),
                        worker_id=self.worker_id,
                        hostname=self.hostname,
                        process_id=self.process_id,
                        status=SimulationWorkerStatus.ACTIVE,
                        acquired_at=now,
                        heartbeat_at=now,
                        expires_at=expires,
                    )
                )
                db.commit()
                return True
            if lease.worker_id == self.worker_id:
                lease.heartbeat_at = now
                lease.expires_at = expires
                lease.status = SimulationWorkerStatus.ACTIVE
                db.commit()
                return True
            stale = (
                lease.status != SimulationWorkerStatus.ACTIVE
                or lease.expires_at <= now
                or lease.heartbeat_at < now - timedelta(seconds=settings.simulation_lease_seconds)
            )
            if not stale:
                db.rollback()
                return False
            lease.worker_id = self.worker_id
            lease.hostname = self.hostname
            lease.process_id = self.process_id
            lease.status = SimulationWorkerStatus.ACTIVE
            lease.acquired_at = now
            lease.heartbeat_at = now
            lease.expires_at = expires
            db.commit()
            return True
        except Exception:
            db.rollback()
            raise

    def _heartbeat(self, db: Session) -> None:
        now = utcnow()
        result = db.execute(
            sa.update(SimulationWorkerLease)
            .where(
                SimulationWorkerLease.merchant_id == tenant_context.get_merchant_id(),
                SimulationWorkerLease.worker_id == self.worker_id,
            )
            .values(
                heartbeat_at=now,
                expires_at=now + timedelta(seconds=settings.simulation_lease_seconds),
                status=SimulationWorkerStatus.ACTIVE,
            )
        )
        db.commit()
        if result.rowcount == 0:
            raise APIError(409, "simulation_lease_lost", "The simulation worker lease is no longer owned.")

    def _release_lease(self, db: Session, commit: bool = True) -> None:
        db.execute(
            sa.delete(SimulationWorkerLease).where(
                SimulationWorkerLease.merchant_id == tenant_context.get_merchant_id(),
                SimulationWorkerLease.worker_id == self.worker_id,
            )
        )
        if commit:
            db.commit()

    def _recovery_status(self) -> str:
        with self._lock:
            state = self._state.circuit_breaker_state
        if state == "open":
            return "cooldown"
        if state == "half_open":
            return "recovering"
        return "healthy"

    def _status_sync(self, db: Session) -> dict[str, Any]:
        self._refresh_snapshot(db)
        with self._lock:
            snapshot = self._state
            return {
                "status": snapshot.status,
                "speed": snapshot.speed,
                "event_interval_ms": snapshot.event_interval_ms,
                "total_events_generated": snapshot.total_events_generated,
                "last_event_at": snapshot.last_event_at,
                "active_run_id": snapshot.active_run_id,
                "worker_id": self.worker_id,
                "queued_operations": snapshot.queued_operations,
                "generated_transactions": snapshot.generated_transactions,
                "generated_operations": snapshot.generated_operations,
                "failed_operations": snapshot.failed_operations,
                "circuit_breaker_state": snapshot.circuit_breaker_state,
                "last_error_message": snapshot.last_error_message,
                "started_at": snapshot.started_at,
                "paused_at": snapshot.paused_at,
                "stopped_at": snapshot.stopped_at,
                "interval_ms": snapshot.event_interval_ms,
                "supported_event_types": SUPPORTED_EVENT_TYPES,
                "phase_label": "Phase 15 settings and simulation controls",
                "failure_count": int(snapshot.failure_count),
                "recovery_status": self._recovery_status(),
                "last_successful_operation_at": snapshot.last_successful_operation_at,
                "generated_refunds": int(snapshot.generated_refunds),
                "generated_settlements": int(snapshot.generated_settlements),
                "generated_invoices": int(snapshot.generated_invoices),
                "generated_alerts": int(snapshot.generated_alerts),
            }

    def status(self, db: Session) -> dict[str, Any]:
        return self._status_sync(db)

    def metrics(self, db: Session) -> dict[str, Any]:
        status = self._status_sync(db)
        with self._lock:
            snapshot = self._state
            now = time.monotonic()
            self._trim_timestamps(now)
            operations_per_minute = float(len(snapshot.operation_timestamps))
            events_per_minute = float(len(snapshot.event_timestamps))
            started_at = snapshot.started_at
            uptime = 0
            if snapshot.status in {SimulationStateStatus.RUNNING, SimulationStateStatus.PAUSED} and started_at is not None:
                uptime = max(0, int((utcnow() - started_at).total_seconds()))
            circuit_state = snapshot.circuit_breaker_state
            active_runs = int(
                db.scalar(
                    select(func.count(SimulationRun.id)).where(
                        SimulationRun.merchant_id == tenant_context.get_merchant_id(),
                        SimulationRun.status.in_(ACTIVE_RUN_STATUSES),
                    )
                )
                or 0
            )
        pool = getattr(engine, "pool", None)
        db_pool = {
            "size": int(pool.size()) if pool is not None and hasattr(pool, "size") else 0,
            "checked_in": int(pool.checkedin()) if pool is not None and hasattr(pool, "checkedin") else 0,
            "checked_out": int(pool.checkedout()) if pool is not None and hasattr(pool, "checkedout") else 0,
            "overflow": int(pool.overflow()) if pool is not None and hasattr(pool, "overflow") else 0,
        }
        return {
            "status": status["status"],
            "speed": status["speed"],
            "uptime_seconds": uptime,
            "total_events_generated": status["total_events_generated"],
            "generated_transactions": status["generated_transactions"],
            "generated_operations": status["generated_operations"],
            "failed_operations": status["failed_operations"],
            "queued_operations": status["queued_operations"],
            "operations_per_minute": round(operations_per_minute, 2),
            "events_per_minute": round(events_per_minute, 2),
            "active_runs": active_runs,
            "last_event_at": status["last_event_at"],
            "db_pool": db_pool,
            "circuit_breaker_state": circuit_state,
            "max_transactions": snapshot.max_transactions,
            "failure_count": int(snapshot.failure_count),
            "recovery_status": self._recovery_status(),
            "last_successful_operation_at": snapshot.last_successful_operation_at,
            "generated_refunds": status["generated_refunds"],
            "generated_settlements": status["generated_settlements"],
            "generated_invoices": status["generated_invoices"],
            "generated_alerts": status["generated_alerts"],
        }

    async def reset_circuit_breaker(self, db: Session, confirm: bool) -> dict[str, Any]:
        return await asyncio.to_thread(self._reset_circuit_breaker_sync, db, confirm)

    def _reset_circuit_breaker_sync(self, db: Session, confirm: bool) -> dict[str, Any]:
        if not confirm:
            raise APIError(422, "confirmation_required", "Circuit breaker reset requires confirmation.")
        try:
            acquire_advisory_lock(db)
            state = self._get_state(db)
            run = self._active_run(db, state)
            with self._lock:
                self._state.failure_count = 0
                self._state.circuit_breaker_state = "closed"
                self._state.circuit_opened_until = 0.0
                self._state.half_open_inflight = False
                self._state.last_error_message = None
            if state is not None:
                state.last_error_message = None
                if state.simulation_status == SimulationStateStatus.ERROR:
                    state.simulation_status = (
                        SimulationStateStatus.RUNNING
                        if run is not None and run.status not in TERMINAL_RUN_STATUSES
                        else SimulationStateStatus.STOPPED
                    )
            if run is not None and run.status == SimulationRunStatus.ERROR:
                run.status = SimulationRunStatus.RUNNING
                run.last_error_message = None
            EventService().record(
                db,
                "simulation.config_updated",
                "circuit_breaker",
                {
                    "action": "reset",
                    "circuit_breaker_state": "closed",
                    "synthetic_data_notice": simulation_config_service.SYNTHETIC_NOTICE,
                },
            )
            db.commit()
            self._refresh_snapshot(db)
            return self._status_sync(db)
        except APIError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise

    def live_monitor(self, db: Session) -> dict[str, Any]:
        status = self.status(db)
        metrics = self.metrics(db)
        config = simulation_config_service.get_config(db)
        events = list(
            db.scalars(
                select(FinancialEvent)
                .where(FinancialEvent.merchant_id == tenant_context.get_merchant_id())
                .order_by(desc(FinancialEvent.sequence_number))
                .limit(20)
            ).all()
        )
        return {
            "status": status,
            "metrics": metrics,
            "config": {
                "version": config["version"],
                "speed": config["speed"],
                "updated_at": config["updated_at"],
                "data_mode": config["data_mode"],
            },
            "recent_events": [
                {
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "entity_id": event.entity_id,
                    "occurred_at": event.occurred_at,
                    "sequence_number": event.sequence_number,
                    "simulation_run_id": event.simulation_run_id,
                }
                for event in events
            ],
            "synthetic_data_notice": simulation_config_service.SYNTHETIC_NOTICE,
        }

    def list_sessions(
        self,
        db: Session,
        *,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        filters = [SimulationRun.merchant_id == tenant_context.get_merchant_id()]
        total = int(db.scalar(select(func.count(SimulationRun.id)).where(*filters)) or 0)
        rows = list(
            db.scalars(
                select(SimulationRun)
                .where(*filters)
                .order_by(desc(SimulationRun.started_at), desc(SimulationRun.id))
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return {
            "items": rows,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
        }

    def export_sessions(
        self,
        db: Session,
        *,
        status: SimulationRunStatus | None,
        speed: int | None,
        requested_by: str | None,
        start_date: datetime | None,
        end_date: datetime | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        filters = [SimulationRun.merchant_id == tenant_context.get_merchant_id()]
        if status is not None:
            filters.append(SimulationRun.status == status)
        if speed is not None:
            filters.append(SimulationRun.speed_multiplier == speed)
        if requested_by:
            filters.append(SimulationRun.requested_by.ilike(f"%{requested_by}%"))
        if start_date is not None:
            filters.append(SimulationRun.started_at >= start_date)
        if end_date is not None:
            filters.append(SimulationRun.started_at <= end_date)
        rows = list(
            db.scalars(
                select(SimulationRun)
                .where(*filters)
                .order_by(desc(SimulationRun.started_at), desc(SimulationRun.id))
                .limit(limit)
            ).all()
        )
        return [
            {
                "id": row.id,
                "status": row.status.value,
                "speed_multiplier": row.speed_multiplier,
                "requested_by": row.requested_by,
                "worker_id": row.worker_id,
                "started_at": row.started_at.isoformat(),
                "paused_at": row.paused_at.isoformat() if row.paused_at else None,
                "resumed_at": row.resumed_at.isoformat() if row.resumed_at else None,
                "stopped_at": row.stopped_at.isoformat() if row.stopped_at else None,
                "generated_transactions": row.generated_transactions,
                "generated_operations": row.generated_operations,
                "generated_events": row.generated_events,
                "failed_operations": row.failed_operations,
                "generated_refunds": row.generated_refunds,
                "generated_settlements": row.generated_settlements,
                "generated_invoices": row.generated_invoices,
                "generated_alerts": row.generated_alerts,
                "stop_reason": row.stop_reason,
                "last_error_message": row.last_error_message,
                "synthetic_data_notice": simulation_config_service.SYNTHETIC_NOTICE,
            }
            for row in rows
        ]

    def get_session(self, db: Session, run_id: str) -> SimulationRun:
        row = db.scalar(
            select(SimulationRun).where(
                SimulationRun.id == run_id,
                SimulationRun.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if row is None:
            raise not_found("Simulation session", run_id)
        return row

    def list_events(
        self,
        db: Session,
        limit: int,
        event_type: str | None,
        simulation_run_id: str | None,
        cursor: str | None,
    ) -> dict[str, Any]:
        filters = [FinancialEvent.merchant_id == tenant_context.get_merchant_id()]
        if event_type:
            filters.append(FinancialEvent.event_type == event_type)
        if simulation_run_id:
            filters.append(FinancialEvent.simulation_run_id == simulation_run_id)
        if cursor:
            try:
                cursor_value = int(cursor)
            except ValueError:
                raise APIError(400, "invalid_cursor", "The event cursor must be an integer sequence number.")
            filters.append(FinancialEvent.sequence_number < cursor_value)
        total = int(db.scalar(select(func.count(FinancialEvent.event_id)).where(*filters)) or 0)
        rows = list(
            db.scalars(
                select(FinancialEvent)
                .where(*filters)
                .order_by(desc(FinancialEvent.sequence_number))
                .limit(limit + 1)
            ).all()
        )
        items = rows[:limit]
        next_cursor = str(items[-1].sequence_number) if len(rows) > limit and items else None
        return {
            "items": items,
            "next_cursor": next_cursor,
            "total": total,
        }

    def list_runs(self, db: Session, limit: int) -> dict[str, Any]:
        filters = [SimulationRun.merchant_id == tenant_context.get_merchant_id()]
        total = int(db.scalar(select(func.count(SimulationRun.id)).where(*filters)) or 0)
        items = list(
            db.scalars(
                select(SimulationRun)
                .where(*filters)
                .order_by(desc(SimulationRun.started_at))
                .limit(limit)
            ).all()
        )
        return {"items": items, "total": total}

    def list_operations(
        self,
        db: Session,
        limit: int,
        status: SimulationOperationStatus | None,
    ) -> dict[str, Any]:
        filters = [SimulationScheduledOperation.merchant_id == tenant_context.get_merchant_id()]
        if status is not None:
            filters.append(SimulationScheduledOperation.status == status)
        total = int(db.scalar(select(func.count(SimulationScheduledOperation.id)).where(*filters)) or 0)
        items = list(
            db.scalars(
                select(SimulationScheduledOperation)
                .where(*filters)
                .order_by(
                    desc(SimulationScheduledOperation.created_at),
                    desc(SimulationScheduledOperation.id),
                )
                .limit(limit)
            ).all()
        )
        return {"items": items, "total": total}


simulation_manager = SimulationManager()
