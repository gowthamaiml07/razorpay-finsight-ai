from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DocumentProcessingStatus, DocumentType
from app.db.base import Base
from app.models.common import sa_enum


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[DocumentType] = mapped_column(
        sa_enum(DocumentType, "document_type"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    storage_path: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    processing_status: Mapped[DocumentProcessingStatus] = mapped_column(
        sa_enum(DocumentProcessingStatus, "document_processing_status"),
        nullable=False,
        default=DocumentProcessingStatus.UPLOADED,
    )
    uploaded_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    normalized_type: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    classification_source: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    classification_confidence: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    processing_stage: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="uploaded", server_default="uploaded")
    attempt_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    failure_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    review_status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="unreviewed", server_default="unreviewed")
    reviewed_by: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    duplicate_of_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    source_channel: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="manual_upload", server_default="manual_upload")
    storage_key: Mapped[str | None] = mapped_column(sa.String(600), nullable=True)
    period_start: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR", server_default="INR")
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1, server_default="1")
    ocr_engine: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    text_extraction_method: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    text_quality: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    page_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    extraction_version: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    classification_version: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    matching_version: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    assistant_context_version: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)

    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    extraction: Mapped["DocumentExtraction | None"] = relationship(
        back_populates="document", cascade="all, delete-orphan", uselist=False
    )
    jobs: Mapped[list["DocumentProcessingJob"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["DocumentReviewEvent"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    audits: Mapped[list["DocumentAuditEvent"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "checksum", name="uq_documents_merchant_checksum"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_documents_id_merchant"),
        sa.CheckConstraint("file_size >= 0", name="document_file_size_nonnegative"),
        sa.Index("ix_documents_merchant_uploaded", "merchant_id", "uploaded_at"),
        sa.Index("ix_documents_merchant_type", "merchant_id", "document_type"),
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    page_number: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    chunk_index: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    embedding_model: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    document: Mapped[Document] = relationship(back_populates="chunks")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_chunks_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_chunks_document_merchant",
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "document_id",
            "page_number",
            "chunk_index",
            name="uq_document_chunks_location",
        ),
        sa.CheckConstraint("page_number > 0", name="document_chunk_page_positive"),
        sa.CheckConstraint("chunk_index >= 0", name="document_chunk_index_nonnegative"),
        sa.Index("ix_document_chunks_document", "document_id", "chunk_index"),
    )


class DocumentExtraction(Base):
    __tablename__ = "document_extractions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    extraction_version: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    classifier_version: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    matching_version: Mapped[str] = mapped_column(sa.String(60), nullable=False)
    classification: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    extraction: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    pages: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    blocks: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    tables: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    fields: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    validations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    matches: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    evidence: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    chunks: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    citations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    timeline: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    assistant_context: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    fingerprint: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False
    )

    document: Mapped[Document] = relationship(back_populates="extraction")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_extractions_id_merchant"),
        sa.UniqueConstraint("merchant_id", "document_id", name="uq_document_extractions_document"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_extractions_document_merchant",
        ),
        sa.Index("ix_document_extractions_merchant_updated", "merchant_id", "updated_at"),
    )


class DocumentProcessingJob(Base):
    __tablename__ = "document_processing_jobs"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="queued", server_default="queued")
    stage: Mapped[str] = mapped_column(sa.String(40), nullable=False, default="queued", server_default="queued")
    priority: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    attempt_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=3, server_default="3")
    trigger: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="upload", server_default="upload")
    requested_by: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    queued_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    document: Mapped[Document] = relationship(back_populates="jobs")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_processing_jobs_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_processing_jobs_document_merchant",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_document_job_attempts_nonnegative"),
        sa.CheckConstraint("max_attempts > 0", name="ck_document_job_max_attempts_positive"),
        sa.Index("ix_document_jobs_merchant_status", "merchant_id", "status"),
        sa.Index("ix_document_jobs_document", "document_id", "queued_at"),
    )


class DocumentReviewEvent(Base):
    __tablename__ = "document_review_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    action: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    to_status: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    actor_label: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    document: Mapped[Document] = relationship(back_populates="reviews")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_review_events_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_review_events_document_merchant",
        ),
        sa.Index("ix_document_review_events_document", "document_id", "created_at"),
    )


class DocumentAuditEvent(Base):
    __tablename__ = "document_audit_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    event_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    actor_label: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )

    document: Mapped[Document] = relationship(back_populates="audits")

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_document_audit_events_id_merchant"),
        sa.ForeignKeyConstraint(
            ["document_id", "merchant_id"],
            ["documents.id", "documents.merchant_id"],
            name="fk_document_audit_events_document_merchant",
        ),
        sa.Index("ix_document_audit_events_document", "document_id", "occurred_at"),
        sa.Index("ix_document_audit_events_merchant_type", "merchant_id", "event_type"),
    )
