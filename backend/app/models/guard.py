from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import CreatedAtMixin, new_id

JSONB = postgresql.JSONB()
EMPTY_DICT = sa.text("'{}'::jsonb")
EMPTY_LIST = sa.text("'[]'::jsonb")


class GuardValidationRun(CreatedAtMixin, Base):
    __tablename__ = "guard_validation_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_channel: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="manual")
    source_request_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    message_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    answer_status: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    final_decision: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    answer_summary: Mapped[str] = mapped_column(sa.Text, nullable=False, default="")
    repaired_response: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    metrics: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    limitations: Mapped[list[object]] = mapped_column(JSONB, nullable=False, default=list)
    issue_codes: Mapped[list[object]] = mapped_column(JSONB, nullable=False, default=list)
    claims_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    citation_checks_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    conflicts_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    unsupported_claims_removed: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    amounts_checked: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    citations_checked: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    evidence_coverage_bps: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    validation_duration_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    policy_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    provider_model: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    test_mutation: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    data_cutoff: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_runs_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id", "source_channel", "source_request_id",
            name="uq_guard_runs_source_request",
        ),
        sa.CheckConstraint(
            "evidence_coverage_bps >= 0 AND evidence_coverage_bps <= 10000",
            name="ck_guard_runs_coverage_bps",
        ),
        sa.CheckConstraint(
            "claims_count >= 0 AND conflicts_count >= 0 AND unsupported_claims_removed >= 0",
            name="ck_guard_runs_nonnegative_counts",
        ),
        sa.Index("ix_guard_runs_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_guard_runs_merchant_decision", "merchant_id", "final_decision"),
        sa.Index("ix_guard_runs_merchant_policy", "merchant_id", "policy_version"),
    )


class GuardClaim(CreatedAtMixin, Base):
    __tablename__ = "guard_claims"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    validation_run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    claim_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    severity: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="info")
    value_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    expected_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(12), nullable=False, default="INR")
    evidence_refs: Mapped[list[object]] = mapped_column(JSONB, nullable=False, default=list)
    citation_refs: Mapped[list[object]] = mapped_column(JSONB, nullable=False, default=list)
    period: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_claims_id_merchant"),
        sa.ForeignKeyConstraint(
            ["validation_run_id", "merchant_id"],
            ["guard_validation_runs.id", "guard_validation_runs.merchant_id"],
            name="fk_guard_claims_run_merchant",
            ondelete="RESTRICT",
        ),
        sa.Index("ix_guard_claims_run", "merchant_id", "validation_run_id"),
        sa.Index("ix_guard_claims_status", "merchant_id", "status"),
        sa.Index("ix_guard_claims_type", "merchant_id", "claim_type"),
    )


class GuardCitationCheck(CreatedAtMixin, Base):
    __tablename__ = "guard_citation_checks"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    validation_run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    citation_id: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    evidence_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_citations_id_merchant"),
        sa.ForeignKeyConstraint(
            ["validation_run_id", "merchant_id"],
            ["guard_validation_runs.id", "guard_validation_runs.merchant_id"],
            name="fk_guard_citations_run_merchant",
            ondelete="RESTRICT",
        ),
        sa.Index("ix_guard_citations_run", "merchant_id", "validation_run_id"),
    )


class GuardConflict(CreatedAtMixin, Base):
    __tablename__ = "guard_conflicts"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    validation_run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    conflict_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    severity: Mapped[str] = mapped_column(sa.String(20), nullable=False, default="warning")
    claim_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    evidence_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    expected_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    actual_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_conflicts_id_merchant"),
        sa.ForeignKeyConstraint(
            ["validation_run_id", "merchant_id"],
            ["guard_validation_runs.id", "guard_validation_runs.merchant_id"],
            name="fk_guard_conflicts_run_merchant",
            ondelete="RESTRICT",
        ),
        sa.Index("ix_guard_conflicts_run", "merchant_id", "validation_run_id"),
        sa.Index("ix_guard_conflicts_type", "merchant_id", "conflict_type"),
    )


class GuardAuditEvent(CreatedAtMixin, Base):
    __tablename__ = "guard_audit_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    validation_run_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False, default="system")
    action: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_audit_id_merchant"),
        sa.ForeignKeyConstraint(
            ["validation_run_id", "merchant_id"],
            ["guard_validation_runs.id", "guard_validation_runs.merchant_id"],
            name="fk_guard_audit_run_merchant",
            ondelete="RESTRICT",
        ),
        sa.Index("ix_guard_audit_merchant_created", "merchant_id", "created_at"),
    )


class GuardPolicy(CreatedAtMixin, Base):
    __tablename__ = "guard_policies"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    policy_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    critical_rules: Mapped[list[object]] = mapped_column(JSONB, nullable=False, default=list)
    editable_limits: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True, server_default=sa.true())
    updated_by: Mapped[str] = mapped_column(sa.String(36), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_policies_id_merchant"),
        sa.UniqueConstraint("merchant_id", "policy_version", name="uq_guard_policies_version"),
        sa.Index("ix_guard_policies_merchant_version", "merchant_id", "policy_version"),
    )


class GuardEvaluationRun(CreatedAtMixin, Base):
    __tablename__ = "guard_evaluation_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    requested_by: Mapped[str] = mapped_column(sa.String(36), nullable=False, default="system")
    status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="running")
    provider_mode: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="deterministic")
    provider_model: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    case_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    dataset_checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    metrics: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_eval_runs_id_merchant"),
        sa.CheckConstraint("case_count >= 0", name="ck_guard_eval_runs_case_count"),
        sa.Index("ix_guard_eval_runs_merchant_created", "merchant_id", "created_at"),
    )


class GuardEvaluationCase(CreatedAtMixin, Base):
    __tablename__ = "guard_evaluation_cases"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    case_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    mutation: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    expected: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    actual: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    outcome: Mapped[str] = mapped_column(sa.String(8), nullable=False)
    detected: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    metrics: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_guard_eval_cases_id_merchant"),
        sa.UniqueConstraint("run_id", "case_id", name="uq_guard_eval_cases_run_case"),
        sa.ForeignKeyConstraint(
            ["run_id", "merchant_id"],
            ["guard_evaluation_runs.id", "guard_evaluation_runs.merchant_id"],
            name="fk_guard_eval_cases_run_merchant",
            ondelete="RESTRICT",
        ),
        sa.Index("ix_guard_eval_cases_run", "merchant_id", "run_id"),
        sa.Index("ix_guard_eval_cases_outcome", "merchant_id", "outcome"),
    )
