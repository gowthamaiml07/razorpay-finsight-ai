"""phase14_alerts_anomaly_intelligence

Revision ID: e6b1c2d3f4a5
Revises: d4c8b7f6a2e9
Create Date: 2026-11-27 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e6b1c2d3f4a5"
down_revision: str | Sequence[str] | None = "d4c8b7f6a2e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB()


def _json_default(value: str) -> sa.text:
    return sa.text(f"'{value}'::jsonb")


def upgrade() -> None:
    op.execute("ALTER TYPE alert_status ADD VALUE IF NOT EXISTS 'acknowledged'")
    op.execute("ALTER TYPE alert_status ADD VALUE IF NOT EXISTS 'under_review'")
    op.execute("ALTER TYPE alert_status ADD VALUE IF NOT EXISTS 'dismissed'")
    op.execute("ALTER TYPE alert_status ADD VALUE IF NOT EXISTS 'snoozed'")

    op.add_column("alerts", sa.Column("category", sa.String(length=40), server_default=sa.text("'integrity'"), nullable=False))
    op.add_column("alerts", sa.Column("detection_method", sa.String(length=20), server_default=sa.text("'manual'"), nullable=False))
    op.add_column("alerts", sa.Column("fingerprint", sa.String(length=240), nullable=True))
    op.add_column("alerts", sa.Column("rule_id", sa.String(length=36), nullable=True))
    op.add_column("alerts", sa.Column("rule_version", sa.String(length=24), nullable=True))
    op.add_column("alerts", sa.Column("anomaly_id", sa.String(length=36), nullable=True))
    op.add_column("alerts", sa.Column("severity_level", sa.String(length=16), server_default=sa.text("'info'"), nullable=False))
    op.add_column("alerts", sa.Column("observed_value_paise", sa.BigInteger(), nullable=True))
    op.add_column("alerts", sa.Column("expected_value_paise", sa.BigInteger(), nullable=True))
    op.add_column("alerts", sa.Column("deviation_bps", sa.Integer(), nullable=True))
    op.add_column("alerts", sa.Column("threshold_value", sa.BigInteger(), nullable=True))
    op.add_column("alerts", sa.Column("threshold_bps", sa.Integer(), nullable=True))
    op.add_column("alerts", sa.Column("last_occurred_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("alerts", sa.Column("occurrence_count", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.add_column("alerts", sa.Column("snooze_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column("alerts", sa.Column("metadata", JSONB, server_default=_json_default("{}"), nullable=False))

    op.execute(
        "UPDATE alerts SET severity_level = CASE severity "
        "WHEN 'danger' THEN 'high' WHEN 'warning' THEN 'medium' ELSE 'info' END"
    )
    op.create_unique_constraint("uq_alerts_id_merchant", "alerts", ["id", "merchant_id"])
    op.create_check_constraint(
        "ck_alerts_category_valid",
        "alerts",
        "category in ('payments','settlements','refunds','invoices','tax','reporting','integrity','anomaly')",
    )
    op.create_check_constraint(
        "ck_alerts_detection_method_valid",
        "alerts",
        "detection_method in ('rule','statistical','ml','hybrid','manual')",
    )
    op.create_check_constraint(
        "ck_alerts_severity_level_valid",
        "alerts",
        "severity_level in ('critical','high','medium','low','info')",
    )
    op.create_check_constraint("ck_alerts_occurrence_count_positive", "alerts", "occurrence_count >= 1")
    for name, columns in (
        ("ix_alerts_merchant_category", ["merchant_id", "category"]),
        ("ix_alerts_merchant_severity_level", ["merchant_id", "severity_level"]),
        ("ix_alerts_merchant_detection_method", ["merchant_id", "detection_method"]),
        ("ix_alerts_merchant_fingerprint", ["merchant_id", "fingerprint"]),
        ("ix_alerts_merchant_last_occurred", ["merchant_id", "last_occurred_at"]),
    ):
        op.create_index(name, "alerts", columns, unique=False)
    op.create_index(
        "uq_alerts_merchant_fingerprint",
        "alerts",
        ["merchant_id", "fingerprint"],
        unique=True,
        postgresql_where=sa.text("fingerprint IS NOT NULL"),
    )

    op.create_table(
        "alert_rules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("rule_key", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("metric", sa.String(length=80), nullable=False),
        sa.Column("operator", sa.String(length=8), nullable=False),
        sa.Column("threshold_value", sa.BigInteger(), nullable=False),
        sa.Column("threshold_bps", sa.Integer(), nullable=True),
        sa.Column("evaluation_window", sa.String(length=16), nullable=False),
        sa.Column("min_sample_size", sa.Integer(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("cooldown_minutes", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("rule_version", sa.String(length=24), nullable=False),
        sa.Column("config", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("operator in ('gt','gte','lt','lte','eq')", name="ck_alert_rules_operator_valid"),
        sa.CheckConstraint(
            "severity in ('critical','high','medium','low','info')", name="ck_alert_rules_severity_valid"
        ),
        sa.CheckConstraint("threshold_value >= 0", name="ck_alert_rules_threshold_nonnegative"),
        sa.CheckConstraint("min_sample_size >= 1", name="ck_alert_rules_min_sample_positive"),
        sa.CheckConstraint("cooldown_minutes >= 0", name="ck_alert_rules_cooldown_nonnegative"),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_rules_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_rules"),
        sa.UniqueConstraint("merchant_id", "rule_key", name="uq_alert_rules_merchant_rule_key"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_alert_rules_id_merchant"),
    )
    op.create_index("ix_alert_rules_merchant_id", "alert_rules", ["merchant_id"], unique=False)
    op.create_index("ix_alert_rules_merchant_enabled", "alert_rules", ["merchant_id", "enabled"], unique=False)
    op.create_index("ix_alert_rules_merchant_category", "alert_rules", ["merchant_id", "category"], unique=False)

    op.create_table(
        "alert_rule_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("config", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("actor", sa.String(length=80), server_default=sa.text("'system'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_rule_versions_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rule_id", "merchant_id"],
            ["alert_rules.id", "alert_rules.merchant_id"],
            name="fk_alert_rule_versions_rule_merchant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_rule_versions"),
        sa.UniqueConstraint("rule_id", "version", name="uq_alert_rule_versions_rule_version"),
    )
    op.create_index("ix_alert_rule_versions_merchant_id", "alert_rule_versions", ["merchant_id"], unique=False)
    op.create_index(
        "ix_alert_rule_versions_merchant_created", "alert_rule_versions", ["merchant_id", "created_at"], unique=False
    )

    op.create_table(
        "alert_rule_evaluations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=False),
        sa.Column("rule_version", sa.String(length=24), nullable=False),
        sa.Column("execution_id", sa.String(length=36), nullable=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_value_bps", sa.Integer(), nullable=True),
        sa.Column("observed_value_paise", sa.BigInteger(), nullable=True),
        sa.Column("baseline_value", sa.BigInteger(), nullable=True),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("matched", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("details", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name="fk_alert_rule_evaluations_merchant_id_merchants",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rule_id", "merchant_id"],
            ["alert_rules.id", "alert_rules.merchant_id"],
            name="fk_alert_rule_evaluations_rule_merchant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_rule_evaluations"),
    )
    op.create_index("ix_alert_rule_evaluations_merchant_id", "alert_rule_evaluations", ["merchant_id"], unique=False)
    op.create_index(
        "ix_alert_rule_evaluations_execution", "alert_rule_evaluations", ["execution_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_alert_rule_evaluations_merchant_created", "alert_rule_evaluations", ["merchant_id", "created_at"], unique=False
    )

    op.create_table(
        "anomaly_detections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("detection_kind", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("entity_type", sa.String(length=60), nullable=False),
        sa.Column("entity_id", sa.String(length=80), nullable=False),
        sa.Column("anomaly_score", sa.Float(), nullable=True),
        sa.Column("threshold", sa.Float(), nullable=True),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("model_version", sa.String(length=40), nullable=True),
        sa.Column("rule_version", sa.String(length=24), nullable=True),
        sa.Column("observed_value_paise", sa.BigInteger(), nullable=True),
        sa.Column("baseline_value_paise", sa.BigInteger(), nullable=True),
        sa.Column("deviation_bps", sa.Integer(), nullable=True),
        sa.Column("details", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "detection_kind in ('statistical','ml','rule')", name="ck_anomaly_detections_kind_valid"
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_anomaly_detections_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_anomaly_detections"),
    )
    op.create_index("ix_anomaly_detections_merchant_id", "anomaly_detections", ["merchant_id"], unique=False)
    op.create_index(
        "ix_anomaly_detections_merchant_occurred", "anomaly_detections", ["merchant_id", "occurred_at"], unique=False
    )
    op.create_index(
        "ix_anomaly_detections_merchant_kind", "anomaly_detections", ["merchant_id", "detection_kind"], unique=False
    )
    op.create_index(
        "ix_anomaly_detections_entity", "anomaly_detections", ["merchant_id", "entity_type", "entity_id"], unique=False
    )

    op.create_table(
        "detection_executions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("trigger_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_evaluated", sa.Integer(), nullable=False),
        sa.Column("alerts_created", sa.Integer(), nullable=False),
        sa.Column("alerts_updated", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("model_version", sa.String(length=40), nullable=True),
        sa.Column("rule_versions", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("details", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.CheckConstraint(
            "status in ('running','completed','partial','failed')", name="ck_detection_executions_status_valid"
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_detection_executions_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_detection_executions"),
    )
    op.create_index("ix_detection_executions_merchant_id", "detection_executions", ["merchant_id"], unique=False)
    op.create_index(
        "ix_detection_executions_merchant_started", "detection_executions", ["merchant_id", "started_at"], unique=False
    )

    op.create_table(
        "alert_evidence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=120), nullable=False),
        sa.Column("record_type", sa.String(length=60), nullable=False),
        sa.Column("entity_reference", sa.String(length=120), nullable=False),
        sa.Column("recorded_field", sa.String(length=80), nullable=False),
        sa.Column("observed_value", sa.Text(), nullable=True),
        sa.Column("baseline_value", sa.Text(), nullable=True),
        sa.Column("evaluation_period", sa.String(length=120), nullable=True),
        sa.Column("detection_method", sa.String(length=20), nullable=False),
        sa.Column("rule_or_model_version", sa.String(length=40), nullable=False),
        sa.Column("source_resource", sa.String(length=240), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_evidence_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_evidence_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_evidence"),
        sa.UniqueConstraint(
            "merchant_id", "alert_id", "evidence_id", name="uq_alert_evidence_merchant_alert"
        ),
    )
    op.create_index("ix_alert_evidence_merchant_id", "alert_evidence", ["merchant_id"], unique=False)
    op.create_index("ix_alert_evidence_alert", "alert_evidence", ["alert_id", "created_at"], unique=False)

    op.create_table(
        "alert_lifecycle_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=False),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("actor", sa.String(length=80), server_default=sa.text("'system'"), nullable=False),
        sa.Column("supporting_evidence", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_lifecycle_events_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_lifecycle_events_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_lifecycle_events"),
    )
    op.create_index("ix_alert_lifecycle_events_merchant_id", "alert_lifecycle_events", ["merchant_id"], unique=False)
    op.create_index(
        "ix_alert_lifecycle_events_alert", "alert_lifecycle_events", ["alert_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_alert_lifecycle_events_merchant_created",
        "alert_lifecycle_events",
        ["merchant_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "alert_notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_notifications_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["alert_id", "merchant_id"],
            ["alerts.id", "alerts.merchant_id"],
            name="fk_alert_notifications_alert_merchant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_notifications"),
        sa.UniqueConstraint("merchant_id", "alert_id", name="uq_alert_notifications_merchant_alert"),
    )
    op.create_index("ix_alert_notifications_merchant_id", "alert_notifications", ["merchant_id"], unique=False)
    op.create_index(
        "ix_alert_notifications_merchant_unread",
        "alert_notifications",
        ["merchant_id", "is_read", "created_at"],
        unique=False,
    )

    op.create_table(
        "alert_model_metadata",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("algorithm", sa.String(length=80), nullable=False),
        sa.Column("feature_count", sa.Integer(), nullable=False),
        sa.Column("training_samples", sa.Integer(), nullable=False),
        sa.Column("evaluation_samples", sa.Integer(), nullable=False),
        sa.Column("training_duration_ms", sa.Integer(), nullable=False),
        sa.Column("inference_latency_ms", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("metrics", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("artifact_path", sa.String(length=600), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name="fk_alert_model_metadata_merchant_id_merchants", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert_model_metadata"),
        sa.UniqueConstraint(
            "merchant_id", "model_version", "created_at", name="uq_alert_model_metadata_merchant_version"
        ),
    )
    op.create_index("ix_alert_model_metadata_merchant_id", "alert_model_metadata", ["merchant_id"], unique=False)
    op.create_index(
        "ix_alert_model_metadata_merchant_active",
        "alert_model_metadata",
        ["merchant_id", "is_active", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    for table in (
        "alert_model_metadata",
        "alert_notifications",
        "alert_lifecycle_events",
        "alert_evidence",
        "detection_executions",
        "anomaly_detections",
        "alert_rule_evaluations",
        "alert_rule_versions",
        "alert_rules",
    ):
        op.drop_table(table)

    op.drop_index("uq_alerts_merchant_fingerprint", table_name="alerts")
    for name in (
        "ix_alerts_merchant_last_occurred",
        "ix_alerts_merchant_fingerprint",
        "ix_alerts_merchant_detection_method",
        "ix_alerts_merchant_severity_level",
        "ix_alerts_merchant_category",
    ):
        op.drop_index(name, table_name="alerts")
    for constraint in (
        "ck_alerts_occurrence_count_positive",
        "ck_alerts_severity_level_valid",
        "ck_alerts_detection_method_valid",
        "ck_alerts_category_valid",
        "uq_alerts_id_merchant",
    ):
        op.drop_constraint(constraint, "alerts", type_="unique" if constraint.startswith("uq_") else "check")
    for column in (
        "metadata",
        "snooze_until",
        "occurrence_count",
        "last_occurred_at",
        "threshold_bps",
        "threshold_value",
        "deviation_bps",
        "expected_value_paise",
        "observed_value_paise",
        "severity_level",
        "anomaly_id",
        "rule_version",
        "rule_id",
        "fingerprint",
        "detection_method",
        "category",
    ):
        op.drop_column("alerts", column)
