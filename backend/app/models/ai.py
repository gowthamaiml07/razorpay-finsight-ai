from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ConversationRole, VerificationStatus
from app.db.base import Base
from app.models.common import TimestampMixin, sa_enum


class AIConversation(TimestampMixin, Base):
    __tablename__ = "ai_conversations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    pinned: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.false(), nullable=False)
    archived: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.false(), nullable=False)
    context: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    preferences: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    data_cutoff: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)

    messages: Mapped[list["AIMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["user_id", "merchant_id"],
            ["users.id", "users.merchant_id"],
            name="fk_ai_conversations_user_merchant",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_conversations_id_merchant"),
        sa.Index("ix_ai_conversations_merchant_updated", "merchant_id", "updated_at"),
        sa.Index("ix_ai_conversations_merchant_active", "merchant_id", "archived", "last_message_at"),
        sa.Index("ix_ai_conversations_merchant_pin", "merchant_id", "pinned", "last_message_at"),
    )


class AIMessage(Base):
    __tablename__ = "ai_messages"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    role: Mapped[ConversationRole] = mapped_column(
        sa_enum(ConversationRole, "conversation_role"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, "verification_status"),
        nullable=False,
        default=VerificationStatus.UNVERIFIED,
    )
    status: Mapped[str] = mapped_column(sa.String(30), server_default=sa.text("'completed'"), nullable=False)
    structured_response: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    evidence_refs: Mapped[list[object]] = mapped_column(postgresql.JSONB, nullable=False, default=list)
    retrieval_request_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    financial_period: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    data_cutoff: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    model_id: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    usage: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    latency: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    response_version: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    parent_message_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    client_request_id: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    saved: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.false(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")
    citations: Mapped[list["AICitation"]] = relationship(back_populates="message", cascade="all, delete-orphan")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["conversation_id", "merchant_id"],
            ["ai_conversations.id", "ai_conversations.merchant_id"],
            name="fk_ai_messages_conversation_merchant",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_messages_id_merchant"),
        sa.Index("ix_ai_messages_conversation", "conversation_id", "created_at"),
        sa.Index("ix_ai_messages_client_request", "merchant_id", "client_request_id"),
        sa.Index("ix_ai_messages_retrieval_request", "merchant_id", "retrieval_request_id"),
    )


class AICitation(Base):
    __tablename__ = "ai_citations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=True)
    document_chunk_id: Mapped[str] = mapped_column(sa.String(36), nullable=True)
    page_number: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    source_reference: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    citation_metadata: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    message: Mapped[AIMessage] = relationship(back_populates="citations")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["message_id", "merchant_id"],
            ["ai_messages.id", "ai_messages.merchant_id"],
            name="fk_ai_citations_message_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_ai_citations_document_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["document_chunk_id", "merchant_id"],
            ["document_chunks.id", "document_chunks.merchant_id"],
            name="fk_ai_citations_chunk_merchant",
        ),
        sa.Index("ix_ai_citations_message", "message_id", "created_at"),
    )


class AIConfiguration(TimestampMixin, Base):
    __tablename__ = "ai_configurations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    enabled: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.true(), nullable=False)
    model_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    temperature: Mapped[float] = mapped_column(sa.Float, server_default=sa.text("0.1"), nullable=False)
    max_output_tokens: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("2048"), nullable=False)
    evidence_limit: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("8"), nullable=False)
    tools_enabled: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.true(), nullable=False)
    document_analysis_enabled: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.true(), nullable=False)
    streaming_enabled: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.true(), nullable=False)
    prompt_version: Mapped[str] = mapped_column(sa.String(40), server_default=sa.text("'phase19-v1'"), nullable=False)
    updated_by: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)


class AIRequest(Base):
    __tablename__ = "ai_requests"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    model_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    input_chars: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    output_chars: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    input_tokens: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    output_tokens: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    total_tokens: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    duration_ms: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    tool_calls: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    retries: Mapped[int] = mapped_column(sa.Integer, server_default=sa.text("0"), nullable=False)
    provider_request_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    error_category: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    request_fingerprint: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_requests_id_merchant"),
        sa.Index("ix_ai_requests_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_ai_requests_merchant_status", "merchant_id", "status"),
    )


class AIUsageEvent(Base):
    __tablename__ = "ai_usage_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    request_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    model_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    input_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    total_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    estimated_cost_usd: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    cost_source: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_usage_events_id_merchant"),
        sa.UniqueConstraint("request_id", "merchant_id", name="uq_ai_usage_events_request_merchant"),
        sa.Index("ix_ai_usage_merchant_created", "merchant_id", "created_at"),
    )


class AIToolExecution(Base):
    __tablename__ = "ai_tool_executions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    tool_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    arguments_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    duration_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    result_size: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    evidence_refs: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    error_code: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_tool_executions_id_merchant"),
        sa.Index("ix_ai_tool_executions_request", "request_id", "created_at"),
    )


class AIDocumentCandidate(Base):
    __tablename__ = "ai_document_candidates"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("documents.id", ondelete="RESTRICT"),
        nullable=False,
    )
    request_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    field_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    candidate_value: Mapped[str] = mapped_column(sa.Text, nullable=False)
    original_ocr: Mapped[str] = mapped_column(sa.Text, nullable=False)
    confidence: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    page_number: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    source_reference: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    model_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    validation_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    review_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_document_candidates_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_ai_document_candidates_document_merchant",
        ),
        sa.Index("ix_ai_document_candidates_merchant_document", "merchant_id", "document_id"),
    )


class AIConfigurationAudit(Base):
    __tablename__ = "ai_configuration_audits"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    action: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    previous_state: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    new_state: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_ai_configuration_audits_id_merchant"),
        sa.Index("ix_ai_configuration_audits_merchant_created", "merchant_id", "created_at"),
    )


class AssistantMessageFeedback(Base):
    __tablename__ = "assistant_message_feedback"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    helpful: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_feedback_id_merchant"),
        sa.UniqueConstraint("message_id", "merchant_id", "user_id", name="uq_assistant_feedback_message_user"),
        sa.ForeignKeyConstraint(
            ["message_id", "merchant_id"],
            ["ai_messages.id", "ai_messages.merchant_id"],
            name="fk_assistant_feedback_message_merchant",
        ),
        sa.Index("ix_assistant_feedback_merchant_message", "merchant_id", "message_id"),
    )


class AssistantSavedResponse(Base):
    __tablename__ = "assistant_saved_responses"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_saved_id_merchant"),
        sa.UniqueConstraint("message_id", "merchant_id", "user_id", name="uq_assistant_saved_message_user"),
        sa.ForeignKeyConstraint(
            ["message_id", "merchant_id"],
            ["ai_messages.id", "ai_messages.merchant_id"],
            name="fk_assistant_saved_message_merchant",
        ),
        sa.Index("ix_assistant_saved_merchant_user", "merchant_id", "user_id"),
    )


class AssistantResponseVersion(Base):
    __tablename__ = "assistant_response_versions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    response: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_versions_id_merchant"),
        sa.UniqueConstraint("message_id", "version", name="uq_assistant_versions_message_version"),
        sa.ForeignKeyConstraint(
            ["message_id", "merchant_id"],
            ["ai_messages.id", "ai_messages.merchant_id"],
            name="fk_assistant_versions_message_merchant",
        ),
        sa.Index("ix_assistant_versions_message", "message_id", "version"),
    )


class AssistantAuditEvent(Base):
    __tablename__ = "assistant_audit_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    message_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    action: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(postgresql.JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_audit_id_merchant"),
        sa.ForeignKeyConstraint(
            ["conversation_id", "merchant_id"],
            ["ai_conversations.id", "ai_conversations.merchant_id"],
            name="fk_assistant_audit_conversation_merchant",
        ),
        sa.Index("ix_assistant_audit_merchant_created", "merchant_id", "created_at"),
    )
