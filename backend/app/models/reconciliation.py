from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ReconciliationRunStatus, ReconciliationStatus
from app.db.base import Base
from app.models.common import sa_enum
from app.models.settlement import Settlement

JSONB = postgresql.JSONB()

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
    "discrepancy",
    "missing",
    "ignored",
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


class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_reference: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    period_start: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    run_status: Mapped[ReconciliationRunStatus] = mapped_column(
        sa_enum(ReconciliationRunStatus, "reconciliation_run_status"),
        nullable=False,
        default=ReconciliationRunStatus.PENDING,
    )
    trigger_type: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="manual")
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    entity_type: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    actor_label: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    expected_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    actual_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    difference_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    results_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    discrepancy_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    calculation_version: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="phase17-reconciliation-v1")
    matching_rule_version: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="phase17-matching-v1")
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    items: Mapped[list["ReconciliationItem"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        overlaps="reconciliation_items",
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_runs_id_merchant"),
        sa.UniqueConstraint("merchant_id", "reconciliation_reference", name="uq_reconciliation_runs_reference"),
        sa.UniqueConstraint("merchant_id", "idempotency_key", name="uq_reconciliation_runs_idempotency"),
        sa.CheckConstraint(
            "difference_paise = actual_amount_paise - expected_amount_paise",
            name="reconciliation_run_difference_matches",
        ),
        sa.CheckConstraint(
            "trigger_type IN ('manual', 'entity', 'period', 'incremental', 'scheduled', 'event')",
            name="reconciliation_run_trigger_valid",
        ),
        sa.Index("ix_reconciliation_runs_merchant_period", "merchant_id", "period_start", "period_end"),
        sa.Index("ix_reconciliation_runs_merchant_status", "merchant_id", "run_status"),
        sa.Index("ix_reconciliation_runs_merchant_reference", "merchant_id", "reconciliation_reference"),
    )


class ReconciliationItem(Base):
    __tablename__ = "reconciliation_items"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    reconciliation_reference: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    settlement_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    entity_type: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="settlement")
    entity_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    entity_reference: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    expected_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    actual_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    difference_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    absolute_difference_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    reconciliation_status: Mapped[ReconciliationStatus] = mapped_column(
        sa_enum(ReconciliationStatus, "reconciliation_status"),
        nullable=False,
    )
    discrepancy_category: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    review_priority: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="low")
    review_status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="unreviewed")
    matching_method: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="not_evaluated")
    matched_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    unmatched_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    matching_rule_version: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="phase17-matching-v1")
    evidence_status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="missing")
    calculation_version: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="phase17-reconciliation-v1")
    evaluated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    explanation: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    source_path: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    calculation_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    related_records: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    related_alerts: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    run: Mapped[ReconciliationRun] = relationship(back_populates="items", overlaps="reconciliation_items")
    settlement: Mapped[Settlement | None] = relationship(
        back_populates="reconciliation_items",
        overlaps="items,run",
    )

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_run_id", "merchant_id"],
            ["reconciliation_runs.id", "reconciliation_runs.merchant_id"],
            name="fk_reconciliation_items_run_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["settlement_id", "merchant_id"],
            ["settlements.id", "settlements.merchant_id"],
            name="fk_reconciliation_items_settlement_merchant",
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "reconciliation_run_id",
            "settlement_id",
            name="uq_reconciliation_items_settlement",
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "reconciliation_run_id",
            "entity_type",
            "entity_id",
            name="uq_reconciliation_items_entity",
        ),
        sa.UniqueConstraint("merchant_id", "reconciliation_reference", name="uq_reconciliation_items_reference"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_items_id_merchant"),
        sa.CheckConstraint(
            "difference_paise = actual_amount_paise - expected_amount_paise",
            name="reconciliation_item_difference_matches",
        ),
        sa.CheckConstraint("absolute_difference_paise >= 0", name="reconciliation_item_absolute_nonnegative"),
        sa.CheckConstraint("matched_amount_paise >= 0", name="reconciliation_item_matched_nonnegative"),
        sa.CheckConstraint("unmatched_amount_paise >= 0", name="reconciliation_item_unmatched_nonnegative"),
        sa.CheckConstraint(
            "reconciliation_status IN (" + ", ".join(f"'{status}'" for status in RECONCILIATION_STATUSES) + ")",
            name="reconciliation_item_status_valid",
        ),
        sa.CheckConstraint(
            "review_status IN (" + ", ".join(f"'{status}'" for status in REVIEW_STATUSES) + ")",
            name="reconciliation_item_review_status_valid",
        ),
        sa.CheckConstraint(
            "evidence_status IN (" + ", ".join(f"'{status}'" for status in EVIDENCE_STATUSES) + ")",
            name="reconciliation_item_evidence_status_valid",
        ),
        sa.CheckConstraint(
            "matching_method IN (" + ", ".join(f"'{method}'" for method in MATCHING_METHODS) + ")",
            name="reconciliation_item_matching_method_valid",
        ),
        sa.Index("ix_reconciliation_items_run", "reconciliation_run_id", "id"),
        sa.Index("ix_reconciliation_items_merchant_status", "merchant_id", "reconciliation_status"),
        sa.Index("ix_reconciliation_items_merchant_category", "merchant_id", "discrepancy_category"),
        sa.Index("ix_reconciliation_items_merchant_entity", "merchant_id", "entity_type", "entity_id"),
        sa.Index("ix_reconciliation_items_merchant_evaluated", "merchant_id", "evaluated_at"),
    )


class ReconciliationEvidence(Base):
    __tablename__ = "reconciliation_evidence"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_item_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    evidence_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    source_entity_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    source_entity_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    source_field: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    recorded_value: Mapped[Any] = mapped_column(JSONB, nullable=False, default=dict)
    amount_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR")
    period_start: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    calculation_reference: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    source_record_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    evidence_created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    source_navigation_path: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    classification: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    calculation_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_evidence_item_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_evidence_id_merchant"),
        sa.UniqueConstraint("merchant_id", "evidence_id", name="uq_reconciliation_evidence_reference"),
        sa.CheckConstraint(
            "classification IN (" + ", ".join(f"'{item}'" for item in EVIDENCE_CLASSIFICATIONS) + ")",
            name="reconciliation_evidence_classification_valid",
        ),
        sa.Index("ix_reconciliation_evidence_item", "reconciliation_item_id", "id"),
        sa.Index("ix_reconciliation_evidence_merchant_source", "merchant_id", "source_entity_type", "source_entity_id"),
    )


class ReconciliationCalculationTrace(Base):
    __tablename__ = "reconciliation_calculation_traces"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_item_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    calculation_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    calculation_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    formula_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    intermediate_totals: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    operations: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    final_result_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    missing_inputs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    rounding_rules: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    executed_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_calculation_item_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_calculation_id_merchant"),
        sa.UniqueConstraint("merchant_id", "calculation_id", name="uq_reconciliation_calculation_reference"),
        sa.UniqueConstraint("merchant_id", "reconciliation_item_id", name="uq_reconciliation_calculation_item"),
        sa.Index("ix_reconciliation_calculation_merchant", "merchant_id", "executed_at"),
    )


class ReconciliationReviewEvent(Base):
    __tablename__ = "reconciliation_review_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_item_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    actor_label: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    previous_review_status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    new_review_status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_review_item_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_review_id_merchant"),
        sa.CheckConstraint(
            "new_review_status IN (" + ", ".join(f"'{status}'" for status in REVIEW_STATUSES) + ")",
            name="reconciliation_review_status_valid",
        ),
        sa.Index("ix_reconciliation_review_item", "reconciliation_item_id", "created_at"),
        sa.Index("ix_reconciliation_review_merchant_created", "merchant_id", "created_at"),
    )


class ReconciliationSnapshot(Base):
    __tablename__ = "reconciliation_snapshots"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_run_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    scope: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="summary")
    idempotency_key: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_run_id", "merchant_id"],
            ["reconciliation_runs.id", "reconciliation_runs.merchant_id"],
            name="fk_reconciliation_snapshot_run_merchant",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_snapshot_id_merchant"),
        sa.UniqueConstraint("merchant_id", "idempotency_key", name="uq_reconciliation_snapshot_idempotency"),
        sa.CheckConstraint(
            "scope IN ('summary', 'discrepancies', 'evidence', 'payout_analysis', 'execution')",
            name="reconciliation_snapshot_scope_valid",
        ),
        sa.Index("ix_reconciliation_snapshot_merchant_scope", "merchant_id", "scope", "created_at"),
    )


class ReconciliationMatchingCandidate(Base):
    __tablename__ = "reconciliation_matching_candidates"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reconciliation_item_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    candidate_entity_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    candidate_entity_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    candidate_reference: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    relationship: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    amount_paise: Mapped[int | None] = mapped_column(sa.BigInteger, nullable=True)
    matching_method: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    matching_rule_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    evidence_path: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["reconciliation_item_id", "merchant_id"],
            ["reconciliation_items.id", "reconciliation_items.merchant_id"],
            name="fk_reconciliation_candidate_item_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_reconciliation_candidate_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "reconciliation_item_id",
            "candidate_entity_type",
            "candidate_entity_id",
            name="uq_reconciliation_candidate_entity",
        ),
        sa.CheckConstraint(
            "matching_method IN (" + ", ".join(f"'{method}'" for method in MATCHING_METHODS) + ")",
            name="reconciliation_candidate_method_valid",
        ),
        sa.Index("ix_reconciliation_candidate_item", "reconciliation_item_id", "id"),
        sa.Index("ix_reconciliation_candidate_merchant", "merchant_id", "candidate_entity_id"),
    )
