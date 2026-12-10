from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import CreatedAtMixin


class DatasetRun(CreatedAtMixin, Base):
    __tablename__ = "dataset_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    run_key: Mapped[str] = mapped_column(sa.String(80), nullable=False, unique=True, index=True)
    seed: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    anchor_date: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="running")
    parameters: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    counts: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    started_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class DatasetAnomalyScenario(CreatedAtMixin, Base):
    __tablename__ = "dataset_anomaly_scenarios"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    run_key: Mapped[str] = mapped_column(
        sa.String(80),
        sa.ForeignKey("dataset_runs.run_key", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    scenario_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    scenario_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    severity: Mapped[str] = mapped_column(sa.String(24), nullable=False)
    expected_signal: Mapped[str] = mapped_column(sa.Text, nullable=False)
    expected_amount_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    actual_detected: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("run_key", "scenario_code", name="uq_dataset_anomaly_scenarios_run_code"),
        sa.CheckConstraint(
            "expected_amount_paise IS NULL OR expected_amount_paise >= 0",
            name="ck_dataset_anomaly_scenarios_expected_amount_nonnegative",
        ),
        sa.Index("ix_dataset_anomaly_scenarios_merchant_type", "merchant_id", "scenario_type"),
    )
