"""phase17_reconciliation_engine

Revision ID: b17c1d2e3f4a
Revises: a16b1c2d3e4f
Create Date: 2026-11-28 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b17c1d2e3f4a"
down_revision: str | Sequence[str] | None = "a16b1c2d3e4f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB

RECONCILIATION_STATUSES = (
    "matched",
    "partially_matched",
    "unmatched",
    "shortfall",
    "excess_payout",
    "missing_evidence",
    "pending_settlement",
    "not_eligible",
    "requires_review",
    "resolved_internally",
)
EVIDENCE_STATUSES = ("complete", "partial", "missing", "not_required")
REVIEW_STATUSES = ("unreviewed", "in_review", "accepted", "rejected", "resolved")
EVIDENCE_CLASSIFICATIONS = (
    "recorded_financial_value",
    "deterministically_calculated_value",
    "historical_comparison",
    "statistical_estimate",
    "missing_evidence",
    "explicit_assumption",
)
MATCHING_METHODS = (
    "explicit_relationship",
    "exact_reference",
    "supported_calculated",
    "ambiguous_candidate",
    "not_evaluated",
)


def _in_values(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def upgrade() -> None:
    for status in RECONCILIATION_STATUSES:
        op.execute(f"ALTER TYPE reconciliation_status ADD VALUE IF NOT EXISTS '{status}'")

    op.add_column("reconciliation_runs", sa.Column("reconciliation_reference", sa.String(length=80), nullable=True))
    op.add_column(
        "reconciliation_runs",
        sa.Column("trigger_type", sa.String(length=24), server_default=sa.text("'manual'"), nullable=False),
    )
    op.add_column("reconciliation_runs", sa.Column("idempotency_key", sa.String(length=120), nullable=True))
    op.add_column("reconciliation_runs", sa.Column("entity_type", sa.String(length=40), nullable=True))
    op.add_column("reconciliation_runs", sa.Column("entity_id", sa.String(length=36), nullable=True))
    op.add_column("reconciliation_runs", sa.Column("actor_label", sa.String(length=120), nullable=True))
    op.add_column(
        "reconciliation_runs",
        sa.Column("results_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "reconciliation_runs",
        sa.Column("discrepancy_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "reconciliation_runs",
        sa.Column(
            "calculation_version",
            sa.String(length=40),
            server_default=sa.text("'phase17-reconciliation-v1'"),
            nullable=False,
        ),
    )
    op.add_column(
        "reconciliation_runs",
        sa.Column(
            "matching_rule_version",
            sa.String(length=40),
            server_default=sa.text("'phase17-matching-v1'"),
            nullable=False,
        ),
    )
    op.add_column(
        "reconciliation_runs",
        sa.Column("summary", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
    )
    op.execute("UPDATE reconciliation_runs SET reconciliation_reference = id WHERE reconciliation_reference IS NULL")
    op.alter_column("reconciliation_runs", "reconciliation_reference", nullable=False)
    op.create_unique_constraint(
        "uq_reconciliation_runs_reference", "reconciliation_runs", ["merchant_id", "reconciliation_reference"]
    )
    op.create_unique_constraint(
        "uq_reconciliation_runs_idempotency", "reconciliation_runs", ["merchant_id", "idempotency_key"]
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_runs_reconciliation_run_trigger_valid"),
        "reconciliation_runs",
        "trigger_type IN ('manual', 'entity', 'period', 'incremental', 'scheduled', 'event')",
    )
    op.create_index("ix_reconciliation_runs_merchant_reference", "reconciliation_runs", ["merchant_id", "reconciliation_reference"])

    op.alter_column("reconciliation_items", "settlement_id", existing_type=sa.String(length=36), nullable=True)
    op.add_column("reconciliation_items", sa.Column("reconciliation_reference", sa.String(length=80), nullable=True))
    for column_name in ("entity_type", "entity_id", "entity_reference"):
        op.add_column(
            "reconciliation_items",
            sa.Column(column_name, sa.String(length=40 if column_name == "entity_type" else (36 if column_name == "entity_id" else 120)), nullable=True),
        )
    op.execute("UPDATE reconciliation_items SET reconciliation_reference = id WHERE reconciliation_reference IS NULL")
    op.execute("UPDATE reconciliation_items SET entity_type = 'settlement' WHERE entity_type IS NULL")
    op.execute("UPDATE reconciliation_items SET entity_id = settlement_id WHERE entity_id IS NULL")
    op.execute("UPDATE reconciliation_items SET entity_reference = settlement_id WHERE entity_reference IS NULL")
    for column_name in ("reconciliation_reference", "entity_type", "entity_id", "entity_reference"):
        op.alter_column("reconciliation_items", column_name, nullable=False)

    op.add_column(
        "reconciliation_items",
        sa.Column("absolute_difference_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.execute("UPDATE reconciliation_items SET absolute_difference_paise = abs(difference_paise)")
    item_columns = (
        ("discrepancy_category", sa.String(length=60), None),
        ("review_priority", sa.String(length=16), "'low'"),
        ("review_status", sa.String(length=32), "'unreviewed'"),
        ("matching_method", sa.String(length=32), "'not_evaluated'"),
        ("matched_amount_paise", sa.BigInteger(), "0"),
        ("unmatched_amount_paise", sa.BigInteger(), "0"),
        ("matching_rule_version", sa.String(length=40), "'phase17-matching-v1'"),
        ("evidence_status", sa.String(length=24), "'missing'"),
        ("calculation_version", sa.String(length=40), "'phase17-reconciliation-v1'"),
        ("evaluated_at", sa.DateTime(timezone=True), sa.text("now()")),
        ("source_path", sa.String(length=200), None),
        ("updated_at", sa.DateTime(timezone=True), sa.text("now()")),
    )
    for name, column, default in item_columns:
        op.add_column(
            "reconciliation_items",
            sa.Column(name, column, server_default=sa.text(default) if isinstance(default, str) else default, nullable=True if default is None else False),
        )
    for name, column in (
        ("calculation_breakdown", sa.text("'[]'::jsonb")),
        ("related_records", sa.text("'[]'::jsonb")),
        ("related_alerts", sa.text("'[]'::jsonb")),
    ):
        op.add_column("reconciliation_items", sa.Column(name, JSONB(), server_default=column, nullable=False))

    op.create_unique_constraint(
        "uq_reconciliation_items_reference", "reconciliation_items", ["merchant_id", "reconciliation_reference"]
    )
    op.create_unique_constraint(
        "uq_reconciliation_items_entity",
        "reconciliation_items",
        ["merchant_id", "reconciliation_run_id", "entity_type", "entity_id"],
    )
    op.create_unique_constraint(
        "uq_reconciliation_items_id_merchant", "reconciliation_items", ["id", "merchant_id"]
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_absolute_nonnegative"),
        "reconciliation_items",
        "absolute_difference_paise >= 0",
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_matched_nonnegative"), "reconciliation_items", "matched_amount_paise >= 0"
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_unmatched_nonnegative"), "reconciliation_items", "unmatched_amount_paise >= 0"
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_status_valid"),
        "reconciliation_items",
        "reconciliation_status IN ("
        + _in_values(RECONCILIATION_STATUSES + ("discrepancy", "missing", "ignored"))
        + ")",
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_review_status_valid"),
        "reconciliation_items",
        f"review_status IN ({_in_values(REVIEW_STATUSES)})",
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_evidence_status_valid"),
        "reconciliation_items",
        f"evidence_status IN ({_in_values(EVIDENCE_STATUSES)})",
    )
    op.create_check_constraint(
        op.f("ck_reconciliation_items_reconciliation_item_matching_method_valid"),
        "reconciliation_items",
        f"matching_method IN ({_in_values(MATCHING_METHODS)})",
    )
    op.create_index(
        "ix_reconciliation_items_merchant_status", "reconciliation_items", ["merchant_id", "reconciliation_status"]
    )
    op.create_index(
        "ix_reconciliation_items_merchant_category",
        "reconciliation_items",
        ["merchant_id", "discrepancy_category"],
    )
    op.create_index(
        "ix_reconciliation_items_merchant_entity",
        "reconciliation_items",
        ["merchant_id", "entity_type", "entity_id"],
    )
    op.create_index(
        "ix_reconciliation_items_merchant_evaluated",
        "reconciliation_items",
        ["merchant_id", "evaluated_at"],
    )

    op.create_table(
        "reconciliation_evidence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_item_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=80), nullable=False),
        sa.Column("source_entity_type", sa.String(length=40), nullable=False),
        sa.Column("source_entity_id", sa.String(length=80), nullable=False),
        sa.Column("source_field", sa.String(length=80), nullable=False),
        sa.Column("recorded_value", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'INR'"), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculation_reference", sa.String(length=120), nullable=True),
        sa.Column("source_record_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("source_navigation_path", sa.String(length=200), nullable=False),
        sa.Column("classification", sa.String(length=40), nullable=False),
        sa.Column(
            "calculation_version",
            sa.String(length=40),
            server_default=sa.text("'phase17-reconciliation-v1'"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_evidence_item_merchant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"], ["merchants.id"], name=op.f("fk_reconciliation_evidence_merchant_id_merchants"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_evidence")),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_evidence_id_merchant"),
        sa.UniqueConstraint("merchant_id", "evidence_id", name="uq_reconciliation_evidence_reference"),
        sa.CheckConstraint(
            f"classification IN ({_in_values(EVIDENCE_CLASSIFICATIONS)})",
            name=op.f("ck_reconciliation_evidence_reconciliation_evidence_classification_valid"),
        ),
    )
    op.create_index("ix_reconciliation_evidence_merchant_id", "reconciliation_evidence", ["merchant_id"])
    op.create_index("ix_reconciliation_evidence_item", "reconciliation_evidence", ["reconciliation_item_id", "id"])
    op.create_index(
        "ix_reconciliation_evidence_merchant_source",
        "reconciliation_evidence",
        ["merchant_id", "source_entity_type", "source_entity_id"],
    )

    op.create_table(
        "reconciliation_calculation_traces",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_item_id", sa.String(length=36), nullable=False),
        sa.Column("calculation_id", sa.String(length=80), nullable=False),
        sa.Column("calculation_name", sa.String(length=120), nullable=False),
        sa.Column("formula_version", sa.String(length=40), nullable=False),
        sa.Column("inputs", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("intermediate_totals", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("operations", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("final_result_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("missing_inputs", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("rounding_rules", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_calculation_item_merchant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_reconciliation_calculation_traces_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_calculation_traces")),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_calculation_id_merchant"),
        sa.UniqueConstraint("merchant_id", "calculation_id", name="uq_reconciliation_calculation_reference"),
        sa.UniqueConstraint("merchant_id", "reconciliation_item_id", name="uq_reconciliation_calculation_item"),
    )
    op.create_index("ix_reconciliation_calculation_traces_merchant_id", "reconciliation_calculation_traces", ["merchant_id"])
    op.create_index(
        "ix_reconciliation_calculation_merchant", "reconciliation_calculation_traces", ["merchant_id", "executed_at"]
    )

    op.create_table(
        "reconciliation_review_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_item_id", sa.String(length=36), nullable=False),
        sa.Column("actor_label", sa.String(length=120), nullable=False),
        sa.Column("previous_review_status", sa.String(length=32), nullable=False),
        sa.Column("new_review_status", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_review_item_merchant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_reconciliation_review_events_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_review_events")),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_review_id_merchant"),
        sa.CheckConstraint(
            f"new_review_status IN ({_in_values(REVIEW_STATUSES)})",
            name=op.f("ck_reconciliation_review_events_reconciliation_review_status_valid"),
        ),
    )
    op.create_index("ix_reconciliation_review_events_merchant_id", "reconciliation_review_events", ["merchant_id"])
    op.create_index("ix_reconciliation_review_item", "reconciliation_review_events", ["reconciliation_item_id", "created_at"])
    op.create_index(
        "ix_reconciliation_review_merchant_created", "reconciliation_review_events", ["merchant_id", "created_at"]
    )

    op.create_table(
        "reconciliation_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_run_id", sa.String(length=36), nullable=True),
        sa.Column("scope", sa.String(length=40), server_default=sa.text("'summary'"), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("payload", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["reconciliation_run_id", "merchant_id"],
            ["reconciliation_runs.id", "reconciliation_runs.merchant_id"],
            name="fk_reconciliation_snapshot_run_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_reconciliation_snapshots_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_snapshots")),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_snapshot_id_merchant"),
        sa.UniqueConstraint("merchant_id", "idempotency_key", name="uq_reconciliation_snapshot_idempotency"),
        sa.CheckConstraint(
            "scope IN ('summary', 'discrepancies', 'evidence', 'payout_analysis', 'execution')",
            name=op.f("ck_reconciliation_snapshots_reconciliation_snapshot_scope_valid"),
        ),
    )
    op.create_index("ix_reconciliation_snapshots_merchant_id", "reconciliation_snapshots", ["merchant_id"])
    op.create_index(
        "ix_reconciliation_snapshot_merchant_scope", "reconciliation_snapshots", ["merchant_id", "scope", "created_at"]
    )

    op.create_table(
        "reconciliation_matching_candidates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("reconciliation_item_id", sa.String(length=36), nullable=False),
        sa.Column("candidate_entity_type", sa.String(length=40), nullable=False),
        sa.Column("candidate_entity_id", sa.String(length=80), nullable=False),
        sa.Column("candidate_reference", sa.String(length=120), nullable=False),
        sa.Column("relationship", sa.String(length=60), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=True),
        sa.Column("matching_method", sa.String(length=32), nullable=False),
        sa.Column(
            "matching_rule_version",
            sa.String(length=40),
            server_default=sa.text("'phase17-matching-v1'"),
            nullable=False,
        ),
        sa.Column("evidence_path", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_candidate_item_merchant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_reconciliation_matching_candidates_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_matching_candidates")),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_candidate_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "reconciliation_item_id",
            "candidate_entity_type",
            "candidate_entity_id",
            name="uq_reconciliation_candidate_entity",
        ),
        sa.CheckConstraint(
            f"matching_method IN ({_in_values(MATCHING_METHODS)})",
            name=op.f("ck_reconciliation_matching_candidates_reconciliation_candidate_method_valid"),
        ),
    )
    op.create_index("ix_reconciliation_matching_candidates_merchant_id", "reconciliation_matching_candidates", ["merchant_id"])
    op.create_index("ix_reconciliation_candidate_item", "reconciliation_matching_candidates", ["reconciliation_item_id", "id"])
    op.create_index(
        "ix_reconciliation_candidate_merchant", "reconciliation_matching_candidates", ["merchant_id", "candidate_entity_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_reconciliation_candidate_merchant", table_name="reconciliation_matching_candidates")
    op.drop_index("ix_reconciliation_candidate_item", table_name="reconciliation_matching_candidates")
    op.drop_index("ix_reconciliation_matching_candidates_merchant_id", table_name="reconciliation_matching_candidates")
    op.drop_table("reconciliation_matching_candidates")

    op.drop_index("ix_reconciliation_snapshot_merchant_scope", table_name="reconciliation_snapshots")
    op.drop_index("ix_reconciliation_snapshots_merchant_id", table_name="reconciliation_snapshots")
    op.drop_table("reconciliation_snapshots")

    op.drop_index("ix_reconciliation_review_merchant_created", table_name="reconciliation_review_events")
    op.drop_index("ix_reconciliation_review_item", table_name="reconciliation_review_events")
    op.drop_index("ix_reconciliation_review_events_merchant_id", table_name="reconciliation_review_events")
    op.drop_table("reconciliation_review_events")

    op.drop_index("ix_reconciliation_calculation_merchant", table_name="reconciliation_calculation_traces")
    op.drop_index("ix_reconciliation_calculation_traces_merchant_id", table_name="reconciliation_calculation_traces")
    op.drop_table("reconciliation_calculation_traces")

    op.drop_index("ix_reconciliation_evidence_merchant_source", table_name="reconciliation_evidence")
    op.drop_index("ix_reconciliation_evidence_item", table_name="reconciliation_evidence")
    op.drop_index("ix_reconciliation_evidence_merchant_id", table_name="reconciliation_evidence")
    op.drop_table("reconciliation_evidence")

    op.drop_index("ix_reconciliation_items_merchant_evaluated", table_name="reconciliation_items")
    op.drop_index("ix_reconciliation_items_merchant_entity", table_name="reconciliation_items")
    op.drop_index("ix_reconciliation_items_merchant_category", table_name="reconciliation_items")
    op.drop_index("ix_reconciliation_items_merchant_status", table_name="reconciliation_items")
    for constraint in (
        "ck_reconciliation_items_reconciliation_item_matching_method_valid",
        "ck_reconciliation_items_reconciliation_item_evidence_status_valid",
        "ck_reconciliation_items_reconciliation_item_review_status_valid",
        "ck_reconciliation_items_reconciliation_item_status_valid",
        "ck_reconciliation_items_reconciliation_item_unmatched_nonnegative",
        "ck_reconciliation_items_reconciliation_item_matched_nonnegative",
        "ck_reconciliation_items_reconciliation_item_absolute_nonnegative",
    ):
        op.drop_constraint(op.f(constraint), "reconciliation_items", type_="check")
    for constraint in (
        "uq_reconciliation_items_id_merchant",
        "uq_reconciliation_items_entity",
        "uq_reconciliation_items_reference",
    ):
        op.drop_constraint(constraint, "reconciliation_items", type_="unique")
    for name in (
        "related_alerts",
        "related_records",
        "calculation_breakdown",
        "updated_at",
        "source_path",
        "evaluated_at",
        "calculation_version",
        "evidence_status",
        "matching_rule_version",
        "unmatched_amount_paise",
        "matched_amount_paise",
        "matching_method",
        "review_status",
        "review_priority",
        "discrepancy_category",
        "absolute_difference_paise",
        "entity_reference",
        "entity_id",
        "entity_type",
        "reconciliation_reference",
    ):
        op.drop_column("reconciliation_items", name)
    op.execute("DELETE FROM reconciliation_items WHERE settlement_id IS NULL")
    op.alter_column("reconciliation_items", "settlement_id", existing_type=sa.String(length=36), nullable=False)

    op.drop_index("ix_reconciliation_runs_merchant_reference", table_name="reconciliation_runs")
    op.drop_constraint(op.f("ck_reconciliation_runs_reconciliation_run_trigger_valid"), "reconciliation_runs", type_="check")
    op.drop_constraint("uq_reconciliation_runs_idempotency", "reconciliation_runs", type_="unique")
    op.drop_constraint("uq_reconciliation_runs_reference", "reconciliation_runs", type_="unique")
    for name in (
        "summary",
        "matching_rule_version",
        "calculation_version",
        "discrepancy_count",
        "results_count",
        "actor_label",
        "entity_id",
        "entity_type",
        "idempotency_key",
        "trigger_type",
        "reconciliation_reference",
    ):
        op.drop_column("reconciliation_runs", name)
