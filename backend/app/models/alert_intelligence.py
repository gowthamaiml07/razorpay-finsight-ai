from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import CreatedAtMixin, TimestampMixin, new_id


class AlertRule(TimestampMixin, Base):
    __tablename__ = "alert_rules"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    rule_key: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    category: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    metric: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    operator: Mapped[str] = mapped_column(sa.String(8), nullable=False)
    threshold_value: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    threshold_bps: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    evaluation_window: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="30d")
    min_sample_size: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=5)
    severity: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="medium")
    cooldown_minutes: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=60)
    enabled: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True, server_default=sa.text("true"))
    rule_version: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="phase14-v1")
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))
    last_evaluated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_triggered_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "rule_key", name="uq_alert_rules_merchant_rule_key"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_alert_rules_id_merchant"),
        sa.CheckConstraint(
            "operator in ('gt','gte','lt','lte','eq')",
            name="ck_alert_rules_operator_valid",
        ),
        sa.CheckConstraint(
            "severity in ('critical','high','medium','low','info')",
            name="ck_alert_rules_severity_valid",
        ),
        sa.CheckConstraint("threshold_value >= 0", name="ck_alert_rules_threshold_nonnegative"),
        sa.CheckConstraint("min_sample_size >= 1", name="ck_alert_rules_min_sample_positive"),
        sa.CheckConstraint("cooldown_minutes >= 0", name="ck_alert_rules_cooldown_nonnegative"),
        sa.Index("ix_alert_rules_merchant_enabled", "merchant_id", "enabled"),
        sa.Index("ix_alert_rules_merchant_category", "merchant_id", "category"),
    )


class AlertRuleVersion(CreatedAtMixin, Base):
    __tablename__ = "alert_rule_versions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))
    actor: Mapped[str] = mapped_column(
        sa.String(80), nullable=False, server_default=sa.text("'system'")
    )

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["rule_id", "merchant_id"],
            ["alert_rules.id", "alert_rules.merchant_id"],
            name="fk_alert_rule_versions_rule_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("rule_id", "version", name="uq_alert_rule_versions_rule_version"),
        sa.Index("ix_alert_rule_versions_merchant_created", "merchant_id", "created_at"),
    )


class AlertRuleEvaluation(CreatedAtMixin, Base):
    __tablename__ = "alert_rule_evaluations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    rule_version: Mapped[str] = mapped_column(sa.String(24), nullable=False)
    execution_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    window_start: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    observed_value_bps: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    observed_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    baseline_value: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    sample_size: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    matched: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False, server_default=sa.text("false"))
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["rule_id", "merchant_id"],
            ["alert_rules.id", "alert_rules.merchant_id"],
            name="fk_alert_rule_evaluations_rule_merchant",
            ondelete="CASCADE",
        ),
        sa.Index("ix_alert_rule_evaluations_execution", "execution_id", "created_at"),
        sa.Index("ix_alert_rule_evaluations_merchant_created", "merchant_id", "created_at"),
    )


class AnomalyDetection(CreatedAtMixin, Base):
    __tablename__ = "anomaly_detections"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    detection_kind: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    anomaly_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    threshold: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    severity: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    model_version: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    rule_version: Mapped[str | None] = mapped_column(sa.String(24), nullable=True)
    observed_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    baseline_value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    deviation_bps: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

    __table_args__ = (
        sa.CheckConstraint(
            "detection_kind in ('statistical','ml','rule')",
            name="ck_anomaly_detections_kind_valid",
        ),
        sa.Index("ix_anomaly_detections_merchant_occurred", "merchant_id", "occurred_at"),
        sa.Index("ix_anomaly_detections_merchant_kind", "merchant_id", "detection_kind"),
        sa.Index("ix_anomaly_detections_entity", "merchant_id", "entity_type", "entity_id"),
    )


class DetectionExecution(Base):
    __tablename__ = "detection_executions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    trigger_type: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="running")
    started_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    records_evaluated: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    alerts_created: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    alerts_updated: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    errors: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    model_version: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    rule_versions: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))

    __table_args__ = (
        sa.CheckConstraint(
            "status in ('running','completed','partial','failed')",
            name="ck_detection_executions_status_valid",
        ),
        sa.Index("ix_detection_executions_merchant_started", "merchant_id", "started_at"),
    )


class AlertEvidence(CreatedAtMixin, Base):
    __tablename__ = "alert_evidence"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    alert_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    evidence_id: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    record_type: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    entity_reference: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    recorded_field: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    observed_value: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    baseline_value: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    evaluation_period: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    detection_method: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="rule")
    rule_or_model_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    source_resource: Mapped[str] = mapped_column(sa.String(240), nullable=False)
    occurred_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_evidence_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("merchant_id", "alert_id", "evidence_id", name="uq_alert_evidence_merchant_alert"),
        sa.Index("ix_alert_evidence_alert", "alert_id", "created_at"),
    )


class AlertLifecycleEvent(CreatedAtMixin, Base):
    __tablename__ = "alert_lifecycle_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    alert_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    previous_status: Mapped[str] = mapped_column(sa.String(24), nullable=False)
    new_status: Mapped[str] = mapped_column(sa.String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    actor: Mapped[str] = mapped_column(sa.String(80), nullable=False, server_default=sa.text("'system'"))
    supporting_evidence: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb")
    )

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_lifecycle_events_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.Index("ix_alert_lifecycle_events_alert", "alert_id", "created_at"),
        sa.Index("ix_alert_lifecycle_events_merchant_created", "merchant_id", "created_at"),
    )


class AlertNotification(TimestampMixin, Base):
    __tablename__ = "alert_notifications"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    alert_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    is_read: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False, server_default=sa.text("false"))
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_notifications_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("merchant_id", "alert_id", name="uq_alert_notifications_merchant_alert"),
        sa.Index("ix_alert_notifications_merchant_unread", "merchant_id", "is_read", "created_at"),
    )


class AlertModelMetadata(CreatedAtMixin, Base):
    __tablename__ = "alert_model_metadata"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    model_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    algorithm: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    feature_count: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    training_samples: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    evaluation_samples: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    training_duration_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    inference_latency_ms: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0)
    threshold: Mapped[float] = mapped_column(sa.Float, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))
    artifact_path: Mapped[str] = mapped_column(sa.String(600), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True, server_default=sa.text("true"))

    __table_args__ = (
        sa.Index("ix_alert_model_metadata_merchant_active", "merchant_id", "is_active", "created_at"),
        sa.UniqueConstraint(
            "merchant_id", "model_version", "created_at", name="uq_alert_model_metadata_merchant_version"
        ),
    )
