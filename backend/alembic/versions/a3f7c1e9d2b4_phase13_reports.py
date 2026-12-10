"""phase13_report_intelligence

Revision ID: a3f7c1e9d2b4
Revises: c7f0a9d4e1b8
Create Date: 2026-11-27 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3f7c1e9d2b4"
down_revision: str | Sequence[str] | None = "c7f0a9d4e1b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "report_configurations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("template_id", sa.String(length=80), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("relative_period", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_report_configurations_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_configurations")),
    )
    op.create_index(op.f("ix_report_configurations_merchant_id"), "report_configurations", ["merchant_id"], unique=False)
    op.create_index(
        "ix_report_configurations_merchant_updated", "report_configurations", ["merchant_id", "updated_at"], unique=False
    )
    op.create_index(
        "ix_report_configurations_merchant_template",
        "report_configurations",
        ["merchant_id", "template_id"],
        unique=False,
    )

    op.create_table(
        "report_schedules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("configuration_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("frequency", sa.String(length=20), nullable=False, server_default=sa.text("'daily'")),
        sa.Column("time_ist", sa.String(length=5), nullable=False, server_default=sa.text("'09:00'")),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_result", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "frequency in ('daily','weekly','monthly','quarterly')",
            name=op.f("ck_report_schedules_frequency_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["configuration_id"],
            ["report_configurations.id"],
            name=op.f("fk_report_schedules_configuration_id_report_configurations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_report_schedules_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_schedules")),
    )
    op.create_index(op.f("ix_report_schedules_merchant_id"), "report_schedules", ["merchant_id"], unique=False)
    op.create_index(
        "ix_report_schedules_merchant_enabled", "report_schedules", ["merchant_id", "enabled"], unique=False
    )
    op.create_index("ix_report_schedules_due", "report_schedules", ["enabled", "next_run_at"], unique=False)

    op.create_table(
        "generated_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("configuration_id", sa.String(length=36), nullable=True),
        sa.Column("schedule_id", sa.String(length=36), nullable=True),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("template_id", sa.String(length=80), nullable=False),
        sa.Column("report_status", sa.String(length=24), nullable=False, server_default=sa.text("'queued'")),
        sa.Column("export_format", sa.String(length=10), nullable=False, server_default=sa.text("'csv'")),
        sa.Column("config", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_label", sa.String(length=120), nullable=False),
        sa.Column("date_basis", sa.String(length=60), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default=sa.text("'INR'")),
        sa.Column("calculation_version", sa.String(length=20), nullable=False, server_default=sa.text("'phase13-v1'")),
        sa.Column("source_cutoff", sa.DateTime(timezone=True), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("totals", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("snapshot", sa.JSON(), nullable=True),
        sa.Column("file_name", sa.String(length=240), nullable=True),
        sa.Column("storage_path", sa.String(length=600), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("checksum", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_of", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "report_status in ('queued','processing','completed','failed','cancelled')",
            name=op.f("ck_generated_reports_status_valid"),
        ),
        sa.CheckConstraint(
            "export_format in ('csv','xlsx','pdf')",
            name=op.f("ck_generated_reports_format_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["configuration_id"],
            ["report_configurations.id"],
            name=op.f("fk_generated_reports_configuration_id_report_configurations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_generated_reports_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["retry_of"],
            ["generated_reports.id"],
            name=op.f("fk_generated_reports_retry_of_generated_reports"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["report_schedules.id"],
            name=op.f("fk_generated_reports_schedule_id_report_schedules"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_reports")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_generated_reports_idempotency_key")),
    )
    for name, columns in (
        (op.f("ix_generated_reports_merchant_id"), ["merchant_id"]),
        ("ix_generated_reports_merchant_created", ["merchant_id", "created_at"]),
        ("ix_generated_reports_merchant_status", ["merchant_id", "report_status"]),
        ("ix_generated_reports_merchant_template", ["merchant_id", "template_id"]),
        ("ix_generated_reports_merchant_generated", ["merchant_id", "generated_at"]),
    ):
        op.create_index(name, "generated_reports", columns, unique=False)

    op.create_table(
        "report_schedule_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("schedule_id", sa.String(length=36), nullable=False),
        sa.Column("occurrence_key", sa.String(length=120), nullable=False),
        sa.Column("report_id", sa.String(length=36), nullable=True),
        sa.Column("run_status", sa.String(length=24), nullable=False, server_default=sa.text("'queued'")),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_report_schedule_runs_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["generated_reports.id"],
            name=op.f("fk_report_schedule_runs_report_id_generated_reports"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["report_schedules.id"],
            name=op.f("fk_report_schedule_runs_schedule_id_report_schedules"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_schedule_runs")),
        sa.UniqueConstraint("schedule_id", "occurrence_key", name=op.f("uq_report_schedule_runs_occurrence")),
    )
    op.create_index(op.f("ix_report_schedule_runs_merchant_id"), "report_schedule_runs", ["merchant_id"], unique=False)
    op.create_index(
        "ix_report_schedule_runs_merchant_started", "report_schedule_runs", ["merchant_id", "started_at"], unique=False
    )

    op.create_table(
        "report_evidence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("report_id", sa.String(length=36), nullable=False),
        sa.Column("source_type", sa.String(length=60), nullable=False),
        sa.Column("source_id", sa.String(length=120), nullable=False),
        sa.Column("recorded_value_paise", sa.Integer(), nullable=True),
        sa.Column("calculation_definition", sa.Text(), nullable=False),
        sa.Column("date_cohort", sa.String(length=120), nullable=False),
        sa.Column("source_resource", sa.String(length=240), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_report_evidence_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["generated_reports.id"],
            name=op.f("fk_report_evidence_report_id_generated_reports"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_evidence")),
    )
    for name, columns in (
        (op.f("ix_report_evidence_merchant_id"), ["merchant_id"]),
        ("ix_report_evidence_report", ["report_id"]),
        ("ix_report_evidence_merchant_report", ["merchant_id", "report_id"]),
    ):
        op.create_index(name, "report_evidence", columns, unique=False)

    op.create_table(
        "report_audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("report_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_report_audit_events_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["generated_reports.id"],
            name=op.f("fk_report_audit_events_report_id_generated_reports"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_audit_events")),
    )
    op.create_index(op.f("ix_report_audit_events_merchant_id"), "report_audit_events", ["merchant_id"], unique=False)
    op.create_index("ix_report_audit_report", "report_audit_events", ["report_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_report_audit_report", table_name="report_audit_events")
    op.drop_index(op.f("ix_report_audit_events_merchant_id"), table_name="report_audit_events")
    op.drop_table("report_audit_events")

    op.drop_index("ix_report_evidence_merchant_report", table_name="report_evidence")
    op.drop_index("ix_report_evidence_report", table_name="report_evidence")
    op.drop_index(op.f("ix_report_evidence_merchant_id"), table_name="report_evidence")
    op.drop_table("report_evidence")

    op.drop_index("ix_report_schedule_runs_merchant_started", table_name="report_schedule_runs")
    op.drop_index(op.f("ix_report_schedule_runs_merchant_id"), table_name="report_schedule_runs")
    op.drop_table("report_schedule_runs")

    for name in (
        "ix_generated_reports_merchant_generated",
        "ix_generated_reports_merchant_template",
        "ix_generated_reports_merchant_status",
        "ix_generated_reports_merchant_created",
        op.f("ix_generated_reports_merchant_id"),
    ):
        op.drop_index(name, table_name="generated_reports")
    op.drop_table("generated_reports")

    op.drop_index("ix_report_schedules_due", table_name="report_schedules")
    op.drop_index("ix_report_schedules_merchant_enabled", table_name="report_schedules")
    op.drop_index(op.f("ix_report_schedules_merchant_id"), table_name="report_schedules")
    op.drop_table("report_schedules")

    op.drop_index("ix_report_configurations_merchant_template", table_name="report_configurations")
    op.drop_index("ix_report_configurations_merchant_updated", table_name="report_configurations")
    op.drop_index(op.f("ix_report_configurations_merchant_id"), table_name="report_configurations")
    op.drop_table("report_configurations")
