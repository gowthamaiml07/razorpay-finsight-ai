from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import TimestampMixin, new_id


class SimulationConfiguration(Base, TimestampMixin):
    __tablename__ = "simulation_configurations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    config: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    version: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=1,
        server_default=sa.text("1"),
    )

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", name="uq_simulation_configurations_merchant_id"),
        sa.UniqueConstraint(
            "id", "merchant_id", name="uq_simulation_configurations_id_merchant"
        ),
        sa.Index("ix_simulation_configurations_merchant_id", "merchant_id", unique=True),
    )


class ScenarioExecution(Base, TimestampMixin):
    __tablename__ = "scenario_executions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    scenario_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24),
        nullable=False,
        default="pending",
        server_default=sa.text("'pending'"),
    )
    requested_by: Mapped[str] = mapped_column(
        sa.String(80),
        nullable=False,
        default="local_demo",
        server_default=sa.text("'local_demo'"),
    )
    requested_operations: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    speed: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=1,
        server_default=sa.text("1"),
    )
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    configuration_snapshot: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    previous_configuration_snapshot: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    result: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    generated_record_refs: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=sa.text("'[]'::jsonb"),
    )
    simulation_run_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    confirmation_accepted: Mapped[bool] = mapped_column(
        sa.Boolean,
        nullable=False,
        default=False,
        server_default=sa.text("false"),
    )

    __table_args__ = (
        sa.CheckConstraint(
            "status in ('pending','running','completed','failed','cancelled')",
            name="status_valid",
        ),
        sa.CheckConstraint("speed in (1,2,5)", name="speed_valid"),
        sa.CheckConstraint("requested_operations >= 0", name="operations_nonnegative"),
        sa.UniqueConstraint(
            "id", "merchant_id", name="uq_scenario_executions_id_merchant"
        ),
        sa.Index("ix_scenario_executions_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_scenario_executions_merchant_status", "merchant_id", "status"),
        sa.Index(
            "uq_scenario_executions_active_per_merchant",
            "merchant_id",
            unique=True,
            postgresql_where=sa.text("status IN ('pending', 'running')"),
        ),
    )


class ConfigurationAuditEvent(Base):
    __tablename__ = "configuration_audit_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    field: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    previous_value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default=sa.text("'null'::jsonb"),
    )
    new_value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default=sa.text("'null'::jsonb"),
    )
    actor: Mapped[str] = mapped_column(
        sa.String(80),
        nullable=False,
        default="local_demo",
        server_default=sa.text("'local_demo'"),
    )
    source: Mapped[str] = mapped_column(
        sa.String(80),
        nullable=False,
        default="settings_api",
        server_default=sa.text("'settings_api'"),
    )
    configuration_version: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=1,
        server_default=sa.text("1"),
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "id", "merchant_id", name="uq_configuration_audit_events_id_merchant"
        ),
        sa.Index("ix_configuration_audit_events_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_configuration_audit_events_merchant_category", "merchant_id", "category"),
        sa.Index("ix_configuration_audit_events_merchant_field", "merchant_id", "field"),
    )
