"""phase19_gemini_intelligence

Revision ID: d19a1b2c3d4e
Revises: c18d1e2f3a4b
Create Date: 2026-11-29 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d19a1b2c3d4e"
down_revision: str | Sequence[str] | None = "c18d1e2f3a4b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB


def upgrade() -> None:
    op.create_table(
        "ai_configurations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("temperature", sa.Float(), server_default=sa.text("0.1"), nullable=False),
        sa.Column("max_output_tokens", sa.Integer(), server_default=sa.text("2048"), nullable=False),
        sa.Column("evidence_limit", sa.Integer(), server_default=sa.text("8"), nullable=False),
        sa.Column("tools_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("document_analysis_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("streaming_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), server_default=sa.text("'phase19-v1'"), nullable=False),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("merchant_id", name="uq_ai_configurations_merchant"),
    )
    op.create_index("ix_ai_configurations_merchant_id", "ai_configurations", ["merchant_id"])

    op.create_table(
        "ai_requests",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("input_chars", sa.Integer(), nullable=False),
        sa.Column("output_chars", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("tool_calls", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("retries", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("provider_request_id", sa.String(length=120), nullable=True),
        sa.Column("error_category", sa.String(length=60), nullable=True),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_requests_id_merchant"),
    )
    op.create_index("ix_ai_requests_merchant_id", "ai_requests", ["merchant_id"])
    op.create_index("ix_ai_requests_user_id", "ai_requests", ["user_id"])
    op.create_index("ix_ai_requests_merchant_created", "ai_requests", ["merchant_id", "created_at"])
    op.create_index("ix_ai_requests_merchant_status", "ai_requests", ["merchant_id", "status"])

    op.create_table(
        "ai_usage_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=True),
        sa.Column("cost_source", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_usage_events_id_merchant"),
        sa.UniqueConstraint("request_id", "merchant_id", name="uq_ai_usage_events_request_merchant"),
    )
    op.create_index("ix_ai_usage_events_merchant_id", "ai_usage_events", ["merchant_id"])
    op.create_index("ix_ai_usage_merchant_created", "ai_usage_events", ["merchant_id", "created_at"])

    op.create_table(
        "ai_tool_executions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("tool_name", sa.String(length=80), nullable=False),
        sa.Column("arguments_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("result_size", sa.Integer(), nullable=False),
        sa.Column("evidence_refs", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_tool_executions_id_merchant"),
    )
    op.create_index("ix_ai_tool_executions_merchant_id", "ai_tool_executions", ["merchant_id"])
    op.create_index("ix_ai_tool_executions_request", "ai_tool_executions", ["request_id", "created_at"])

    op.create_table(
        "ai_document_candidates",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("candidate_value", sa.Text(), nullable=False),
        sa.Column("original_ocr", sa.Text(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("source_reference", sa.String(length=300), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("validation_status", sa.String(length=30), nullable=False),
        sa.Column("review_status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_document_candidates_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_ai_document_candidates_document_merchant",
        ),
    )
    op.create_index("ix_ai_document_candidates_merchant_id", "ai_document_candidates", ["merchant_id"])
    op.create_index("ix_ai_document_candidates_merchant_document", "ai_document_candidates", ["merchant_id", "document_id"])

    op.create_table(
        "ai_configuration_audits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("previous_state", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("new_state", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_configuration_audits_id_merchant"),
    )
    op.create_index("ix_ai_configuration_audits_merchant_id", "ai_configuration_audits", ["merchant_id"])
    op.create_index("ix_ai_configuration_audits_merchant_created", "ai_configuration_audits", ["merchant_id", "created_at"])


def downgrade() -> None:
    op.drop_table("ai_configuration_audits")
    op.drop_table("ai_document_candidates")
    op.drop_table("ai_tool_executions")
    op.drop_table("ai_usage_events")
    op.drop_table("ai_requests")
    op.drop_table("ai_configurations")
