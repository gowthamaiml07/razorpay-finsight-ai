from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import TimestampMixin, new_id, sa_enum


class ReportConfiguration(Base, TimestampMixin):
    __tablename__ = "report_configurations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False, default="")
    template_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    config: Mapped[dict] = mapped_column(sa.JSON, nullable=False, default=dict)
    relative_period: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)

    __table_args__ = (
        sa.Index("ix_report_configurations_merchant_updated", "merchant_id", "updated_at"),
        sa.Index("ix_report_configurations_merchant_template", "merchant_id", "template_id"),
    )


class GeneratedReport(Base, TimestampMixin):
    __tablename__ = "generated_reports"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    configuration_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("report_configurations.id", ondelete="SET NULL"),
        nullable=True,
    )
    schedule_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("report_schedules.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str] = mapped_column(sa.String(160), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    template_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    report_status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="queued")
    export_format: Mapped[str] = mapped_column(sa.String(10), nullable=False, default="csv")
    config: Mapped[dict] = mapped_column(sa.JSON, nullable=False, default=dict)
    period_start: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    period_label: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    date_basis: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR")
    calculation_version: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="phase13-v1")
    source_cutoff: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    record_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    totals: Mapped[dict] = mapped_column(sa.JSON, nullable=False, default=dict)
    snapshot: Mapped[dict | None] = mapped_column(sa.JSON, nullable=True)
    file_name: Mapped[str | None] = mapped_column(sa.String(240), nullable=True)
    storage_path: Mapped[str | None] = mapped_column(sa.String(600), nullable=True)
    file_size: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    checksum: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    retry_of: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("generated_reports.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        sa.CheckConstraint(
            "report_status in ('queued','processing','completed','failed','cancelled')",
            name="ck_generated_reports_status_valid",
        ),
        sa.CheckConstraint(
            "export_format in ('csv','xlsx','pdf')",
            name="ck_generated_reports_format_valid",
        ),
        sa.Index("ix_generated_reports_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_generated_reports_merchant_status", "merchant_id", "report_status"),
        sa.Index("ix_generated_reports_merchant_template", "merchant_id", "template_id"),
        sa.Index("ix_generated_reports_merchant_generated", "merchant_id", "generated_at"),
    )


class ReportSchedule(Base, TimestampMixin):
    __tablename__ = "report_schedules"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    configuration_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("report_configurations.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    frequency: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="daily")
    time_ist: Mapped[str] = mapped_column(sa.String(5), nullable=False, default="09:00")
    next_run_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    enabled: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    last_result: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)

    __table_args__ = (
        sa.CheckConstraint(
            "frequency in ('daily','weekly','monthly','quarterly')",
            name="ck_report_schedules_frequency_valid",
        ),
        sa.Index("ix_report_schedules_merchant_enabled", "merchant_id", "enabled"),
        sa.Index("ix_report_schedules_due", "enabled", "next_run_at"),
    )


class ReportScheduleRun(Base):
    __tablename__ = "report_schedule_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("report_schedules.id", ondelete="CASCADE"),
        nullable=False,
    )
    occurrence_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    report_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("generated_reports.id", ondelete="SET NULL"),
        nullable=True,
    )
    run_status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="queued")
    started_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    __table_args__ = (
        sa.UniqueConstraint(
            "schedule_id",
            "occurrence_key",
            name="uq_report_schedule_runs_occurrence",
        ),
        sa.Index("ix_report_schedule_runs_merchant_started", "merchant_id", "started_at"),
    )


class ReportEvidence(Base):
    __tablename__ = "report_evidence"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("generated_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    source_id: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    recorded_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    calculation_definition: Mapped[str] = mapped_column(sa.Text, nullable=False)
    date_cohort: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    source_resource: Mapped[str] = mapped_column(sa.String(240), nullable=False)
    recorded_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )

    __table_args__ = (
        sa.Index("ix_report_evidence_report", "report_id"),
        sa.Index("ix_report_evidence_merchant_report", "merchant_id", "report_id"),
    )


class ReportAuditEvent(Base):
    __tablename__ = "report_audit_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("generated_reports.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    message: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )

    __table_args__ = (sa.Index("ix_report_audit_report", "report_id"),)
