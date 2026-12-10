from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import (
    SimulationOperationStatus,
    SimulationOperationType,
    SimulationRunStatus,
    SimulationWorkerStatus,
)
from app.db.base import Base
from app.models.common import CreatedAtMixin, new_id, sa_enum


class SimulationRun(CreatedAtMixin, Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[SimulationRunStatus] = mapped_column(
        sa_enum(SimulationRunStatus, "simulation_run_status"),
        nullable=False,
        default=SimulationRunStatus.STARTING,
    )
    speed_multiplier: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    requested_by: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="local_developer")
    worker_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    max_runtime_minutes: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=60)
    max_transactions: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=5000)
    generated_transactions: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    generated_operations: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    generated_events: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    failed_operations: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    generated_refunds: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    generated_settlements: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    generated_invoices: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    generated_alerts: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    phase15_metrics_tracked: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.text("false")
    )
    started_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    paused_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    parameters: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
        nullable=False,
    )

    __table_args__ = (
        sa.CheckConstraint("speed_multiplier IN (1, 2, 5)", name="ck_simulation_runs_speed_allowed"),
        sa.CheckConstraint("max_runtime_minutes > 0", name="ck_simulation_runs_runtime_positive"),
        sa.CheckConstraint("max_transactions > 0", name="ck_simulation_runs_max_transactions_positive"),
        sa.CheckConstraint("generated_transactions >= 0", name="ck_simulation_runs_generated_transactions_nonnegative"),
        sa.CheckConstraint("failed_operations >= 0", name="ck_simulation_runs_failed_operations_nonnegative"),
        sa.Index("ix_simulation_runs_merchant_status", "merchant_id", "status"),
        sa.Index("ix_simulation_runs_merchant_started", "merchant_id", "started_at"),
    )


class SimulationScheduledOperation(CreatedAtMixin, Base):
    __tablename__ = "simulation_scheduled_operations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("simulation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    operation_type: Mapped[SimulationOperationType] = mapped_column(
        sa_enum(SimulationOperationType, "simulation_operation_type"),
        nullable=False,
    )
    status: Mapped[SimulationOperationStatus] = mapped_column(
        sa_enum(SimulationOperationStatus, "simulation_operation_status"),
        nullable=False,
        default=SimulationOperationStatus.PENDING,
    )
    due_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, index=True)
    priority: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=100)
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    locked_by: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    last_error: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.CheckConstraint("attempts >= 0", name="ck_simulation_operations_attempts_nonnegative"),
        sa.Index("ix_simulation_operations_due", "status", "due_at", "priority"),
        sa.Index("ix_simulation_operations_merchant_status", "merchant_id", "status"),
        sa.Index("ix_simulation_operations_run_status", "run_id", "status"),
    )


class SimulationWorkerLease(CreatedAtMixin, Base):
    __tablename__ = "simulation_worker_leases"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    worker_id: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    hostname: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    process_id: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    status: Mapped[SimulationWorkerStatus] = mapped_column(
        sa_enum(SimulationWorkerStatus, "simulation_worker_status"),
        nullable=False,
        default=SimulationWorkerStatus.ACTIVE,
    )
    acquired_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    heartbeat_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
        nullable=False,
    )
