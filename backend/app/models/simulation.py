from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import SimulationStateStatus
from app.db.base import Base
from app.models.common import new_id, sa_enum


class SimulationState(Base):
    __tablename__ = "simulation_state"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    simulation_status: Mapped[SimulationStateStatus] = mapped_column(
        sa_enum(SimulationStateStatus, "simulation_state_status"),
        nullable=False,
        default=SimulationStateStatus.STOPPED,
    )
    speed_multiplier: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    event_interval_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1000)
    total_events_generated: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    last_event_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    active_run_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("simulation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    last_started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_stopped_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
        nullable=False,
    )

    __table_args__ = (
        sa.CheckConstraint("speed_multiplier IN (1, 2, 5)", name="simulation_speed_allowed"),
        sa.CheckConstraint("event_interval_ms >= 100", name="simulation_interval_minimum"),
        sa.CheckConstraint("total_events_generated >= 0", name="simulation_event_count_nonnegative"),
    )
