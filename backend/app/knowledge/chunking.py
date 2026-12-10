from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import DataSource
from app.models.document import Document, DocumentChunk, DocumentExtraction
from app.models.reconciliation import ReconciliationRun
from app.models.settlement import Settlement

CHUNKING_VERSION = "phase20-chunk-v1"
CHUNK_SIZE = 1400
CHUNK_OVERLAP = 160
REFERENCE_PATTERN = re.compile(
    r"\b(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|"
    r"(?:sim_pay|pay|settle|inv|refund|rpt|doc|recon)_[A-Za-z0-9_-]{4,}|"
    r"(?:SET|SIMSET|SIMUTR|SIMPAY|UTR|INV|RCP|TDS|RPT|E2E|RFND|GENRFND)-[A-Za-z0-9_-]{3,})\b",
    re.IGNORECASE,
)


def extract_financial_refs(content: str) -> list[str]:
    return sorted(set(match.group(0) for match in REFERENCE_PATTERN.finditer(content)))


def _metadata_prefix(metadata: dict[str, Any]) -> str:
    labels: list[str] = []
    for key in ("section", "table_header", "worksheet", "page", "row", "evidence_id"):
        value = metadata.get(key)
        if value not in (None, ""):
            labels.append(f"{key}={value}")
    return " | ".join(labels)


def _split_content(content: str) -> list[str]:
    if len(content) <= CHUNK_SIZE:
        return [content]
    paragraphs = [line.strip() for line in content.splitlines() if line.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= CHUNK_SIZE:
            current = candidate
            continue
        if current:
            chunks.append(current)
            tail = current[-CHUNK_OVERLAP:] if CHUNK_OVERLAP else ""
            current = f"{tail}\n{paragraph}".strip()
        else:
            pieces = [paragraph[index : index + CHUNK_SIZE] for index in range(0, len(paragraph), CHUNK_SIZE)]
            chunks.extend(pieces[:-1])
            current = pieces[-1]
    if current:
        chunks.append(current)
    return chunks


def _chunk_payload(
    *,
    source_id: str,
    merchant_id: str,
    index: int,
    content: str,
    metadata: dict[str, Any],
    period_start: date | None,
    period_end: date | None,
    currency: str,
    verification_status: str,
    source_authority: str,
    untrusted: bool,
) -> dict[str, Any]:
    financial_refs = set(extract_financial_refs(content))
    financial_refs.update(extract_financial_refs(" ".join(str(value) for value in metadata.values())))
    return {
        "id": "",
        "merchant_id": merchant_id,
        "source_id": source_id,
        "chunk_index": index,
        "content": content,
        "source_metadata": metadata,
        "financial_refs": sorted(financial_refs),
        "period_start": period_start,
        "period_end": period_end,
        "currency": currency,
        "verification_status": verification_status,
        "source_authority": source_authority,
        "untrusted": untrusted,
        "chunk_size": len(content),
    }


def build_document_chunks(db: Session, merchant_id: str, document_id: str) -> list[dict[str, Any]]:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.merchant_id == merchant_id)
    )
    if document is None:
        return []
    extraction = db.scalar(
        select(DocumentExtraction).where(
            DocumentExtraction.document_id == document_id,
            DocumentExtraction.merchant_id == merchant_id,
        )
    )
    evidence_by_page: dict[int, list[str]] = {}
    if extraction is not None:
        for item in extraction.evidence or []:
            if not isinstance(item, dict):
                continue
            page = int(item.get("page") or item.get("page_number") or 0)
            evidence_id = str(item.get("id") or item.get("evidence_id") or "")
            if page and evidence_id:
                evidence_by_page.setdefault(page, []).append(evidence_id)
    rows = db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id, DocumentChunk.merchant_id == merchant_id)
        .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)
    ).all()
    payloads: list[dict[str, Any]] = []
    for row in rows:
        metadata = dict(row.source_metadata or {})
        metadata.setdefault("page", row.page_number)
        metadata.setdefault("chunk_index", row.chunk_index)
        metadata.setdefault("document_version", document.version)
        evidence_ids = evidence_by_page.get(row.page_number, [])
        if evidence_ids:
            metadata["evidence_ids"] = evidence_ids[:20]
        prefix = _metadata_prefix(metadata)
        text = f"{prefix}\n{row.content}" if prefix else row.content
        for piece in _split_content(text):
            payloads.append(
                _chunk_payload(
                    source_id="",
                    merchant_id=merchant_id,
                    index=len(payloads),
                    content=piece,
                    metadata=metadata,
                    period_start=document.period_start,
                    period_end=document.period_end,
                    currency=document.currency,
                    verification_status="verified" if document.review_status == "approved" else "unverified",
                    source_authority="document_recorded",
                    untrusted=True,
                )
            )
    return payloads


def select_settlement_coverage(rows: list[Settlement], limit: int) -> list[Settlement]:
    if limit <= 0:
        return []
    if len(rows) <= limit:
        return rows
    buckets: dict[str, list[Settlement]] = {}
    for row in rows:
        key = row.settlement_date.astimezone(timezone.utc).strftime("%Y-%m")
        buckets.setdefault(key, []).append(row)
    selected: list[Settlement] = []
    keys = sorted(buckets, reverse=True)
    while len(selected) < limit and any(buckets.values()):
        progressed = False
        for key in keys:
            bucket = buckets[key]
            if bucket and len(selected) < limit:
                selected.append(bucket.pop(0))
                progressed = True
        if not progressed:
            break
    return selected


def build_settlement_chunks(db: Session, merchant_id: str, limit: int = 40) -> list[dict[str, Any]]:
    rows = list(
        db.scalars(
            select(Settlement)
            .where(Settlement.merchant_id == merchant_id)
            .order_by((Settlement.data_source == DataSource.SEEDED).desc(), Settlement.settlement_date.desc())
        ).all()
    )
    rows = select_settlement_coverage(rows, limit)
    payloads: list[dict[str, Any]] = []
    for row in rows:
        occurred = row.settlement_date.astimezone(timezone.utc).date()
        variance = row.actual_payout_paise - row.expected_payout_paise
        content = (
            f"Settlement {row.settlement_reference} dated {occurred.isoformat()} with status {row.settlement_status.value}. "
            f"Gross {row.gross_amount_paise} paise, refund deductions {row.refund_amount_paise} paise, "
            f"processing fees {row.fee_amount_paise} paise, GST on fees {row.gst_amount_paise} paise, "
            f"adjustments {row.adjustment_amount_paise} paise, expected payout {row.expected_payout_paise} paise "
            f"and actual payout {row.actual_payout_paise} paise. Variance {variance} paise. "
            f"UTR {row.utr_reference or 'not_recorded'}."
        )
        metadata = {
            "settlement_reference": row.settlement_reference,
            "settlement_id": row.id,
            "utr_reference": row.utr_reference,
            "authority": "authoritative_database_record",
        }
        payloads.append(
            _chunk_payload(
                source_id="",
                merchant_id=merchant_id,
                index=len(payloads),
                content=content,
                metadata=metadata,
                period_start=occurred,
                period_end=occurred,
                currency="INR",
                verification_status="verified",
                source_authority="authoritative_database_record",
                untrusted=False,
            )
        )
    return payloads


def build_reconciliation_chunks(db: Session, merchant_id: str, limit: int = 25) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ReconciliationRun)
        .where(ReconciliationRun.merchant_id == merchant_id)
        .order_by(ReconciliationRun.created_at.desc())
        .limit(limit)
    ).all()
    payloads: list[dict[str, Any]] = []
    for row in rows:
        content = (
            f"Reconciliation {row.reconciliation_reference} covered {row.period_start.date().isoformat()} to "
            f"{row.period_end.date().isoformat()}. Expected {row.expected_amount_paise} paise, actual "
            f"{row.actual_amount_paise} paise, difference {row.difference_paise} paise, "
            f"{row.discrepancy_count} discrepancies among {row.results_count} results. "
            f"Status {row.run_status.value}; calculation version {row.calculation_version}."
        )
        metadata = {
            "reconciliation_reference": row.reconciliation_reference,
            "reconciliation_id": row.id,
            "calculation_version": row.calculation_version,
            "authority": "deterministic_calculation",
        }
        payloads.append(
            _chunk_payload(
                source_id="",
                merchant_id=merchant_id,
                index=len(payloads),
                content=content,
                metadata=metadata,
                period_start=row.period_start.date(),
                period_end=row.period_end.date(),
                currency="INR",
                verification_status="verified",
                source_authority="deterministic_calculation",
                untrusted=False,
            )
        )
    return payloads
