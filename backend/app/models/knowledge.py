from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import CreatedAtMixin, TimestampMixin, new_id


class KnowledgeSource(TimestampMixin, Base):
    __tablename__ = "knowledge_sources"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    source_ref: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    document_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    title: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    source_version: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="1", server_default="1")
    period_start: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR", server_default="INR")
    content_checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="unverified", server_default="unverified"
    )
    index_status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="pending", server_default="pending"
    )
    availability: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="active", server_default="active"
    )
    chunk_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    embedding_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    last_indexed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    source_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_sources_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "source_type",
            "source_ref",
            "source_version",
            name="uq_knowledge_sources_identity",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_knowledge_sources_document_merchant",
        ),
        sa.Index("ix_knowledge_sources_merchant_type", "merchant_id", "source_type"),
        sa.Index("ix_knowledge_sources_merchant_status", "merchant_id", "index_status"),
        sa.Index("ix_knowledge_sources_merchant_period", "merchant_id", "period_start", "period_end"),
    )


class KnowledgeChunk(TimestampMixin, Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    chunk_index: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    content_checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    source_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    financial_refs: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")
    period_start: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR", server_default="INR")
    verification_status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="unverified", server_default="unverified"
    )
    source_authority: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="document_recorded", server_default="document_recorded"
    )
    untrusted: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True, server_default=sa.true())
    chunk_size: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    embedding_status: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="pending", server_default="pending"
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_chunks_id_merchant"),
        sa.UniqueConstraint("merchant_id", "source_id", "chunk_index", name="uq_knowledge_chunks_location"),
        sa.ForeignKeyConstraint(
            ["source_id", "merchant_id"],
            ["knowledge_sources.id", "knowledge_sources.merchant_id"],
            name="fk_knowledge_chunks_source_merchant",
        ),
        sa.CheckConstraint("chunk_index >= 0", name="ck_knowledge_chunks_index_nonnegative"),
        sa.Index("ix_knowledge_chunks_source", "source_id", "chunk_index"),
        sa.Index("ix_knowledge_chunks_merchant_verification", "merchant_id", "verification_status"),
        sa.Index("ix_knowledge_chunks_merchant_period", "merchant_id", "period_start", "period_end"),
    )


class KnowledgeEmbedding(TimestampMixin, Base):
    __tablename__ = "knowledge_embeddings"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    chunk_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    embedding_model: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    embedding_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    dimension: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    vector: Mapped[list] = mapped_column(JSONB, nullable=False)
    content_checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="completed", server_default="completed")
    failure_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    input_chars: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    estimated_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    provider_usage_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    latency_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_embeddings_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "chunk_id",
            "embedding_model",
            "embedding_version",
            "content_checksum",
            name="uq_knowledge_embeddings_identity",
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id", "merchant_id"],
            ["knowledge_chunks.id", "knowledge_chunks.merchant_id"],
            name="fk_knowledge_embeddings_chunk_merchant",
        ),
        sa.CheckConstraint("dimension > 0", name="ck_knowledge_embeddings_dimension_positive"),
        sa.Index("ix_knowledge_embeddings_chunk", "chunk_id"),
        sa.Index("ix_knowledge_embeddings_merchant_model", "merchant_id", "embedding_model", "dimension"),
    )


class KnowledgeIndexJob(TimestampMixin, Base):
    __tablename__ = "knowledge_index_jobs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="queued", server_default="queued")
    stage: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="queued", server_default="queued")
    action: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="index", server_default="index")
    progress_current: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    progress_total: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    attempt_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=3, server_default="3")
    requested_by: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False, server_default=sa.false())
    failure_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_knowledge_index_jobs_id_merchant"),
        sa.ForeignKeyConstraint(
            ["source_id", "merchant_id"],
            ["knowledge_sources.id", "knowledge_sources.merchant_id"],
            name="fk_knowledge_index_jobs_source_merchant",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_knowledge_jobs_attempts_nonnegative"),
        sa.Index("ix_knowledge_jobs_merchant_status", "merchant_id", "status"),
        sa.Index("ix_knowledge_jobs_source", "source_id", "created_at"),
    )


class RAGRetrievalRequest(CreatedAtMixin, Base):
    __tablename__ = "rag_retrieval_requests"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    normalized_query: Mapped[str] = mapped_column(sa.Text, nullable=False)
    intent: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    strategy: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    filters: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="completed", server_default="completed")
    candidate_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    exact_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    keyword_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    vector_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    selected_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    duplicate_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    context_chars: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    retrieval_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    trace: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_requests_id_merchant"),
        sa.Index("ix_rag_requests_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_rag_requests_merchant_strategy", "merchant_id", "strategy"),
    )


class RAGRetrievalResult(CreatedAtMixin, Base):
    __tablename__ = "rag_retrieval_results"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    chunk_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    exact_ref: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    rank: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    score: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0, server_default="0")
    signals: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    included: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True, server_default=sa.true())
    reason: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_results_id_merchant"),
        sa.ForeignKeyConstraint(
            ["request_id", "merchant_id"],
            ["rag_retrieval_requests.id", "rag_retrieval_requests.merchant_id"],
            name="fk_rag_results_request_merchant",
        ),
        sa.Index("ix_rag_results_request", "request_id", "rank"),
    )


class RAGAnswer(CreatedAtMixin, Base):
    __tablename__ = "rag_answers"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    provider_model: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    prompt_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    answer: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    validation: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    context_chars: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    generation_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    token_usage: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_answers_id_merchant"),
        sa.UniqueConstraint("request_id", "merchant_id", name="uq_rag_answers_request_merchant"),
        sa.ForeignKeyConstraint(
            ["request_id", "merchant_id"],
            ["rag_retrieval_requests.id", "rag_retrieval_requests.merchant_id"],
            name="fk_rag_answers_request_merchant",
        ),
    )


class RAGEvaluationRun(CreatedAtMixin, Base):
    __tablename__ = "rag_evaluation_runs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="queued", server_default="queued")
    strategy: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="hybrid", server_default="hybrid")
    provider_mode: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="mock", server_default="mock")
    question_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    dataset_checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    requested_by: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_evaluation_runs_id_merchant"),
        sa.Index("ix_rag_evaluation_runs_merchant_created", "merchant_id", "created_at"),
    )


class RAGEvaluationCase(CreatedAtMixin, Base):
    __tablename__ = "rag_evaluation_cases"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=new_id)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    category: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    expected: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    actual: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    passed: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False, server_default=sa.false())

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_rag_evaluation_cases_id_merchant"),
        sa.ForeignKeyConstraint(
            ["run_id", "merchant_id"],
            ["rag_evaluation_runs.id", "rag_evaluation_runs.merchant_id"],
            name="fk_rag_evaluation_cases_run_merchant",
        ),
        sa.Index("ix_rag_evaluation_cases_run", "run_id"),
    )
