"""phase20_rag_knowledge_index

Revision ID: e20a1b2c3d4e
Revises: d19a1b2c3d4e
Create Date: 2026-11-29 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e20a1b2c3d4e"
down_revision: str | Sequence[str] | None = "d19a1b2c3d4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB
EMPTY_DICT = sa.text("'{}'::jsonb")
EMPTY_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_ref", sa.String(length=120), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("source_version", sa.String(length=40), server_default=sa.text("'1'"), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'INR'"), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default=sa.text("'unverified'"), nullable=False),
        sa.Column("index_status", sa.String(length=30), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("availability", sa.String(length=30), server_default=sa.text("'active'"), nullable=False),
        sa.Column("chunk_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("embedding_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("source_metadata", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_sources_id_merchant"),
        sa.UniqueConstraint("merchant_id", "source_type", "source_ref", "source_version", name="uq_knowledge_sources_identity"),
        sa.ForeignKeyConstraint(["document_id", "merchant_id"], ["documents.id", "documents.merchant_id"], name="fk_knowledge_sources_document_merchant"),
    )
    op.create_index("ix_knowledge_sources_merchant_id", "knowledge_sources", ["merchant_id"])
    op.create_index("ix_knowledge_sources_merchant_type", "knowledge_sources", ["merchant_id", "source_type"])
    op.create_index("ix_knowledge_sources_merchant_status", "knowledge_sources", ["merchant_id", "index_status"])
    op.create_index("ix_knowledge_sources_merchant_period", "knowledge_sources", ["merchant_id", "period_start", "period_end"])

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("source_metadata", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("financial_refs", JSONB(), server_default=EMPTY_LIST, nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'INR'"), nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default=sa.text("'unverified'"), nullable=False),
        sa.Column("source_authority", sa.String(length=30), server_default=sa.text("'document_recorded'"), nullable=False),
        sa.Column("untrusted", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("chunk_size", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("embedding_status", sa.String(length=30), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_chunks_id_merchant"),
        sa.UniqueConstraint("merchant_id", "source_id", "chunk_index", name="uq_knowledge_chunks_location"),
        sa.CheckConstraint("chunk_index >= 0", name="ck_knowledge_chunks_index_nonnegative"),
        sa.ForeignKeyConstraint(["source_id", "merchant_id"], ["knowledge_sources.id", "knowledge_sources.merchant_id"], name="fk_knowledge_chunks_source_merchant"),
    )
    op.create_index("ix_knowledge_chunks_merchant_id", "knowledge_chunks", ["merchant_id"])
    op.create_index("ix_knowledge_chunks_source", "knowledge_chunks", ["source_id", "chunk_index"])
    op.create_index("ix_knowledge_chunks_merchant_verification", "knowledge_chunks", ["merchant_id", "verification_status"])
    op.create_index("ix_knowledge_chunks_merchant_period", "knowledge_chunks", ["merchant_id", "period_start", "period_end"])
    op.execute("CREATE INDEX ix_knowledge_chunks_fts ON knowledge_chunks USING gin (to_tsvector('english', content))")

    op.create_table(
        "knowledge_embeddings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("chunk_id", sa.String(length=36), nullable=False),
        sa.Column("embedding_model", sa.String(length=80), nullable=False),
        sa.Column("embedding_version", sa.String(length=40), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("vector", JSONB(), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'completed'"), nullable=False),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("input_chars", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("estimated_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("provider_usage_metadata", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("latency_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_embeddings_id_merchant"),
        sa.UniqueConstraint("merchant_id", "chunk_id", "embedding_model", "embedding_version", "content_checksum", name="uq_knowledge_embeddings_identity"),
        sa.CheckConstraint("dimension > 0", name="ck_knowledge_embeddings_dimension_positive"),
        sa.ForeignKeyConstraint(["chunk_id", "merchant_id"], ["knowledge_chunks.id", "knowledge_chunks.merchant_id"], name="fk_knowledge_embeddings_chunk_merchant"),
    )
    op.create_index("ix_knowledge_embeddings_merchant_id", "knowledge_embeddings", ["merchant_id"])
    op.create_index("ix_knowledge_embeddings_chunk", "knowledge_embeddings", ["chunk_id"])
    op.create_index("ix_knowledge_embeddings_merchant_model", "knowledge_embeddings", ["merchant_id", "embedding_model", "dimension"])

    op.create_table(
        "knowledge_index_jobs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("stage", sa.String(length=40), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("action", sa.String(length=30), server_default=sa.text("'index'"), nullable=False),
        sa.Column("progress_current", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("progress_total", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("requested_by", sa.String(length=120), nullable=True),
        sa.Column("cancel_requested", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("payload", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_index_jobs_id_merchant"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_knowledge_jobs_attempts_nonnegative"),
        sa.ForeignKeyConstraint(["source_id", "merchant_id"], ["knowledge_sources.id", "knowledge_sources.merchant_id"], name="fk_knowledge_index_jobs_source_merchant"),
    )
    op.create_index("ix_knowledge_index_jobs_merchant_id", "knowledge_index_jobs", ["merchant_id"])
    op.create_index("ix_knowledge_jobs_merchant_status", "knowledge_index_jobs", ["merchant_id", "status"])
    op.create_index("ix_knowledge_jobs_source", "knowledge_index_jobs", ["source_id", "created_at"])

    op.create_table(
        "rag_retrieval_requests",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("normalized_query", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(length=60), nullable=False),
        sa.Column("strategy", sa.String(length=40), nullable=False),
        sa.Column("filters", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'completed'"), nullable=False),
        sa.Column("candidate_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("exact_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("keyword_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("vector_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("selected_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("context_chars", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("retrieval_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("trace", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_requests_id_merchant"),
    )
    op.create_index("ix_rag_retrieval_requests_merchant_id", "rag_retrieval_requests", ["merchant_id"])
    op.create_index("ix_rag_requests_merchant_created", "rag_retrieval_requests", ["merchant_id", "created_at"])
    op.create_index("ix_rag_requests_merchant_strategy", "rag_retrieval_requests", ["merchant_id", "strategy"])

    op.create_table(
        "rag_retrieval_results",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("chunk_id", sa.String(length=36), nullable=True),
        sa.Column("exact_ref", sa.String(length=120), nullable=True),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("signals", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("included", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("reason", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_results_id_merchant"),
        sa.ForeignKeyConstraint(["request_id", "merchant_id"], ["rag_retrieval_requests.id", "rag_retrieval_requests.merchant_id"], name="fk_rag_results_request_merchant"),
    )
    op.create_index("ix_rag_retrieval_results_merchant_id", "rag_retrieval_results", ["merchant_id"])
    op.create_index("ix_rag_results_request", "rag_retrieval_results", ["request_id", "rank"])

    op.create_table(
        "rag_answers",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("provider_model", sa.String(length=80), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("answer", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("validation", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("context_chars", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("generation_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("token_usage", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_answers_id_merchant"),
        sa.UniqueConstraint("request_id", "merchant_id", name="uq_rag_answers_request_merchant"),
        sa.ForeignKeyConstraint(["request_id", "merchant_id"], ["rag_retrieval_requests.id", "rag_retrieval_requests.merchant_id"], name="fk_rag_answers_request_merchant"),
    )
    op.create_index("ix_rag_answers_merchant_id", "rag_answers", ["merchant_id"])

    op.create_table(
        "rag_evaluation_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("strategy", sa.String(length=40), server_default=sa.text("'hybrid'"), nullable=False),
        sa.Column("provider_mode", sa.String(length=30), server_default=sa.text("'mock'"), nullable=False),
        sa.Column("question_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("metrics", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("dataset_checksum", sa.String(length=64), nullable=False),
        sa.Column("requested_by", sa.String(length=120), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_evaluation_runs_id_merchant"),
    )
    op.create_index("ix_rag_evaluation_runs_merchant_id", "rag_evaluation_runs", ["merchant_id"])
    op.create_index("ix_rag_evaluation_runs_merchant_created", "rag_evaluation_runs", ["merchant_id", "created_at"])

    op.create_table(
        "rag_evaluation_cases",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("expected", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("actual", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("metrics", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("passed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_evaluation_cases_id_merchant"),
        sa.ForeignKeyConstraint(["run_id", "merchant_id"], ["rag_evaluation_runs.id", "rag_evaluation_runs.merchant_id"], name="fk_rag_evaluation_cases_run_merchant"),
    )
    op.create_index("ix_rag_evaluation_cases_merchant_id", "rag_evaluation_cases", ["merchant_id"])
    op.create_index("ix_rag_evaluation_cases_run", "rag_evaluation_cases", ["run_id"])


def downgrade() -> None:
    op.drop_table("rag_evaluation_cases")
    op.drop_table("rag_evaluation_runs")
    op.drop_table("rag_answers")
    op.drop_table("rag_retrieval_results")
    op.drop_table("rag_retrieval_requests")
    op.drop_table("knowledge_index_jobs")
    op.drop_table("knowledge_embeddings")
    op.execute("DROP INDEX IF EXISTS ix_knowledge_chunks_fts")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_sources")
