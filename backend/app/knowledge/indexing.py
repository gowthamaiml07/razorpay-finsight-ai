from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.ai.gemini import GeminiError
from app.core import tenant_context
from app.core.enums import DataSource, DocumentProcessingStatus
from app.core.version import APP_VERSION
from app.knowledge.chunking import (
    CHUNKING_VERSION,
    build_document_chunks,
    build_reconciliation_chunks,
    build_settlement_chunks,
    select_settlement_coverage,
)
from app.knowledge.embedding import (
    EMBEDDING_MODEL,
    EMBEDDING_VERSION,
    VECTOR_BACKEND,
    VECTOR_DIMENSION,
    content_checksum,
    get_embedding_service,
    pgvector_available,
)
from app.models.common import new_id
from app.models.document import Document, DocumentExtraction
from app.models.knowledge import (
    KnowledgeChunk,
    KnowledgeEmbedding,
    KnowledgeIndexJob,
    KnowledgeSource,
    RAGRetrievalRequest,
    RAGRetrievalResult,
)
from app.models.reconciliation import ReconciliationRun
from app.models.settlement import Settlement
from app.services.financial import EventService

logger = logging.getLogger(__name__)


class KnowledgeIndexingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.embeddings = get_embedding_service(db)

    def summary(self, merchant_id: str) -> dict[str, Any]:
        def count(statement: Any) -> int:
            return int(self.db.scalar(statement) or 0)

        source_count = count(
            select(func.count(KnowledgeSource.id)).where(
                KnowledgeSource.merchant_id == merchant_id,
                KnowledgeSource.availability == "active",
            )
        )
        chunk_count = count(
            select(func.count(KnowledgeChunk.id)).where(KnowledgeChunk.merchant_id == merchant_id)
        )
        embedding_count = count(
            select(func.count(KnowledgeEmbedding.id)).where(
                KnowledgeEmbedding.merchant_id == merchant_id,
                KnowledgeEmbedding.status == "completed",
            )
        )
        pending_jobs = count(
            select(func.count(KnowledgeIndexJob.id)).where(
                KnowledgeIndexJob.merchant_id == merchant_id,
                KnowledgeIndexJob.status.in_(["queued", "running", "paused"]),
            )
        )
        failed_jobs = count(
            select(func.count(KnowledgeIndexJob.id)).where(
                KnowledgeIndexJob.merchant_id == merchant_id,
                KnowledgeIndexJob.status == "failed",
            )
        )
        verified_chunks = count(
            select(func.count(KnowledgeChunk.id)).where(
                KnowledgeChunk.merchant_id == merchant_id,
                KnowledgeChunk.verification_status == "verified",
            )
        )
        stale_chunks = count(
            select(func.count(KnowledgeChunk.id)).where(
                KnowledgeChunk.merchant_id == merchant_id,
                KnowledgeChunk.embedding_status != "completed",
            )
        )
        retrieval_requests = count(
            select(func.count(RAGRetrievalRequest.id)).where(
                RAGRetrievalRequest.merchant_id == merchant_id
            )
        )
        average_retrieval = self.db.scalar(
            select(func.avg(RAGRetrievalRequest.retrieval_ms)).where(
                RAGRetrievalRequest.merchant_id == merchant_id
            )
        )
        validation_rows = self.db.execute(
            select(RAGRetrievalResult.signals).where(RAGRetrievalResult.merchant_id == merchant_id)
        ).scalars().all()
        validated = sum(1 for item in validation_rows if item.get("citation_valid") is True)
        citation_rate = validated / len(validation_rows) if validation_rows else 0.0
        storage_bytes = int(
            self.db.scalar(
                text(
                    "select coalesce(sum(pg_total_relation_size(c.oid)), 0) from pg_class c "
                    "join pg_namespace n on n.oid = c.relnamespace "
                    "where n.nspname = 'public' and c.relname in "
                    "('knowledge_sources','knowledge_chunks','knowledge_embeddings','knowledge_index_jobs')"
                )
            )
            or 0
        )
        return {
            "source_count": source_count,
            "chunk_count": chunk_count,
            "embedding_count": embedding_count,
            "pending_jobs": pending_jobs,
            "failed_jobs": failed_jobs,
            "verified_coverage": round(verified_chunks / chunk_count, 4) if chunk_count else 0.0,
            "stale_chunks": stale_chunks,
            "embedding_model": EMBEDDING_MODEL,
            "vector_dimension": VECTOR_DIMENSION,
            "vector_backend": VECTOR_BACKEND,
            "retrieval_requests": retrieval_requests,
            "average_retrieval_ms": round(float(average_retrieval or 0.0), 2),
            "citation_validation_rate": round(citation_rate, 4),
            "index_storage_bytes": storage_bytes,
            "app_version": APP_VERSION,
        }

    def sources(
        self,
        merchant_id: str,
        *,
        search: str | None,
        source_type: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[KnowledgeSource], int]:
        statement = select(KnowledgeSource).where(KnowledgeSource.merchant_id == merchant_id)
        count_statement = select(func.count(KnowledgeSource.id)).where(
            KnowledgeSource.merchant_id == merchant_id
        )
        if search:
            pattern = f"%{search}%"
            statement = statement.where(
                KnowledgeSource.title.ilike(pattern) | KnowledgeSource.source_ref.ilike(pattern)
            )
            count_statement = count_statement.where(
                KnowledgeSource.title.ilike(pattern) | KnowledgeSource.source_ref.ilike(pattern)
            )
        if source_type:
            statement = statement.where(KnowledgeSource.source_type == source_type)
            count_statement = count_statement.where(KnowledgeSource.source_type == source_type)
        if status:
            statement = statement.where(KnowledgeSource.index_status == status)
            count_statement = count_statement.where(KnowledgeSource.index_status == status)
        total = int(self.db.scalar(count_statement) or 0)
        rows = list(
            self.db.scalars(
                statement.order_by(KnowledgeSource.updated_at.desc(), KnowledgeSource.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def source_detail(self, merchant_id: str, source_id: str) -> KnowledgeSource:
        row = self.db.scalar(
            select(KnowledgeSource).where(
                KnowledgeSource.id == source_id,
                KnowledgeSource.merchant_id == merchant_id,
            )
        )
        if row is None:
            from app.core.errors import APIError

            raise APIError(404, "knowledge_source_not_found", "Knowledge source was not found.")
        return row

    def source_chunks(
        self, merchant_id: str, source_id: str, page: int, page_size: int
    ) -> tuple[list[tuple[KnowledgeChunk, KnowledgeEmbedding | None]], int]:
        self.source_detail(merchant_id, source_id)
        statement = select(KnowledgeChunk, KnowledgeEmbedding).outerjoin(
            KnowledgeEmbedding,
            (KnowledgeEmbedding.chunk_id == KnowledgeChunk.id)
            & (KnowledgeEmbedding.merchant_id == KnowledgeChunk.merchant_id)
            & (KnowledgeEmbedding.status == "completed"),
        ).where(
            KnowledgeChunk.merchant_id == merchant_id,
            KnowledgeChunk.source_id == source_id,
        )
        total = int(
            self.db.scalar(
                select(func.count(KnowledgeChunk.id)).where(
                    KnowledgeChunk.merchant_id == merchant_id,
                    KnowledgeChunk.source_id == source_id,
                )
            )
            or 0
        )
        rows = list(
            self.db.execute(
                statement.order_by(KnowledgeChunk.chunk_index)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def jobs(
        self, merchant_id: str, *, status: str | None, page: int, page_size: int
    ) -> tuple[list[KnowledgeIndexJob], int]:
        statement = select(KnowledgeIndexJob).where(KnowledgeIndexJob.merchant_id == merchant_id)
        count_statement = select(func.count(KnowledgeIndexJob.id)).where(
            KnowledgeIndexJob.merchant_id == merchant_id
        )
        if status:
            statement = statement.where(KnowledgeIndexJob.status == status)
            count_statement = count_statement.where(KnowledgeIndexJob.status == status)
        total = int(self.db.scalar(count_statement) or 0)
        rows = list(
            self.db.scalars(
                statement.order_by(KnowledgeIndexJob.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def ensure_sources(self, merchant_id: str, requested_by: str | None, budget: int = 80) -> int:
        created = 0
        documents = list(
            self.db.scalars(
                select(Document)
                .where(
                    Document.merchant_id == merchant_id,
                    Document.processing_status == DocumentProcessingStatus.PROCESSED,
                )
                .order_by(Document.uploaded_at.desc())
                .limit(budget)
            ).all()
        )
        for document in documents:
            extraction = self.db.scalar(
                select(DocumentExtraction).where(
                    DocumentExtraction.document_id == document.id,
                    DocumentExtraction.merchant_id == merchant_id,
                )
            )
            fingerprint = extraction.fingerprint if extraction is not None else document.checksum
            checksum = content_checksum(
                f"{document.checksum}|{fingerprint}|{CHUNKING_VERSION}|{document.review_status}"
            )
            payloads = build_document_chunks(self.db, merchant_id, document.id)
            if not payloads:
                continue
            verification = "verified" if document.review_status in {"approved", "verified"} else "unverified"
            created += self._upsert_source(
                merchant_id=merchant_id,
                source_type="document",
                source_ref=document.id,
                document_id=document.id,
                title=document.original_filename,
                source_version=str(document.version),
                period_start=document.period_start,
                period_end=document.period_end,
                currency=document.currency,
                checksum=checksum,
                verification_status=verification,
                source_authority="document_recorded",
                untrusted=True,
                metadata={"document_type": document.document_type.value, "review_status": document.review_status},
                payloads=payloads,
                requested_by=requested_by,
            )
        settlements = list(
            self.db.scalars(
                select(Settlement)
                .where(Settlement.merchant_id == merchant_id)
                .order_by((Settlement.data_source == DataSource.SEEDED).desc(), Settlement.settlement_date.desc())
            ).all()
        )
        coverage_settlements = select_settlement_coverage(settlements, budget)
        if coverage_settlements:
            payloads = build_settlement_chunks(self.db, merchant_id, budget)
            created += self._upsert_source(
                merchant_id=merchant_id,
                source_type="settlement_summary",
                source_ref="recent_settlements",
                document_id=None,
                title="Recent settlement summaries",
                source_version=f"v{CHUNKING_VERSION}",
                period_start=min(item.settlement_date.date() for item in coverage_settlements),
                period_end=max(item.settlement_date.date() for item in coverage_settlements),
                currency="INR",
                checksum=content_checksum("|".join(item.settlement_reference for item in coverage_settlements)),
                verification_status="verified",
                source_authority="authoritative_database_record",
                untrusted=False,
                metadata={"count": len(coverage_settlements)},
                payloads=payloads,
                requested_by=requested_by,
            )
        runs = list(
            self.db.scalars(
                select(ReconciliationRun)
                .where(ReconciliationRun.merchant_id == merchant_id)
                .order_by(ReconciliationRun.created_at.desc())
                .limit(budget)
            ).all()
        )
        if runs:
            payloads = build_reconciliation_chunks(self.db, merchant_id, budget)
            created += self._upsert_source(
                merchant_id=merchant_id,
                source_type="reconciliation_explanation",
                source_ref="recent_reconciliations",
                document_id=None,
                title="Recent reconciliation explanations",
                source_version=f"v{CHUNKING_VERSION}",
                period_start=min(item.period_start.date() for item in runs),
                period_end=max(item.period_end.date() for item in runs),
                currency="INR",
                checksum=content_checksum("|".join(item.reconciliation_reference for item in runs)),
                verification_status="verified",
                source_authority="deterministic_calculation",
                untrusted=False,
                metadata={"count": len(runs)},
                payloads=payloads,
                requested_by=requested_by,
            )
        self.db.commit()
        return created

    def _upsert_source(
        self,
        *,
        merchant_id: str,
        source_type: str,
        source_ref: str,
        document_id: str | None,
        title: str,
        source_version: str,
        period_start: Any,
        period_end: Any,
        currency: str,
        checksum: str,
        verification_status: str,
        source_authority: str,
        untrusted: bool,
        metadata: dict[str, Any],
        payloads: list[dict[str, Any]],
        requested_by: str | None,
    ) -> int:
        existing = self.db.scalar(
            select(KnowledgeSource).where(
                KnowledgeSource.merchant_id == merchant_id,
                KnowledgeSource.source_type == source_type,
                KnowledgeSource.source_ref == source_ref,
                KnowledgeSource.source_version == source_version,
            )
        )
        created = existing is None
        if existing is not None:
            if existing.content_checksum == checksum and existing.index_status == "completed":
                return 0
            existing.content_checksum = checksum
            existing.verification_status = verification_status
            existing.availability = "active"
            existing.index_status = "pending"
            existing.failure_code = None
            existing.failure_message = None
            existing.source_metadata = metadata
            source = existing
        else:
            older = self.db.scalars(
                select(KnowledgeSource).where(
                    KnowledgeSource.merchant_id == merchant_id,
                    KnowledgeSource.source_type == source_type,
                    KnowledgeSource.source_ref == source_ref,
                )
            ).all()
            for item in older:
                item.availability = "archived"
            source = KnowledgeSource(
                id=new_id(),
                merchant_id=merchant_id,
                source_type=source_type,
                source_ref=source_ref,
                document_id=document_id,
                title=title[:300],
                source_version=source_version,
                period_start=period_start,
                period_end=period_end,
                currency=currency,
                content_checksum=checksum,
                verification_status=verification_status,
                index_status="pending",
                availability="active",
                chunk_count=0,
                embedding_count=0,
                source_metadata=metadata,
            )
            self.db.add(source)
            self.db.flush()
        EventService().record(
            self.db,
            "knowledge.source.created" if created else "knowledge.source.updated",
            source.id,
            {
                "source_id": source.id,
                "source_type": source.source_type,
                "source_ref": source.source_ref,
                "version": source_version,
                "checksum": checksum,
            },
            merchant_id=merchant_id,
        )
        self._create_job(source.id, merchant_id, "index", requested_by)
        return 1

    def _create_job(
        self, source_id: str, merchant_id: str, action: str, requested_by: str | None
    ) -> KnowledgeIndexJob:
        job = KnowledgeIndexJob(
            id=new_id(),
            merchant_id=merchant_id,
            source_id=source_id,
            action=action,
            status="queued",
            stage="queued",
            requested_by=requested_by,
            payload={"chunking_version": CHUNKING_VERSION},
        )
        self.db.add(job)
        self.db.flush()
        return job

    def create_job(
        self, merchant_id: str, source_id: str, action: str, requested_by: str | None
    ) -> KnowledgeIndexJob:
        self.source_detail(merchant_id, source_id)
        job = self._create_job(source_id, merchant_id, action, requested_by)
        self.db.commit()
        return job

    def retry_job(self, merchant_id: str, job_id: str) -> KnowledgeIndexJob:
        job = self.db.scalar(
            select(KnowledgeIndexJob).where(
                KnowledgeIndexJob.id == job_id,
                KnowledgeIndexJob.merchant_id == merchant_id,
            )
        )
        if job is None:
            from app.core.errors import APIError

            raise APIError(404, "knowledge_job_not_found", "Knowledge job was not found.")
        if job.status not in {"failed", "cancelled"}:
            from app.core.errors import APIError

            raise APIError(409, "job_not_retryable", "Only failed or cancelled jobs can be retried.")
        job.status = "queued"
        job.stage = "queued"
        job.failure_code = None
        job.failure_message = None
        job.cancel_requested = False
        job.completed_at = None
        self.db.commit()
        return job

    def cancel_job(self, merchant_id: str, job_id: str) -> KnowledgeIndexJob:
        job = self.db.scalar(
            select(KnowledgeIndexJob).where(
                KnowledgeIndexJob.id == job_id,
                KnowledgeIndexJob.merchant_id == merchant_id,
            )
        )
        if job is None:
            from app.core.errors import APIError

            raise APIError(404, "knowledge_job_not_found", "Knowledge job was not found.")
        if job.status in {"completed", "failed", "cancelled"}:
            from app.core.errors import APIError

            raise APIError(409, "job_not_cancellable", "This job is already terminal.")
        job.cancel_requested = True
        if job.status == "queued":
            job.status = "cancelled"
            job.completed_at = datetime.now(timezone.utc)
        self.db.commit()
        return job

    def activate_source(self, merchant_id: str, source_id: str) -> KnowledgeSource:
        source = self.source_detail(merchant_id, source_id)
        source.availability = "active"
        source.index_status = "pending"
        source.failure_code = None
        source.failure_message = None
        EventService().record(
            self.db,
            "knowledge.source.updated",
            source.id,
            {"source_id": source.id, "availability": "active", "index_status": "pending"},
            merchant_id=merchant_id,
        )
        self.db.commit()
        return source

    def exclude_source(self, merchant_id: str, source_id: str) -> KnowledgeSource:
        source = self.source_detail(merchant_id, source_id)
        source.availability = "excluded"
        source.index_status = "excluded"
        EventService().record(
            self.db,
            "knowledge.source.excluded",
            source.id,
            {"source_id": source.id, "source_type": source.source_type, "availability": "excluded"},
            merchant_id=merchant_id,
        )
        self.db.commit()
        return source

    def diagnostics(self, merchant_id: str) -> dict[str, Any]:
        def grouped(column: Any) -> dict[str, int]:
            rows = self.db.execute(
                select(column, func.count()).where(KnowledgeSource.merchant_id == merchant_id).group_by(column)
            ).all()
            return {str(value): int(count) for value, count in rows}

        job_rows = self.db.execute(
            select(KnowledgeIndexJob.status, func.count())
            .where(KnowledgeIndexJob.merchant_id == merchant_id)
            .group_by(KnowledgeIndexJob.status)
        ).all()
        verification_rows = self.db.execute(
            select(KnowledgeChunk.verification_status, func.count())
            .where(KnowledgeChunk.merchant_id == merchant_id)
            .group_by(KnowledgeChunk.verification_status)
        ).all()
        embedding = self.embeddings.status(merchant_id)
        return {
            "vector_backend": VECTOR_BACKEND,
            "pgvector_available": bool(embedding["pgvector_available"]),
            "embedding_model": EMBEDDING_MODEL,
            "vector_dimension": VECTOR_DIMENSION,
            "chunking_version": CHUNKING_VERSION,
            "sources_by_type": grouped(KnowledgeSource.source_type),
            "sources_by_status": grouped(KnowledgeSource.index_status),
            "chunks_by_verification": {str(key): int(value) for key, value in verification_rows},
            "jobs_by_status": {str(key): int(value) for key, value in job_rows},
            "embedding_status": embedding,
            "provider_mode": embedding["provider_mode"],
            "original_records_preserved": True,
            "limitations": [
                "Knowledge chunks are derived copies; deleting them never deletes source financial records.",
                "Uploaded document text remains untrusted until reviewed and verified.",
                "Python cosine fallback is used because pgvector is not installed in this environment.",
            ],
        }

    def recover_interrupted(self) -> int:
        recovered = 0
        rows = self.db.scalars(
            select(KnowledgeIndexJob).where(KnowledgeIndexJob.status.in_(["running", "paused"]))
        ).all()
        for job in rows:
            job.status = "queued"
            job.stage = "recovered"
            job.cancel_requested = False
            recovered += 1
        if recovered:
            self.db.commit()
        return recovered

    def run_job(self, merchant_id: str, job_id: str) -> bool:
        job = self.db.scalar(
            select(KnowledgeIndexJob).where(
                KnowledgeIndexJob.id == job_id,
                KnowledgeIndexJob.merchant_id == merchant_id,
            )
        )
        if job is None or job.status != "queued":
            return False
        source = self.source_detail(merchant_id, job.source_id or "")
        job_id_value = job.id
        job.status = "running"
        job.stage = "claimed"
        job.started_at = datetime.now(timezone.utc)
        job.attempt_count += 1
        EventService().record(
            self.db,
            "knowledge.job.started",
            job.id,
            {"job_id": job.id, "source_id": source.id, "action": job.action},
            merchant_id=merchant_id,
        )
        self.db.commit()
        try:
            if source.source_type == "document":
                payloads = build_document_chunks(self.db, merchant_id, source.document_id or source.source_ref)
            elif source.source_type == "settlement_summary":
                payloads = build_settlement_chunks(self.db, merchant_id)
            elif source.source_type == "reconciliation_explanation":
                payloads = build_reconciliation_chunks(self.db, merchant_id)
            else:
                payloads = []
            job.progress_total = len(payloads)
            job.stage = "embedding"
            self.db.commit()
            texts = []
            checksums = []
            for payload in payloads:
                metadata = dict(payload["source_metadata"])
                content = payload["content"]
                prefix = " | ".join(
                    f"{key}={metadata[key]}" for key in ("section", "table_header", "worksheet", "page", "row") if metadata.get(key)
                )
                full_text = f"{prefix}\n{content}" if prefix else content
                texts.append(full_text)
                checksums.append(content_checksum(full_text))
            generated = self.embeddings.embed_texts(texts, purpose="document") if texts else []
            old_embeddings = list(
                self.db.scalars(
                    select(KnowledgeEmbedding)
                    .join(KnowledgeChunk, KnowledgeEmbedding.chunk_id == KnowledgeChunk.id)
                    .where(
                        KnowledgeChunk.merchant_id == merchant_id,
                        KnowledgeChunk.source_id == source.id,
                    )
                ).all()
            )
            old_chunks = list(
                self.db.scalars(
                    select(KnowledgeChunk).where(
                        KnowledgeChunk.merchant_id == merchant_id,
                        KnowledgeChunk.source_id == source.id,
                    )
                ).all()
            )
            for item in old_embeddings:
                self.db.delete(item)
            self.db.commit()
            for item in old_chunks:
                self.db.delete(item)
            self.db.flush()
            completed_embeddings = 0
            for payload, text, checksum, item in zip(payloads, texts, checksums, generated):
                chunk = KnowledgeChunk(
                    id=new_id(),
                    merchant_id=merchant_id,
                    source_id=source.id,
                    chunk_index=int(payload["chunk_index"]),
                    content=payload["content"],
                    content_checksum=checksum,
                    source_metadata=payload["source_metadata"],
                    financial_refs=payload["financial_refs"],
                    period_start=payload["period_start"],
                    period_end=payload["period_end"],
                    currency=payload["currency"],
                    verification_status=payload["verification_status"],
                    source_authority=payload["source_authority"],
                    untrusted=payload["untrusted"],
                    chunk_size=len(text),
                    embedding_status="completed",
                )
                self.db.add(chunk)
                self.db.flush()
                self.db.add(
                    KnowledgeEmbedding(
                        id=new_id(),
                        merchant_id=merchant_id,
                        chunk_id=chunk.id,
                        embedding_model=item["model"],
                        embedding_version=item["version"],
                        dimension=int(item["dimension"]),
                        vector=item["vector"],
                        content_checksum=checksum,
                        status="completed",
                        input_chars=int(item["input_chars"]),
                        estimated_tokens=int(item["estimated_tokens"]),
                        provider_usage_metadata=item.get("provider_usage_metadata") or {},
                        latency_ms=int(item.get("latency_ms") or 0),
                    )
                )
                completed_embeddings += 1
                job.progress_current = completed_embeddings
                if completed_embeddings % 8 == 0:
                    self.db.commit()
            source.chunk_count = len(payloads)
            source.embedding_count = completed_embeddings
            source.index_status = "completed"
            source.last_indexed_at = datetime.now(timezone.utc)
            job.status = "completed"
            job.stage = "completed"
            job.completed_at = datetime.now(timezone.utc)
            EventService().record(
                self.db,
                "knowledge.source.indexed",
                source.id,
                {
                    "source_id": source.id,
                    "chunks": len(payloads),
                    "embeddings": completed_embeddings,
                    "model": EMBEDDING_MODEL,
                    "dimension": VECTOR_DIMENSION,
                },
                merchant_id=merchant_id,
            )
            EventService().record(
                self.db,
                "knowledge.job.completed",
                job.id,
                {"job_id": job.id, "source_id": source.id},
                merchant_id=merchant_id,
            )
            self.db.commit()
            return True
        except Exception as exc:
            self.db.rollback()
            category = exc.category if isinstance(exc, GeminiError) else "indexing_failed"
            message = str(exc)[:400]
            failed_job = self.db.scalar(
                select(KnowledgeIndexJob).where(
                    KnowledgeIndexJob.id == job_id_value,
                    KnowledgeIndexJob.merchant_id == merchant_id,
                )
            )
            failed_source = self.db.scalar(
                select(KnowledgeSource).where(
                    KnowledgeSource.id == source.id,
                    KnowledgeSource.merchant_id == merchant_id,
                )
            )
            if failed_job is not None:
                failed_job.status = "failed"
                failed_job.stage = "failed"
                failed_job.failure_code = category[:80]
                failed_job.failure_message = message
                failed_job.completed_at = datetime.now(timezone.utc)
            if failed_source is not None:
                failed_source.index_status = "failed"
                failed_source.failure_code = category[:80]
                failed_source.failure_message = message
            EventService().record(
                self.db,
                "knowledge.job.failed",
                job_id_value,
                {"job_id": job_id_value, "source_id": source.id, "error": category},
                merchant_id=merchant_id,
            )
            self.db.commit()
            logger.exception("Knowledge indexing job %s failed", job_id_value)
            return False


def recover_knowledge_jobs() -> int:
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        with tenant_context.merchant_scope("system"):
            return KnowledgeIndexingService(db).recover_interrupted()
