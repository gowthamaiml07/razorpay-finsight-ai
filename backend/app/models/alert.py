from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import AlertSeverity, AlertStatus, AlertType, ReportStatus, ReportType
from app.db.base import Base
from app.models.common import sa_enum


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[AlertType] = mapped_column(
        sa_enum(AlertType, "alert_type"),
        nullable=False,
    )
    severity: Mapped[AlertSeverity] = mapped_column(
        sa_enum(AlertSeverity, "alert_severity"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    alert_status: Mapped[AlertStatus] = mapped_column(
        sa_enum(AlertStatus, "alert_status"),
        nullable=False,
        default=AlertStatus.OPEN,
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    category: Mapped[str] = mapped_column(
        sa.String(40), nullable=False, server_default=sa.text("'integrity'")
    )
    detection_method: Mapped[str] = mapped_column(
        sa.String(20), nullable=False, server_default=sa.text("'manual'")
    )
    fingerprint: Mapped[str | None] = mapped_column(sa.String(240), nullable=True)
    rule_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    rule_version: Mapped[str | None] = mapped_column(sa.String(24), nullable=True)
    anomaly_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    severity_level: Mapped[str] = mapped_column(
        sa.String(16), nullable=False, server_default=sa.text("'info'")
    )
    observed_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    expected_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    deviation_bps: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    threshold_value: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    threshold_bps: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    last_occurred_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=sa.text("1"))
    snooze_until: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    alert_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "alert_type", "entity_id", name="uq_alerts_merchant_entity"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_alerts_id_merchant"),
        sa.CheckConstraint(
            "category in ('payments','settlements','refunds','invoices','tax','reporting','integrity','anomaly')",
            name="ck_alerts_category_valid",
        ),
        sa.CheckConstraint(
            "detection_method in ('rule','statistical','ml','hybrid','manual')",
            name="ck_alerts_detection_method_valid",
        ),
        sa.CheckConstraint(
            "severity_level in ('critical','high','medium','low','info')",
            name="ck_alerts_severity_level_valid",
        ),
        sa.CheckConstraint("occurrence_count >= 1", name="ck_alerts_occurrence_count_positive"),
        sa.Index(
            "uq_alerts_merchant_fingerprint",
            "merchant_id",
            "fingerprint",
            unique=True,
            postgresql_where=sa.text("fingerprint IS NOT NULL"),
        ),
        sa.Index("ix_alerts_merchant_status", "merchant_id", "alert_status"),
        sa.Index("ix_alerts_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_alerts_merchant_status_created", "merchant_id", "alert_status", "created_at"),
        sa.Index("ix_alerts_merchant_category", "merchant_id", "category"),
        sa.Index("ix_alerts_merchant_severity_level", "merchant_id", "severity_level"),
        sa.Index("ix_alerts_merchant_detection_method", "merchant_id", "detection_method"),
        sa.Index("ix_alerts_merchant_fingerprint", "merchant_id", "fingerprint"),
        sa.Index("ix_alerts_merchant_last_occurred", "merchant_id", "last_occurred_at"),
    )


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    report_type: Mapped[ReportType] = mapped_column(
        sa_enum(ReportType, "report_type"),
        nullable=False,
    )
    period_start: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    report_status: Mapped[ReportStatus] = mapped_column(
        sa_enum(ReportStatus, "report_status"),
        nullable=False,
        default=ReportStatus.PENDING,
    )
    storage_path: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "merchant_id",
            "report_type",
            "period_start",
            "period_end",
            name="uq_reports_merchant_period",
        ),
        sa.Index("ix_reports_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_reports_merchant_status", "merchant_id", "report_status"),
    )
