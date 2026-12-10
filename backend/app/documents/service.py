from __future__ import annotations

import asyncio

import hashlib
import io
import json
import re
from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import DocumentProcessingStatus, DocumentType
from app.core.errors import APIError
from app.documents.classification import classify_document
from app.documents.extraction import extract_document
from app.documents.fields import extract_fields
from app.documents.matching import match_fields
from app.documents.ocr_runtime import engine_label, ocr_available
from app.documents import storage
from app.documents.generator import generate_sample
from app.models import (
    Document,
    DocumentAuditEvent,
    DocumentChunk,
    DocumentExtraction,
    DocumentProcessingJob,
    DocumentReviewEvent,
)
from app.models.common import new_id
from app.schemas.documents import (
    CLASSIFIER_VERSION,
    DOCUMENT_VERSION,
    EXTRACTION_VERSION,
    MATCHING_VERSION,
    PROCESSING_STAGES,
    SYNTHETIC_DATA_NOTICE,
    TEMPLATES,
    DocumentQuery,
)
from app.services.financial import EventService, not_found, utcnow
from app.services.report_exports import export_bytes

_INSTRUCTION_PATTERN = re.compile(
    r"ignore (all|previous) instructions|system prompt|reveal (secrets|credentials)|api[_ -]?key|"
    r"change merchant|transfer funds|disable authorization",
    re.IGNORECASE,
)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).isoformat()
    return value.astimezone(timezone.utc).isoformat()


def _status(value: Any) -> str:
    return getattr(value, "value", str(value))


def document_out(document: Document) -> dict[str, Any]:
    extraction = document.extraction
    return {
        "id": document.id,
        "merchant_id": document.merchant_id,
        "document_type": _status(document.document_type),
        "normalized_type": document.normalized_type,
        "original_filename": document.original_filename,
        "mime_type": document.mime_type,
        "file_size": int(document.file_size),
        "checksum": document.checksum,
        "processing_status": _status(document.processing_status),
        "processing_stage": document.processing_stage,
        "review_status": document.review_status,
        "ocr_engine": document.ocr_engine,
        "text_extraction_method": document.text_extraction_method,
        "text_quality": document.text_quality,
        "page_count": int(document.page_count or 0),
        "confidence": document.classification_confidence,
        "uploaded_at": _iso(document.uploaded_at),
        "processed_at": _iso(document.processed_at),
        "validation_count": len(extraction.validations) if extraction else 0,
        "match_count": len(extraction.matches) if extraction else 0,
        "field_count": len(extraction.fields) if extraction else 0,
        "failure_code": document.failure_code,
        "failure_message": document.failure_message,
        "duplicate_of_id": document.duplicate_of_id,
        "review_notes": document.review_notes,
        "version": int(document.version or 1),
    }


def job_out(job: DocumentProcessingJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "document_id": job.document_id,
        "status": job.status,
        "stage": job.stage,
        "attempt_count": int(job.attempt_count),
        "max_attempts": int(job.max_attempts),
        "trigger": job.trigger,
        "requested_by": job.requested_by,
        "failure_code": job.failure_code,
        "failure_message": job.failure_message,
        "queued_at": _iso(job.queued_at),
        "started_at": _iso(job.started_at),
        "completed_at": _iso(job.completed_at),
    }


def extraction_out(extraction: DocumentExtraction | None) -> dict[str, Any]:
    if extraction is None:
        return {
            "available": False,
            "classification": {},
            "extraction": {},
            "pages": [],
            "blocks": [],
            "tables": [],
            "fields": [],
            "validations": [],
            "matches": [],
            "evidence": [],
            "chunks": [],
            "citations": [],
            "timeline": [],
            "assistant_context": {},
            "fingerprint": None,
        }
    return {
        "available": True,
        "classification": extraction.classification,
        "extraction": extraction.extraction,
        "pages": extraction.pages,
        "blocks": extraction.blocks,
        "tables": extraction.tables,
        "fields": extraction.fields,
        "validations": extraction.validations,
        "matches": extraction.matches,
        "evidence": extraction.evidence,
        "chunks": extraction.chunks,
        "citations": extraction.citations,
        "timeline": extraction.timeline,
        "assistant_context": extraction.assistant_context,
        "fingerprint": extraction.fingerprint,
        "extraction_version": extraction.extraction_version,
        "classifier_version": extraction.classifier_version,
        "matching_version": extraction.matching_version,
        "updated_at": _iso(extraction.updated_at),
    }


class DocumentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.events = EventService()

    def _document(self, merchant_id: str, document_id: str) -> Document:
        document = self.db.scalar(
            select(Document).where(
                Document.merchant_id == merchant_id,
                Document.id == document_id,
            )
        )
        if document is None:
            raise not_found("document", document_id)
        return document

    def _record_event(
        self,
        merchant_id: str,
        event_type: str,
        document_id: str,
        payload: dict[str, Any],
    ) -> None:
        self.events.record(
            self.db,
            event_type=event_type,
            entity_id=document_id,
            payload=payload,
            merchant_id=merchant_id,
            schema_version="1.0",
        )

    def _audit(
        self,
        merchant_id: str,
        document: Document,
        event_type: str,
        payload: dict[str, Any],
        actor_label: str | None = None,
    ) -> None:
        self.db.add(
            DocumentAuditEvent(
                id=new_id(),
                merchant_id=merchant_id,
                document_id=document.id,
                event_type=event_type,
                entity_id=document.id,
                actor_label=actor_label,
                payload=payload,
                occurred_at=utcnow(),
            )
        )

    def capabilities(self) -> dict[str, Any]:
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "version": DOCUMENT_VERSION,
            "extraction_version": EXTRACTION_VERSION,
            "classifier_version": CLASSIFIER_VERSION,
            "matching_version": MATCHING_VERSION,
            "ocr_engine": engine_label(),
            "pdf_text_engine": "pypdf",
            "spreadsheet_engine": "openpyxl",
            "supported_formats": [
                "pdf",
                "png",
                "jpg",
                "jpeg",
                "webp",
                "csv",
                "xlsx",
                "txt",
                "md",
            ],
            "limits": {
                "max_upload_bytes": storage.MAX_UPLOAD_BYTES,
                "max_page_count": 40,
                "max_chunk_chars": 900,
                "max_evidence_items": 100,
            },
        }

    def templates(self) -> dict[str, Any]:
        return {"synthetic_data_notice": SYNTHETIC_DATA_NOTICE, "templates": list(TEMPLATES)}

    def list_documents(self, merchant_id: str, query: DocumentQuery) -> dict[str, Any]:
        filters = [
            Document.merchant_id == merchant_id,
        ]
        review_status_aliases = {
            "needs_review": ["unreviewed", "in_review"],
            "reviewed": ["accepted", "resolved"],
            "approved": ["accepted"],
            "rejected": ["rejected"],
        }
        review_status = query.review_status or (query.status if query.status in review_status_aliases else None)
        if query.status and not review_status:
            filters.append(Document.processing_status == query.status)
        if query.document_type:
            filters.append(sa.or_(Document.normalized_type == query.document_type, Document.document_type == query.document_type))
        if review_status:
            filters.append(Document.review_status.in_(review_status_aliases.get(review_status, [review_status])))
        if query.search:
            term = f"%{query.search.strip()}%"
            filters.append(Document.original_filename.ilike(term))

        total = int(self.db.scalar(select(func.count()).select_from(Document).where(*filters)) or 0)
        sort_column = {
            "uploaded_at": Document.uploaded_at,
            "original_filename": Document.original_filename,
            "processing_status": Document.processing_status,
            "document_type": Document.normalized_type,
            "file_size": Document.file_size,
        }.get(query.sort_by, Document.uploaded_at)
        ordering = sa.asc(sort_column) if query.sort_order == "asc" else sa.desc(sort_column)
        rows = self.db.scalars(
            select(Document)
            .where(*filters)
            .order_by(ordering, sa.desc(Document.id))
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        ).all()
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "items": [document_out(row) for row in rows],
            "total": total,
            "page": query.page,
            "page_size": query.page_size,
            "filters": query.model_dump(),
        }

    def analytics(self, merchant_id: str) -> dict[str, Any]:
        rows = list(
            self.db.scalars(
                select(Document).where(Document.merchant_id == merchant_id)
            ).all()
        )
        by_status: dict[str, int] = {}
        by_type: dict[str, int] = {}
        field_count = 0
        match_count = 0
        validation_count = 0
        for row in rows:
            status = _status(row.processing_status)
            by_status[status] = by_status.get(status, 0) + 1
            kind = row.normalized_type or _status(row.document_type)
            by_type[kind] = by_type.get(kind, 0) + 1
            if row.extraction:
                field_count += len(row.extraction.fields)
                match_count += len(row.extraction.matches)
                validation_count += len(row.extraction.validations)
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "kpis": {
                "total_documents": len(rows),
                "processed": by_status.get("processed", 0),
                "failed": by_status.get("failed", 0),
                "under_review": sum(1 for row in rows if row.review_status in {"unreviewed", "in_review"}),
                "extracted_fields": field_count,
                "matches_found": match_count,
                "validation_findings": validation_count,
                "ocr_documents": sum(1 for row in rows if row.ocr_engine),
            },
            "by_type": [{"key": key, "label": key.replace("_", " ").title(), "count": value} for key, value in sorted(by_type.items())],
            "by_status": [{"key": key, "label": key.replace("_", " ").title(), "count": value} for key, value in sorted(by_status.items())],
        }

    async def upload(
        self,
        merchant_id: str,
        upload: UploadFile,
        uploaded_by: str | None,
    ) -> dict[str, Any]:
        filename = storage.sanitize_filename(upload.filename or "document.bin")
        try:
            content = await storage.read_upload(upload)
        except ValueError as exc:
            raise APIError(400, "invalid_upload", str(exc), {"filename": filename}) from exc
        valid, code = storage.validate_bytes(filename, content)
        if not valid:
            raise APIError(400, "invalid_upload", f"The uploaded file was rejected: {code}.", {"reason": code})
        checksum_value = storage.checksum(content)
        existing = self.db.scalar(
            select(Document).where(
                Document.merchant_id == merchant_id,
                Document.checksum == checksum_value,
            )
        )
        if existing is not None:
            self._audit(
                merchant_id,
                existing,
                "document.duplicate_upload",
                {"checksum": checksum_value, "filename": filename},
                uploaded_by,
            )
            self.db.commit()
            result = document_out(existing)
            result["duplicate_upload"] = True
            return result

        document_id = new_id()
        storage_key = storage.build_storage_key(merchant_id, document_id, filename)
        await asyncio.to_thread(storage.write_file, storage_key, content)
        document = Document(
            id=document_id,
            merchant_id=merchant_id,
            document_type=DocumentType.NOTICE,
            original_filename=filename,
            storage_path=storage_key,
            mime_type=storage.resolve_mime(filename, upload.content_type),
            file_size=len(content),
            checksum=checksum_value,
            processing_status=DocumentProcessingStatus.UPLOADED,
            processing_stage="uploaded",
            attempt_count=0,
            review_status="unreviewed",
            uploaded_by=uploaded_by,
            source_channel="manual_upload",
            storage_key=storage_key,
            version=1,
            uploaded_at=utcnow(),
        )
        self.db.add(document)
        self.db.add(
            DocumentProcessingJob(
                id=new_id(),
                merchant_id=merchant_id,
                document_id=document.id,
                status="queued",
                stage="queued",
                trigger="upload",
                requested_by=uploaded_by,
                payload={"filename": filename, "checksum": checksum_value},
            )
        )
        self._audit(
            merchant_id,
            document,
            "document.uploaded",
            {"filename": filename, "file_size": len(content), "checksum": checksum_value},
            uploaded_by,
        )
        self._record_event(
            merchant_id,
            "document.uploaded",
            document.id,
            {"filename": filename, "file_size": len(content), "checksum": checksum_value},
        )
        self.db.commit()
        return document_out(document)

    def generate_samples(
        self,
        merchant_id: str,
        template: str,
        count: int,
        actor_label: str | None,
        scanned: bool = False,
    ) -> dict[str, Any]:
        generated: list[dict[str, Any]] = []
        documents: list[dict[str, Any]] = []
        for index in range(count):
            try:
                sample = generate_sample(self.db, merchant_id, template, index, scanned=scanned)
            except ValueError as exc:
                raise APIError(400, "sample_generation_failed", str(exc), {"template": template}) from exc
            checksum_value = storage.checksum(sample["content"])
            existing = self.db.scalar(
                select(Document).where(
                    Document.merchant_id == merchant_id,
                    Document.checksum == checksum_value,
                )
            )
            if existing is not None:
                documents.append(document_out(existing))
                continue
            document_id = new_id()
            storage_key = storage.build_storage_key(merchant_id, document_id, sample["filename"])
            storage.write_file(storage_key, sample["content"])
            document = Document(
                id=document_id,
                merchant_id=merchant_id,
                document_type=DocumentType.SETTLEMENT_REPORT,
                original_filename=sample["filename"],
                storage_path=storage_key,
                mime_type=sample["mime_type"],
                file_size=len(sample["content"]),
                checksum=checksum_value,
                processing_status="uploaded",
                processing_stage="uploaded",
                attempt_count=0,
                review_status="unreviewed",
                uploaded_by=actor_label,
                source_channel="synthetic_template",
                storage_key=storage_key,
                normalized_type=template,
                version=1,
                uploaded_at=utcnow(),
            )
            self.db.add(document)
            self.db.add(
                DocumentProcessingJob(
                    id=new_id(),
                    merchant_id=merchant_id,
                    document_id=document.id,
                    status="queued",
                    stage="queued",
                    trigger="scheduled",
                    requested_by=actor_label,
                    payload={"template": template, "filename": sample["filename"]},
                )
            )
            self._audit(
                merchant_id,
                document,
                "document.sample_generated",
                {"template": template, "reference": sample["reference"]},
                actor_label,
            )
            generated.append(sample)
            documents.append(document_out(document))
        self._record_event(
            merchant_id,
            "document.samples.generated",
            template,
            {"generated": len(generated), "template": template},
        )
        self.db.commit()
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "generated": len(generated),
            "documents": documents,
        }

    def detail(self, merchant_id: str, document_id: str) -> dict[str, Any]:
        document = self._document(merchant_id, document_id)
        extraction = document.extraction
        jobs = list(
            self.db.scalars(
                select(DocumentProcessingJob)
                .where(
                    DocumentProcessingJob.merchant_id == merchant_id,
                    DocumentProcessingJob.document_id == document_id,
                )
                .order_by(DocumentProcessingJob.queued_at.desc())
            ).all()
        )
        reviews = list(
            self.db.scalars(
                select(DocumentReviewEvent)
                .where(
                    DocumentReviewEvent.merchant_id == merchant_id,
                    DocumentReviewEvent.document_id == document_id,
                )
                .order_by(DocumentReviewEvent.created_at.desc())
            ).all()
        )
        audits = list(
            self.db.scalars(
                select(DocumentAuditEvent)
                .where(
                    DocumentAuditEvent.merchant_id == merchant_id,
                    DocumentAuditEvent.document_id == document_id,
                )
                .order_by(DocumentAuditEvent.occurred_at.desc())
            ).all()
        )
        payload = document_out(document)
        payload.update(
            {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "extraction": extraction_out(extraction),
                "jobs": [job_out(job) for job in jobs],
                "reviews": [
                    {
                        "id": event.id,
                        "action": event.action,
                        "from_status": event.from_status,
                        "to_status": event.to_status,
                        "actor_label": event.actor_label,
                        "note": event.note,
                        "created_at": _iso(event.created_at),
                    }
                    for event in reviews
                ],
                "timeline": extraction.timeline if extraction else [],
                "audit": [
                    {
                        "id": event.id,
                        "event_type": event.event_type,
                        "actor_label": event.actor_label,
                        "payload": event.payload,
                        "occurred_at": _iso(event.occurred_at),
                    }
                    for event in audits
                ],
                "assistant_context": extraction.assistant_context if extraction else {},
            }
        )
        return payload

    def _build_validations(
        self,
        merchant_id: str,
        document: Document,
        text: str,
        classification: dict[str, Any],
        fields: list[dict[str, Any]],
        matches: list[dict[str, Any]],
        extraction: dict[str, Any],
    ) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []

        def add(name: str, severity: str, message: str, classification_name: str, citation: dict[str, Any] | None = None) -> None:
            findings.append(
                {
                    "id": f"val-{len(findings) + 1}",
                    "name": name,
                    "severity": severity,
                    "message": message,
                    "evidence_classification": classification_name,
                    "citation": citation,
                    "ignored": True,
                }
            )

        template = next(
            (item for item in TEMPLATES if item["key"] == classification["normalized_type"]),
            None,
        )
        present = {field["name"] for field in fields}
        for expected in (template or {}).get("expected_fields", []):
            if expected not in present:
                add(
                    "missing_expected_field",
                    "medium",
                    f"Expected field '{expected}' was not extracted.",
                    "missing_evidence",
                )
        if document.duplicate_of_id:
            add("duplicate_checksum", "medium", "This file matches an existing document checksum.", "historical_comparison")
        if _INSTRUCTION_PATTERN.search(text):
            add(
                "untrusted_instruction_detected",
                "high",
                "Extracted text contains instruction-like content. It was recorded as untrusted text and ignored.",
                "explicit_assumption",
            )
        if extraction["ocr_used"] and extraction["text_quality"] in {"low", "empty"}:
            add("ocr_low_quality", "medium", "OCR produced limited text. Review the source document.", "statistical_estimate")
        if not extraction["ocr_used"] and extraction["text_quality"] == "empty":
            add("empty_text", "high", "No text could be extracted from this document.", "missing_evidence")
        for match in matches:
            difference = match.get("difference_paise")
            if isinstance(difference, int) and difference != 0:
                add(
                    "financial_amount_difference",
                    "high" if abs(difference) > 10000 else "medium",
                    f"Extracted amount differs from the recorded {match['entity_type']} by {difference} paise.",
                    "deterministically_calculated_value",
                    match.get("citation"),
                )
            if match.get("status") == "unmatched":
                add(
                    "financial_reference_unmatched",
                    "medium",
                    f"No authoritative {match['entity_type']} record matched the extracted reference.",
                    "missing_evidence",
                    match.get("citation"),
                )
        for field in fields:
            amount = field.get("amount_paise")
            if isinstance(amount, int) and amount < 0:
                add(
                    "negative_amount",
                    "high",
                    f"Field '{field['name']}' was extracted as a negative amount.",
                    "deterministically_calculated_value",
                    field.get("citation"),
                )
        return findings

    def process(
        self,
        merchant_id: str,
        document_id: str,
        trigger: str = "manual",
        requested_by: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        document = self._document(merchant_id, document_id)
        if document.processing_status == "processed" and not force:
            return {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "document": document_out(document),
                "job": job_out(document.jobs[0]) if document.jobs else None,
                "already_processed": True,
            }
        job = DocumentProcessingJob(
            id=new_id(),
            merchant_id=merchant_id,
            document_id=document.id,
            status="running",
            stage="queued",
            attempt_count=int(document.attempt_count or 0) + 1,
            max_attempts=3,
            trigger=trigger,
            requested_by=requested_by,
            payload={"force": force},
            queued_at=utcnow(),
            started_at=utcnow(),
        )
        self.db.add(job)
        document.attempt_count = job.attempt_count
        document.processing_status = DocumentProcessingStatus.PROCESSING
        document.processing_stage = "queued"
        document.failure_code = None
        document.failure_message = None
        self._record_event(
            merchant_id,
            "document.processing.started",
            document.id,
            {"stage": "queued", "attempt": job.attempt_count},
        )
        try:
            if not document.storage_key:
                raise ValueError("missing_storage_key")
            job.stage = "classifying"
            document.processing_stage = "classifying"
            with storage.materialize(document.storage_key) as path:
                extraction = extract_document(path, document.mime_type, document.original_filename)
            classification = classify_document(
                extraction["text"], document.original_filename, extraction["tables"]
            )

            job.stage = "extracting_text"
            document.processing_stage = "extracting_text"

            job.stage = "extracting_tables"
            document.processing_stage = "extracting_tables"
            tables = extraction["tables"]

            job.stage = "extracting_fields"
            document.processing_stage = "extracting_fields"
            fields = extract_fields(
                extraction["text"], tables, extraction["blocks"], classification["normalized_type"]
            )

            job.stage = "normalizing"
            document.processing_stage = "normalizing"
            for field in fields:
                if field.get("amount_paise") is not None:
                    field["amount_paise"] = int(field["amount_paise"])

            job.stage = "validating"
            document.processing_stage = "validating"

            job.stage = "matching"
            document.processing_stage = "matching"
            matches = match_fields(self.db, merchant_id, fields)
            validations = self._build_validations(
                merchant_id,
                document,
                extraction["text"],
                classification,
                fields,
                matches,
                extraction,
            )

            job.stage = "chunking"
            document.processing_stage = "chunking"
            chunks: list[dict[str, Any]] = []
            for page in extraction["pages"]:
                text = str(page.get("text", ""))
                for offset in range(0, len(text), 900):
                    part = text[offset : offset + 900]
                    if not part.strip():
                        continue
                    chunks.append(
                        {
                            "chunk_id": f"chunk-{len(chunks) + 1}",
                            "page_number": page.get("page_number", 1),
                            "chunk_index": len(chunks),
                            "content": part,
                            "source_metadata": {
                                "extraction_method": page.get("extraction_method"),
                                "ocr_used": page.get("ocr_used", False),
                            },
                        }
                    )

            citations: list[dict[str, Any]] = []
            for block in extraction["blocks"][:60]:
                citations.append(
                    {
                        "citation_id": f"cite-{len(citations) + 1}",
                        "source": "document_block",
                        "page_number": block.get("page_number"),
                        "block_id": block.get("block_id"),
                        "table_id": None,
                        "row": None,
                        "column": None,
                        "excerpt": str(block.get("text", ""))[:240],
                    }
                )
            for table in tables[:20]:
                for row_index, row in enumerate(table.get("rows", [])[:5]):
                    citations.append(
                        {
                            "citation_id": f"cite-{len(citations) + 1}",
                            "source": "document_table",
                            "page_number": table.get("page_number"),
                            "block_id": None,
                            "table_id": table.get("table_id"),
                            "row": row_index + 1,
                            "column": None,
                            "excerpt": " | ".join(str(value) for value in row)[:240],
                        }
                    )

            evidence: list[dict[str, Any]] = []
            for field in fields:
                evidence.append(
                    {
                        "evidence_id": f"ev-{len(evidence) + 1}",
                        "kind": "extracted_field",
                        "name": field["name"],
                        "value": field.get("value"),
                        "amount_paise": field.get("amount_paise"),
                        "evidence_classification": field["evidence_classification"],
                        "citation": field.get("citation"),
                    }
                )
            for match in matches:
                evidence.append(
                    {
                        "evidence_id": f"ev-{len(evidence) + 1}",
                        "kind": "financial_match",
                        "name": match["entity_type"],
                        "value": match.get("entity_reference"),
                        "amount_paise": match.get("recorded_amount_paise"),
                        "evidence_classification": match["evidence_classification"],
                        "citation": match.get("citation"),
                    }
                )

            job.stage = "indexing"
            document.processing_stage = "indexing"
            self.db.execute(
                sa.delete(DocumentChunk).where(
                    DocumentChunk.merchant_id == merchant_id,
                    DocumentChunk.document_id == document.id,
                )
            )
            for chunk in chunks:
                self.db.add(
                    DocumentChunk(
                        id=new_id(),
                        merchant_id=merchant_id,
                        document_id=document.id,
                        page_number=int(chunk["page_number"]),
                        chunk_index=int(chunk["chunk_index"]),
                        content=chunk["content"],
                        source_metadata=chunk["source_metadata"],
                        embedding_model=None,
                    )
                )

            assistant_context = {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "generated_by": "deterministic_extraction_pipeline",
                "model": None,
                "document_id": document.id,
                "summary": {
                    "normalized_type": classification["normalized_type"],
                    "text_quality": extraction["text_quality"],
                    "field_count": len(fields),
                    "validation_count": len(validations),
                    "match_count": len(matches),
                },
                "fields": fields[:25],
                "matches": matches[:12],
                "validations": validations[:12],
                "citations": citations[:12],
                "limitations": [
                    "This is deterministic evidence context, not an AI-generated financial answer.",
                    "Extracted values do not modify authoritative financial records.",
                    "No embeddings, vector retrieval or RAG are used in Phase 18.",
                ],
            }
            fingerprint = hashlib.sha256(
                json.dumps(
                    {
                        "checksum": document.checksum,
                        "classification": classification,
                        "fields": fields,
                        "matches": matches,
                    },
                    sort_keys=True,
                    default=str,
                ).encode("utf-8")
            ).hexdigest()

            extraction_row = document.extraction
            if extraction_row is None:
                extraction_row = DocumentExtraction(
                    id=new_id(),
                    merchant_id=merchant_id,
                    document_id=document.id,
                )
                self.db.add(extraction_row)
            extraction_row.extraction_version = EXTRACTION_VERSION
            extraction_row.classifier_version = CLASSIFIER_VERSION
            extraction_row.matching_version = MATCHING_VERSION
            extraction_row.classification = classification
            extraction_row.extraction = {
                key: value
                for key, value in extraction.items()
                if key != "text"
            }
            extraction_row.pages = extraction["pages"]
            extraction_row.blocks = extraction["blocks"]
            extraction_row.tables = tables
            extraction_row.fields = fields
            extraction_row.validations = validations
            extraction_row.matches = matches
            extraction_row.evidence = evidence
            extraction_row.chunks = chunks
            extraction_row.citations = citations
            extraction_row.timeline = [
                {"stage": "uploaded", "status": "completed"},
                {"stage": "classifying", "status": "completed", "normalized_type": classification["normalized_type"]},
                {"stage": "extracting_text", "status": "completed", "method": extraction["method"]},
                {"stage": "extracting_tables", "status": "completed", "table_count": len(tables)},
                {"stage": "extracting_fields", "status": "completed", "field_count": len(fields)},
                {"stage": "validating", "status": "completed", "finding_count": len(validations)},
                {"stage": "matching", "status": "completed", "match_count": len(matches)},
                {"stage": "chunking", "status": "completed", "chunk_count": len(chunks)},
                {"stage": "indexing", "status": "completed"},
            ]
            extraction_row.assistant_context = assistant_context
            extraction_row.fingerprint = fingerprint

            document.document_type = DocumentType(classification["document_type"])
            document.normalized_type = classification["normalized_type"]
            document.classification_source = classification["source"]
            document.classification_confidence = classification["confidence"]
            document.classification_version = CLASSIFIER_VERSION
            document.ocr_engine = extraction["ocr_engine"]
            document.text_extraction_method = extraction["method"]
            document.text_quality = extraction["text_quality"]
            document.page_count = int(extraction["page_count"])
            document.extraction_version = EXTRACTION_VERSION
            document.matching_version = MATCHING_VERSION
            document.assistant_context_version = EXTRACTION_VERSION
            if document.period_start is None and fields:
                for field in fields:
                    if field.get("name") in {"settlement_date", "invoice_date", "statement_date"} and field.get("value"):
                        try:
                            document.period_start = datetime.strptime(str(field["value"]), "%Y-%m-%d").date()
                        except ValueError:
                            pass
                        break

            job.stage = "completed"
            job.status = "completed"
            job.completed_at = utcnow()
            document.processing_status = DocumentProcessingStatus.PROCESSED
            document.processing_stage = "completed"
            document.processed_at = utcnow()
            self._audit(
                merchant_id,
                document,
                "document.processing.completed",
                {
                    "field_count": len(fields),
                    "match_count": len(matches),
                    "validation_count": len(validations),
                    "fingerprint": fingerprint,
                },
                requested_by,
            )
            self._record_event(
                merchant_id,
                "document.processing.completed",
                document.id,
                {
                    "normalized_type": classification["normalized_type"],
                    "field_count": len(fields),
                    "match_count": len(matches),
                },
            )
            self.db.commit()
            return {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "document": document_out(document),
                "job": job_out(job),
                "already_processed": False,
            }
        except Exception as exc:
            self.db.rollback()
            job = self.db.merge(job)
            document = self._document(merchant_id, document_id)
            code = "processing_failed"
            message = str(exc)[:500]
            job.status = "failed"
            job.stage = "failed"
            job.failure_code = code
            job.failure_message = message
            job.completed_at = utcnow()
            document.processing_status = DocumentProcessingStatus.FAILED
            document.processing_stage = "failed"
            document.failure_code = code
            document.failure_message = message
            document.processed_at = utcnow()
            self._audit(
                merchant_id,
                document,
                "document.processing.failed",
                {"code": code, "message": message},
                requested_by,
            )
            self._record_event(
                merchant_id,
                "document.processing.failed",
                document.id,
                {"code": code, "message": message},
            )
            self.db.commit()
            return {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "document": document_out(document),
                "job": job_out(job),
                "already_processed": False,
            }

    def review(
        self,
        merchant_id: str,
        document_id: str,
        review_status: str,
        note: str | None,
        actor_label: str | None,
    ) -> dict[str, Any]:
        document = self._document(merchant_id, document_id)
        previous = document.review_status
        document.review_status = review_status
        document.reviewed_by = actor_label
        document.reviewed_at = utcnow()
        document.review_notes = note
        self.db.add(
            DocumentReviewEvent(
                id=new_id(),
                merchant_id=merchant_id,
                document_id=document.id,
                action="review_status_changed",
                from_status=previous,
                to_status=review_status,
                actor_label=actor_label or "unknown",
                note=note,
                payload={"from_status": previous, "to_status": review_status},
            )
        )
        self._audit(
            merchant_id,
            document,
            "document.reviewed",
            {"from_status": previous, "to_status": review_status, "note": note},
            actor_label,
        )
        self._record_event(
            merchant_id,
            "document.reviewed",
            document.id,
            {"from_status": previous, "to_status": review_status},
        )
        self.db.commit()
        return {"synthetic_data_notice": SYNTHETIC_DATA_NOTICE, "document": document_out(document)}

    def jobs(self, merchant_id: str, limit: int = 100) -> dict[str, Any]:
        rows = self.db.scalars(
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.merchant_id == merchant_id)
            .order_by(DocumentProcessingJob.queued_at.desc())
            .limit(limit)
        ).all()
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "items": [job_out(row) for row in rows],
        }

    def assistant_context(self, merchant_id: str, document_id: str) -> dict[str, Any]:
        document = self._document(merchant_id, document_id)
        extraction = document.extraction
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "document_id": document.id,
            "context": extraction.assistant_context if extraction else {},
            "citations": extraction.citations if extraction else [],
            "verified": False,
        }

    def export(
        self,
        merchant_id: str,
        export_format: str,
        document_id: str | None = None,
    ) -> tuple[bytes, str, str]:
        if export_format not in {"csv", "xlsx", "pdf"}:
            raise APIError(400, "invalid_export_format", "Supported formats are csv, xlsx and pdf.")
        if document_id:
            document = self._document(merchant_id, document_id)
            rows = [document_out(document)]
            title = f"Document evidence: {document.original_filename}"
        else:
            documents = self.db.scalars(
                select(Document).where(Document.merchant_id == merchant_id).order_by(Document.uploaded_at.desc())
            ).all()
            rows = [document_out(row) for row in documents]
            title = "Document intelligence library"
        columns = [
            {"key": "id", "label": "Document ID"},
            {"key": "original_filename", "label": "Filename"},
            {"key": "normalized_type", "label": "Type"},
            {"key": "processing_status", "label": "Status"},
            {"key": "review_status", "label": "Review"},
            {"key": "page_count", "label": "Pages"},
            {"key": "field_count", "label": "Fields"},
            {"key": "match_count", "label": "Matches"},
            {"key": "validation_count", "label": "Findings"},
            {"key": "uploaded_at", "label": "Uploaded"},
        ]
        payload = export_bytes(
            export_format,
            columns,
            rows,
            {
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "document_count": len(rows),
            },
            {"document_count": len(rows)},
            {
                "title": title,
                "extraction_version": EXTRACTION_VERSION,
                "classifier_version": CLASSIFIER_VERSION,
                "matching_version": MATCHING_VERSION,
            },
            {"start": "", "end": ""},
            rows,
            [],
            [
                "Extracted values are deterministic demonstrations and do not modify financial records.",
                "No Gemini, embeddings, vector retrieval or RAG are used.",
            ],
            title,
        )
        media_type = {
            "csv": "text/csv; charset=utf-8",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "pdf": "application/pdf",
        }[export_format]
        return payload, media_type, f"finsight-documents.{export_format}"

    def download(self, merchant_id: str, document_id: str) -> tuple[bytes, str, str]:
        document = self._document(merchant_id, document_id)
        if not document.storage_key:
            raise not_found("document file", document_id)
        content = storage.read_file(document.storage_key)
        return content, document.mime_type, storage.download_name(document.original_filename)

    def text(self, merchant_id: str, document_id: str) -> dict[str, Any]:
        document = self._document(merchant_id, document_id)
        extraction = extraction_out(document.extraction)
        return {
            "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            "document_id": document_id,
            "pages": extraction["pages"],
            "blocks": extraction["blocks"],
            "text": "\n".join(str(page.get("text", "")) for page in extraction["pages"]),
        }
