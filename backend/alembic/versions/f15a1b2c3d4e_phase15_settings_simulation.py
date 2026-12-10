"""phase15_settings_and_simulation_controls

Revision ID: f15a1b2c3d4e
Revises: e6b1c2d3f4a5
Create Date: 2026-11-27 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f15a1b2c3d4e"
down_revision: str | Sequence[str] | None = "e6b1c2d3f4a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB()


def _json_default(value: str) -> sa.text:
    return sa.text(f"'{value}'::jsonb")


def upgrade() -> None:
    op.add_column("merchant_settings", sa.Column("general_preferences", JSONB, server_default=_json_default("{}"), nullable=False))
    op.add_column("merchant_settings", sa.Column("appearance_preferences", JSONB, server_default=_json_default("{}"), nullable=False))
    op.add_column("merchant_settings", sa.Column("financial_preferences", JSONB, server_default=_json_default("{}"), nullable=False))
    op.add_column("merchant_settings", sa.Column("report_preferences", JSONB, server_default=_json_default("{}"), nullable=False))
    op.add_column("merchant_settings", sa.Column("anomaly_preferences", JSONB, server_default=_json_default("{}"), nullable=False))
    op.add_column(
        "merchant_settings",
        sa.Column("configuration_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    op.add_column(
        "merchant_settings",
        sa.Column("last_configured_by", sa.String(length=80), server_default=sa.text("'local_demo'"), nullable=False),
    )
    op.add_column("merchant_settings", sa.Column("last_configured_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column(
        "simulation_runs",
        sa.Column("generated_refunds", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "simulation_runs",
        sa.Column("generated_settlements", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "simulation_runs",
        sa.Column("generated_invoices", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "simulation_runs",
        sa.Column("generated_alerts", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "simulation_runs",
        sa.Column("phase15_metrics_tracked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    op.create_table(
        "simulation_configurations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("config", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name="fk_simulation_configurations_merchant_id_merchants",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_simulation_configurations"),
        sa.UniqueConstraint("merchant_id", name="uq_simulation_configurations_merchant_id"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_simulation_configurations_id_merchant"),
    )
    op.create_index("ix_simulation_configurations_merchant_id", "simulation_configurations", ["merchant_id"], unique=True)

    op.create_table(
        "scenario_executions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_type", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("requested_by", sa.String(length=80), server_default=sa.text("'local_demo'"), nullable=False),
        sa.Column("requested_operations", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("speed", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("configuration_snapshot", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("previous_configuration_snapshot", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("result", JSONB, server_default=_json_default("{}"), nullable=False),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("generated_record_refs", JSONB, server_default=_json_default("[]"), nullable=False),
        sa.Column("simulation_run_id", sa.String(length=36), nullable=True),
        sa.Column("confirmation_accepted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status in ('pending','running','completed','failed','cancelled')",
            name="ck_scenario_executions_status_valid",
        ),
        sa.CheckConstraint("speed in (1,2,5)", name="ck_scenario_executions_speed_valid"),
        sa.CheckConstraint("requested_operations >= 0", name="ck_scenario_executions_operations_nonnegative"),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name="fk_scenario_executions_merchant_id_merchants",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scenario_executions"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_scenario_executions_id_merchant"),
    )
    op.create_index("ix_scenario_executions_merchant_id", "scenario_executions", ["merchant_id"], unique=False)
    op.create_index(
        "ix_scenario_executions_merchant_created",
        "scenario_executions",
        ["merchant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_scenario_executions_merchant_status",
        "scenario_executions",
        ["merchant_id", "status"],
        unique=False,
    )
    op.create_index(
        "uq_scenario_executions_active_per_merchant",
        "scenario_executions",
        ["merchant_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'running')"),
    )

    op.create_table(
        "configuration_audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("field", sa.String(length=120), nullable=False),
        sa.Column("previous_value", JSONB, server_default=_json_default("null"), nullable=True),
        sa.Column("new_value", JSONB, server_default=_json_default("null"), nullable=True),
        sa.Column("actor", sa.String(length=80), server_default=sa.text("'local_demo'"), nullable=False),
        sa.Column("source", sa.String(length=80), server_default=sa.text("'settings_api'"), nullable=False),
        sa.Column("configuration_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name="fk_configuration_audit_events_merchant_id_merchants",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_configuration_audit_events"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_configuration_audit_events_id_merchant"),
    )
    op.create_index("ix_configuration_audit_events_merchant_id", "configuration_audit_events", ["merchant_id"], unique=False)
    op.create_index(
        "ix_configuration_audit_events_merchant_created",
        "configuration_audit_events",
        ["merchant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_configuration_audit_events_merchant_category",
        "configuration_audit_events",
        ["merchant_id", "category"],
        unique=False,
    )
    op.create_index(
        "ix_configuration_audit_events_merchant_field",
        "configuration_audit_events",
        ["merchant_id", "field"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_configuration_audit_events_merchant_field", table_name="configuration_audit_events")
    op.drop_index("ix_configuration_audit_events_merchant_category", table_name="configuration_audit_events")
    op.drop_index("ix_configuration_audit_events_merchant_created", table_name="configuration_audit_events")
    op.drop_index("ix_configuration_audit_events_merchant_id", table_name="configuration_audit_events")
    op.drop_table("configuration_audit_events")

    op.drop_index("uq_scenario_executions_active_per_merchant", table_name="scenario_executions")
    op.drop_index("ix_scenario_executions_merchant_status", table_name="scenario_executions")
    op.drop_index("ix_scenario_executions_merchant_created", table_name="scenario_executions")
    op.drop_index("ix_scenario_executions_merchant_id", table_name="scenario_executions")
    op.drop_table("scenario_executions")

    op.drop_index("ix_simulation_configurations_merchant_id", table_name="simulation_configurations")
    op.drop_table("simulation_configurations")

    op.drop_column("simulation_runs", "phase15_metrics_tracked")
    op.drop_column("simulation_runs", "generated_alerts")
    op.drop_column("simulation_runs", "generated_invoices")
    op.drop_column("simulation_runs", "generated_settlements")
    op.drop_column("simulation_runs", "generated_refunds")

    op.drop_column("merchant_settings", "last_configured_at")
    op.drop_column("merchant_settings", "last_configured_by")
    op.drop_column("merchant_settings", "configuration_version")
    op.drop_column("merchant_settings", "anomaly_preferences")
    op.drop_column("merchant_settings", "report_preferences")
    op.drop_column("merchant_settings", "financial_preferences")
    op.drop_column("merchant_settings", "appearance_preferences")
    op.drop_column("merchant_settings", "general_preferences")
