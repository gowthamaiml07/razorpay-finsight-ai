"""phase18_document_intelligence

Revision ID: c18d1e2f3a4b
Revises: b17c1d2e3f4a
Create Date: 2026-11-29 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c18d1e2f3a4b"
down_revision: str | Sequence[str] | None = "b17c1d2e3f4a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB

DOCUMENT_COLUMNS = (
    ("normalized_type", sa.String(length=60)),
    ("classification_source", sa.String(length=40)),
    ("classification_confidence", sa.String(length=20)),
    ("failure_code", sa.String(length=80)),
    ("failure_message", sa.Text()),
    ("reviewed_by", sa.String(length=120)),
    ("duplicate_of_id", sa.String(length=36)),
    ("uploaded_by", sa.String(length=120)),
    ("storage_key", sa.String(length=600)),
    ("ocr_engine", sa.String(length=60)),
    ("text_extraction_method", sa.String(length=60)),
    ("text_quality", sa.String(length=20)),
    ("extraction_version", sa.String(length=60)),
    ("classification_version", sa.String(length=60)),
    ("matching_version", sa.String(length=60)),
    ("assistant_context_version", sa.String(length=60)),
)


def upgrade() -> None:
    for name, column_type in DOCUMENT_COLUMNS:
        op.add_column("documents", sa.Column(name, column_type, nullable=True))

    for name, default in (
        ("processing_stage", "uploaded"),
        ("review_status", "unreviewed"),
        ("source_channel", "manual_upload"),
        ("currency", "INR"),
    ):
        op.add_column(
            "documents",
            sa.Column(
                name,
                sa.String(length=40 if name == "processing_stage" else (30 if name == "review_status" else (30 if name == "source_channel" else 3))),
                server_default=sa.text(f"'{default}'"),
                nullable=False,
            ),
        )

    for name in ("attempt_count", "page_count", "version"):
        op.add_column(
            "documents",
            sa.Column(name, sa.Integer(), server_default=sa.text("0" if name != "version" else "1"), nullable=False),
        )

    op.add_column("documents", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("documents", sa.Column("review_notes", sa.Text(), nullable=True))
    op.add_column("documents", sa.Column("period_start", sa.Date(), nullable=True))
    op.add_column("documents", sa.Column("period_end", sa.Date(), nullable=True))

    op.create_check_constraint(
        op.f("ck_documents_phase18_attempts"),
        "documents",
        "attempt_count >= 0",
    )
    op.create_check_constraint(
        op.f("ck_documents_phase18_pages"),
        "documents",
        "page_count >= 0",
    )
    op.create_check_constraint(
        op.f("ck_documents_phase18_review_status"),
        "documents",
        "review_status IN ('unreviewed', 'in_review', 'accepted', 'rejected', 'resolved')",
    )
    op.create_index("ix_documents_phase18_review", "documents", ["merchant_id", "review_status"])
    op.create_index("ix_documents_phase18_normalized_type", "documents", ["merchant_id", "normalized_type"])

    op.create_table(
        "document_extractions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("extraction_version", sa.String(length=60), nullable=False),
        sa.Column("classifier_version", sa.String(length=60), nullable=False),
        sa.Column("matching_version", sa.String(length=60), nullable=False),
        sa.Column("classification", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("extraction", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("pages", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("blocks", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("tables", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("fields", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("validations", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("matches", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("evidence", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("chunks", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("citations", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("timeline", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("assistant_context", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_extractions_document_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_extractions_id_merchant"),
        sa.UniqueConstraint("merchant_id", "document_id", name="uq_document_extractions_document"),
    )
    op.create_index("ix_document_extractions_merchant", "document_extractions", ["merchant_id"])
    op.create_index("ix_document_extractions_merchant_updated", "document_extractions", ["merchant_id", "updated_at"])

    op.create_table(
        "document_processing_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("stage", sa.String(length=40), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("priority", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("trigger", sa.String(length=30), server_default=sa.text("'upload'"), nullable=False),
        sa.Column("requested_by", sa.String(length=120), nullable=True),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("payload", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("queued_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_processing_jobs_document_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_processing_jobs_id_merchant"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_document_job_attempts_nonnegative"),
        sa.CheckConstraint("max_attempts > 0", name="ck_document_job_max_attempts_positive"),
    )
    op.create_index("ix_document_processing_jobs_merchant", "document_processing_jobs", ["merchant_id"])
    op.create_index("ix_document_jobs_merchant_status", "document_processing_jobs", ["merchant_id", "status"])
    op.create_index("ix_document_jobs_document", "document_processing_jobs", ["document_id", "queued_at"])

    op.create_table(
        "document_review_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("from_status", sa.String(length=30), nullable=True),
        sa.Column("to_status", sa.String(length=30), nullable=True),
        sa.Column("actor_label", sa.String(length=120), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("payload", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_review_events_document_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_review_events_id_merchant"),
    )
    op.create_index("ix_document_review_events_merchant", "document_review_events", ["merchant_id"])
    op.create_index("ix_document_review_events_document", "document_review_events", ["document_id", "created_at"])

    op.create_table(
        "document_audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("actor_label", sa.String(length=120), nullable=True),
        sa.Column("payload", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_audit_events_document_merchant",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_audit_events_id_merchant"),
    )
    op.create_index("ix_document_audit_events_merchant", "document_audit_events", ["merchant_id"])
    op.create_index("ix_document_audit_events_document", "document_audit_events", ["document_id", "occurred_at"])
    op.create_index("ix_document_audit_events_merchant_type", "document_audit_events", ["merchant_id", "event_type"])


def downgrade() -> None:
    op.drop_table("document_audit_events")
    op.drop_table("document_review_events")
    op.drop_table("document_processing_jobs")
    op.drop_table("document_extractions")

    op.drop_index("ix_documents_phase18_normalized_type", table_name="documents")
    op.drop_index("ix_documents_phase18_review", table_name="documents")
    op.drop_constraint(op.f("ck_documents_phase18_review_status"), "documents", type_="check")
    op.drop_constraint(op.f("ck_documents_phase18_pages"), "documents", type_="check")
    op.drop_constraint(op.f("ck_documents_phase18_attempts"), "documents", type_="check")

    for name in ("period_end", "period_start", "review_notes", "reviewed_at"):
        op.drop_column("documents", name)
    for name in ("attempt_count", "page_count", "version"):
        op.drop_column("documents", name)
    for name, _, _ in (
        ("processing_stage", None, None),
        ("review_status", None, None),
        ("source_channel", None, None),
        ("currency", None, None),
    ):
        op.drop_column("documents", name)
    for name, _ in DOCUMENT_COLUMNS:
        op.drop_column("documents", name)
