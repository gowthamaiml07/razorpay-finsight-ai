from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a22b1c2d3e4f"
down_revision: str | Sequence[str] | None = "f21a1b2c3d4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB
EMPTY_DICT = sa.text("'{}'::jsonb")
EMPTY_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "guard_validation_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_channel", sa.String(length=32), nullable=False, server_default=sa.text("'manual'")),
        sa.Column("source_request_id", sa.String(length=120), nullable=True),
        sa.Column("conversation_id", sa.String(length=36), nullable=True),
        sa.Column("message_id", sa.String(length=36), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer_status", sa.String(length=40), nullable=False),
        sa.Column("final_decision", sa.String(length=40), nullable=False),
        sa.Column("answer_summary", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("repaired_response", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("metrics", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("limitations", JSONB(), nullable=False, server_default=EMPTY_LIST),
        sa.Column("issue_codes", JSONB(), nullable=False, server_default=EMPTY_LIST),
        sa.Column("claims_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("citation_checks_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("conflicts_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("unsupported_claims_removed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("amounts_checked", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("citations_checked", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("evidence_coverage_bps", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("validation_duration_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("policy_version", sa.String(length=40), nullable=False),
        sa.Column("provider_model", sa.String(length=80), nullable=True),
        sa.Column("test_mutation", sa.String(length=60), nullable=True),
        sa.Column("data_cutoff", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_runs_id_merchant"),
        sa.UniqueConstraint("merchant_id", "source_channel", "source_request_id", name="uq_guard_runs_source_request"),
        sa.CheckConstraint("evidence_coverage_bps >= 0 AND evidence_coverage_bps <= 10000", name="ck_guard_runs_coverage_bps"),
        sa.CheckConstraint("claims_count >= 0 AND conflicts_count >= 0 AND unsupported_claims_removed >= 0", name="ck_guard_runs_nonnegative_counts"),
    )
    op.create_index("ix_guard_validation_runs_merchant_id", "guard_validation_runs", ["merchant_id"])
    op.create_index("ix_guard_runs_merchant_created", "guard_validation_runs", ["merchant_id", "created_at"])
    op.create_index("ix_guard_runs_merchant_decision", "guard_validation_runs", ["merchant_id", "final_decision"])
    op.create_index("ix_guard_runs_merchant_policy", "guard_validation_runs", ["merchant_id", "policy_version"])

    op.create_table(
        "guard_claims",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("validation_run_id", sa.String(length=36), nullable=False),
        sa.Column("claim_type", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("reason_code", sa.String(length=80), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default=sa.text("'info'")),
        sa.Column("value_paise", sa.BigInteger(), nullable=True),
        sa.Column("expected_paise", sa.BigInteger(), nullable=True),
        sa.Column("currency", sa.String(length=12), nullable=False, server_default=sa.text("'INR'")),
        sa.Column("evidence_refs", JSONB(), nullable=False, server_default=EMPTY_LIST),
        sa.Column("citation_refs", JSONB(), nullable=False, server_default=EMPTY_LIST),
        sa.Column("period", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("detail", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_claims_id_merchant"),
        sa.ForeignKeyConstraint(["validation_run_id", "merchant_id"], ["guard_validation_runs.id", "guard_validation_runs.merchant_id"], name="fk_guard_claims_run_merchant", ondelete="RESTRICT"),
    )
    op.create_index("ix_guard_claims_merchant_id", "guard_claims", ["merchant_id"])
    op.create_index("ix_guard_claims_run", "guard_claims", ["merchant_id", "validation_run_id"])
    op.create_index("ix_guard_claims_status", "guard_claims", ["merchant_id", "status"])
    op.create_index("ix_guard_claims_type", "guard_claims", ["merchant_id", "claim_type"])

    op.create_table(
        "guard_citation_checks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("validation_run_id", sa.String(length=36), nullable=False),
        sa.Column("citation_id", sa.String(length=120), nullable=False),
        sa.Column("evidence_id", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("reason_code", sa.String(length=80), nullable=True),
        sa.Column("detail", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_citations_id_merchant"),
        sa.ForeignKeyConstraint(["validation_run_id", "merchant_id"], ["guard_validation_runs.id", "guard_validation_runs.merchant_id"], name="fk_guard_citations_run_merchant", ondelete="RESTRICT"),
    )
    op.create_index("ix_guard_citation_checks_merchant_id", "guard_citation_checks", ["merchant_id"])
    op.create_index("ix_guard_citations_run", "guard_citation_checks", ["merchant_id", "validation_run_id"])

    op.create_table(
        "guard_conflicts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("validation_run_id", sa.String(length=36), nullable=False),
        sa.Column("conflict_type", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default=sa.text("'warning'")),
        sa.Column("claim_id", sa.String(length=36), nullable=True),
        sa.Column("evidence_id", sa.String(length=120), nullable=True),
        sa.Column("expected_paise", sa.BigInteger(), nullable=True),
        sa.Column("actual_paise", sa.BigInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("detail", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_conflicts_id_merchant"),
        sa.ForeignKeyConstraint(["validation_run_id", "merchant_id"], ["guard_validation_runs.id", "guard_validation_runs.merchant_id"], name="fk_guard_conflicts_run_merchant", ondelete="RESTRICT"),
    )
    op.create_index("ix_guard_conflicts_merchant_id", "guard_conflicts", ["merchant_id"])
    op.create_index("ix_guard_conflicts_run", "guard_conflicts", ["merchant_id", "validation_run_id"])
    op.create_index("ix_guard_conflicts_type", "guard_conflicts", ["merchant_id", "conflict_type"])

    op.create_table(
        "guard_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("validation_run_id", sa.String(length=36), nullable=True),
        sa.Column("user_id", sa.String(length=36), nullable=False, server_default=sa.text("'system'")),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("payload", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_audit_id_merchant"),
        sa.ForeignKeyConstraint(["validation_run_id", "merchant_id"], ["guard_validation_runs.id", "guard_validation_runs.merchant_id"], name="fk_guard_audit_run_merchant", ondelete="RESTRICT"),
    )
    op.create_index("ix_guard_audit_events_merchant_id", "guard_audit_events", ["merchant_id"])
    op.create_index("ix_guard_audit_merchant_created", "guard_audit_events", ["merchant_id", "created_at"])

    op.create_table(
        "guard_policies",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("policy_version", sa.String(length=40), nullable=False),
        sa.Column("critical_rules", JSONB(), nullable=False, server_default=EMPTY_LIST),
        sa.Column("editable_limits", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_by", sa.String(length=36), nullable=False, server_default=sa.text("'system'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_policies_id_merchant"),
        sa.UniqueConstraint("merchant_id", "policy_version", name="uq_guard_policies_version"),
    )
    op.create_index("ix_guard_policies_merchant_id", "guard_policies", ["merchant_id"])
    op.create_index("ix_guard_policies_merchant_version", "guard_policies", ["merchant_id", "policy_version"])

    op.create_table(
        "guard_evaluation_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requested_by", sa.String(length=36), nullable=False, server_default=sa.text("'system'")),
        sa.Column("status", sa.String(length=24), nullable=False, server_default=sa.text("'running'")),
        sa.Column("provider_mode", sa.String(length=24), nullable=False, server_default=sa.text("'deterministic'")),
        sa.Column("provider_model", sa.String(length=80), nullable=True),
        sa.Column("case_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("dataset_checksum", sa.String(length=64), nullable=False),
        sa.Column("metrics", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_eval_runs_id_merchant"),
        sa.CheckConstraint("case_count >= 0", name="ck_guard_eval_runs_case_count"),
    )
    op.create_index("ix_guard_evaluation_runs_merchant_id", "guard_evaluation_runs", ["merchant_id"])
    op.create_index("ix_guard_eval_runs_merchant_created", "guard_evaluation_runs", ["merchant_id", "created_at"])

    op.create_table(
        "guard_evaluation_cases",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("mutation", sa.String(length=60), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("expected", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("actual", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("outcome", sa.String(length=8), nullable=False),
        sa.Column("detected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("metrics", JSONB(), nullable=False, server_default=EMPTY_DICT),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_eval_cases_id_merchant"),
        sa.UniqueConstraint("run_id", "case_id", name="uq_guard_eval_cases_run_case"),
        sa.ForeignKeyConstraint(["run_id", "merchant_id"], ["guard_evaluation_runs.id", "guard_evaluation_runs.merchant_id"], name="fk_guard_eval_cases_run_merchant", ondelete="RESTRICT"),
    )
    op.create_index("ix_guard_evaluation_cases_merchant_id", "guard_evaluation_cases", ["merchant_id"])
    op.create_index("ix_guard_eval_cases_run", "guard_evaluation_cases", ["merchant_id", "run_id"])
    op.create_index("ix_guard_eval_cases_outcome", "guard_evaluation_cases", ["merchant_id", "outcome"])


def downgrade() -> None:
    op.drop_index("ix_guard_eval_cases_outcome", table_name="guard_evaluation_cases")
    op.drop_index("ix_guard_eval_cases_run", table_name="guard_evaluation_cases")
    op.drop_index("ix_guard_evaluation_cases_merchant_id", table_name="guard_evaluation_cases")
    op.drop_table("guard_evaluation_cases")
    op.drop_index("ix_guard_eval_runs_merchant_created", table_name="guard_evaluation_runs")
    op.drop_index("ix_guard_evaluation_runs_merchant_id", table_name="guard_evaluation_runs")
    op.drop_table("guard_evaluation_runs")
    op.drop_index("ix_guard_policies_merchant_version", table_name="guard_policies")
    op.drop_index("ix_guard_policies_merchant_id", table_name="guard_policies")
    op.drop_table("guard_policies")
    op.drop_index("ix_guard_audit_merchant_created", table_name="guard_audit_events")
    op.drop_index("ix_guard_audit_events_merchant_id", table_name="guard_audit_events")
    op.drop_table("guard_audit_events")
    op.drop_index("ix_guard_conflicts_type", table_name="guard_conflicts")
    op.drop_index("ix_guard_conflicts_run", table_name="guard_conflicts")
    op.drop_index("ix_guard_conflicts_merchant_id", table_name="guard_conflicts")
    op.drop_table("guard_conflicts")
    op.drop_index("ix_guard_citations_run", table_name="guard_citation_checks")
    op.drop_index("ix_guard_citation_checks_merchant_id", table_name="guard_citation_checks")
    op.drop_table("guard_citation_checks")
    op.drop_index("ix_guard_claims_type", table_name="guard_claims")
    op.drop_index("ix_guard_claims_status", table_name="guard_claims")
    op.drop_index("ix_guard_claims_run", table_name="guard_claims")
    op.drop_index("ix_guard_claims_merchant_id", table_name="guard_claims")
    op.drop_table("guard_claims")
    op.drop_index("ix_guard_runs_merchant_policy", table_name="guard_validation_runs")
    op.drop_index("ix_guard_runs_merchant_decision", table_name="guard_validation_runs")
    op.drop_index("ix_guard_runs_merchant_created", table_name="guard_validation_runs")
    op.drop_index("ix_guard_validation_runs_merchant_id", table_name="guard_validation_runs")
    op.drop_table("guard_validation_runs")
