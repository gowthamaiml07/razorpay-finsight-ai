from __future__ import annotations

import math
import re
import time
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai.gemini import GeminiError
from app.ai.tools import CALCULATION_VERSION, ToolValidationError, execute_tool
from app.core.config import settings
from app.core.enums import DocumentProcessingStatus
from app.knowledge.chunking import extract_financial_refs
from app.knowledge.embedding import get_embedding_service
from app.models.common import new_id
from app.models.document import Document
from app.models.invoice import Invoice
from app.models.knowledge import (
    KnowledgeChunk,
    KnowledgeEmbedding,
    KnowledgeSource,
    RAGRetrievalRequest,
    RAGRetrievalResult,
)
from app.models.reconciliation import ReconciliationRun
from app.models.refund import Refund
from app.models.settlement import Settlement
from app.models.transaction import Transaction
from app.schemas.rag import (
    CitationOut,
    ExactMatchOut,
    EvidenceOut,
    RetrievalFiltersIn,
    RetrievalOut,
    RetrievalRequestIn,
)

MAX_EXCERPT_CHARS = 900
STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in",
        "is", "it", "of", "on", "or", "show", "the", "to", "was", "were", "what", "why",
    }
)


def normalize_query(question: str) -> str:
    collapsed = " ".join(str(question or "").lower().split())
    return re.sub(r"[^\w\s_-]", " ", collapsed).strip()


def tokenize(question: str) -> list[str]:
    return [token for token in re.findall(r"[a-z0-9_-]+", normalize_query(question)) if token not in STOPWORDS]


def detect_intent(question: str) -> str:
    lowered = normalize_query(question)
    rules = (
        ("refund", ("refund", "return", "chargeback")),
        ("document", ("document", "uploaded", "ocr", "attachment")),
        ("processing_fees", ("fee", "gst", "processing")),
        ("reconciliation", ("reconcil", "mismatch", "reconciliation")),
        ("settlement", ("settlement", "payout", "utr", "settled")),
        ("reconciliation", ("discrepancy", "variance")),
        ("invoice", ("invoice", "billing", "tax invoice")),
        ("transaction", ("payment", "transaction", "captured", "failed")),
    )
    for intent, terms in rules:
        if any(term in lowered for term in terms):
            return intent
    return "general"


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


class RAGRetrievalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.embeddings = get_embedding_service(db)

    def retrieve(self, merchant_id: str, user_id: str, payload: RetrievalRequestIn) -> RetrievalOut:
        started = time.monotonic()
        normalized_query = normalize_query(payload.question)
        intent = detect_intent(payload.question)
        question_refs = set(extract_financial_refs(payload.question))
        filters = payload.filters.model_copy(deep=True)
        if not filters.source_type:
            filters.source_type = self._default_source_type(intent)
        strategy = self._resolve_strategy(payload.strategy, filters)

        exact_matches = self._exact_matches(merchant_id, question_refs, intent)
        tool_outputs = self._tool_outputs(merchant_id, exact_matches, intent)
        candidates, candidate_count = self._candidate_chunks(merchant_id, filters, normalized_query, question_refs)
        keyword_scores = self._keyword_scores(candidates, payload.question, question_refs)
        vector_scores, semantic_trace = self._vector_scores(candidates, payload.question, strategy)

        scored: list[dict[str, Any]] = []
        for row in candidates:
            chunk, source, embedding = row
            metadata = dict(chunk.source_metadata or {})
            chunk_refs = set(chunk.financial_refs or [])
            exact_overlap = len(question_refs & chunk_refs)
            keyword = keyword_scores.get(chunk.id, 0.0)
            vector = vector_scores.get(chunk.id, 0.0)
            score = round(keyword * 0.45 + vector * 0.40 + min(exact_overlap, 3) * 0.10, 6)
            if score <= 0:
                if not filters.document_ref or source.document_id != filters.document_ref:
                    continue
                score = 0.01
            scored.append(
                {
                    "chunk": chunk,
                    "source": source,
                    "embedding": embedding,
                    "metadata": metadata,
                    "keyword": round(keyword, 6),
                    "vector": round(vector, 6),
                    "exact_overlap": exact_overlap,
                    "score": score,
                }
            )
        scored.sort(key=lambda item: (item["score"], item["keyword"], item["vector"]), reverse=True)

        selected: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for item in scored:
            chunk: KnowledgeChunk = item["chunk"]
            dedupe_key = (item["source"].source_ref, chunk.content_checksum)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            selected.append(item)
            if len(selected) >= payload.top_k:
                break
        duplicates_removed = len(scored) - len(selected)

        request = RAGRetrievalRequest(
            id=new_id(),
            merchant_id=merchant_id,
            user_id=user_id,
            question=payload.question,
            normalized_query=normalized_query,
            intent=intent,
            strategy=strategy,
            filters=filters.model_dump(mode="json"),
            status="completed",
            candidate_count=candidate_count,
            exact_count=len(exact_matches),
            keyword_count=sum(1 for item in scored if item["keyword"] > 0),
            vector_count=sum(1 for item in scored if item["vector"] > 0),
            selected_count=len(selected),
            duplicate_count=duplicates_removed,
            context_chars=0,
            retrieval_ms=0,
            trace={},
        )
        self.db.add(request)
        self.db.flush()

        evidence: list[EvidenceOut] = []
        context_chars = 0
        for rank, item in enumerate(selected, start=1):
            chunk: KnowledgeChunk = item["chunk"]
            source: KnowledgeSource = item["source"]
            metadata = item["metadata"]
            excerpt = chunk.content[:MAX_EXCERPT_CHARS]
            context_chars += len(excerpt)
            evidence_id = str(metadata.get("evidence_id") or f"chunk:{chunk.id}")
            signals = {
                "keyword_score": item["keyword"],
                "vector_score": item["vector"],
                "exact_reference_overlap": item["exact_overlap"],
                "fused_score": item["score"],
                "verified": chunk.verification_status == "verified",
                "untrusted": bool(chunk.untrusted),
                "source_authority": chunk.source_authority,
            }
            citation = CitationOut(
                evidence_id=evidence_id,
                source_id=source.id,
                source_type=source.source_type,
                source_ref=source.source_ref,
                document_id=source.document_id,
                page=int(metadata["page"]) if str(metadata.get("page", "")).isdigit() else None,
                row=int(metadata["row"]) if str(metadata.get("row", "")).isdigit() else None,
                worksheet=metadata.get("worksheet"),
                source_url=metadata.get("source_url") or self._source_url(source),
                assertion=excerpt[:240],
            )
            signals.update(
                {
                    "evidence_id": evidence_id,
                    "excerpt": excerpt,
                    "citation": citation.model_dump(mode="json"),
                    "source_id": source.id,
                    "source_type": source.source_type,
                    "source_ref": source.source_ref,
                    "title": source.title,
                    "period_start": chunk.period_start.isoformat() if chunk.period_start else None,
                    "period_end": chunk.period_end.isoformat() if chunk.period_end else None,
                    "verification_status": chunk.verification_status,
                }
            )
            evidence.append(
                EvidenceOut(
                    evidence_id=evidence_id,
                    chunk_id=chunk.id,
                    source_id=source.id,
                    source_type=source.source_type,
                    source_ref=source.source_ref,
                    title=source.title,
                    excerpt=excerpt,
                    financial_refs=list(chunk.financial_refs or []),
                    period_start=chunk.period_start,
                    period_end=chunk.period_end,
                    verification_status=chunk.verification_status,
                    source_authority=chunk.source_authority,
                    untrusted=bool(chunk.untrusted),
                    score=item["score"],
                    rank=rank,
                    signals=signals,
                    citation=citation,
                )
            )
            self.db.add(
                RAGRetrievalResult(
                    id=new_id(),
                    merchant_id=merchant_id,
                    request_id=request.id,
                    chunk_id=chunk.id,
                    exact_ref=next(iter(question_refs & set(chunk.financial_refs or [])), None),
                    rank=rank,
                    score=float(item["score"]),
                    signals=signals,
                    included=True,
                    reason="fused_hybrid_score",
                )
            )

        elapsed_ms = int((time.monotonic() - started) * 1000)
        trace = {
            "intent": intent,
            "strategy": strategy,
            "tokens": tokenize(payload.question),
            "question_refs": sorted(question_refs),
            "filters": filters.model_dump(mode="json"),
            "exact_match_types": sorted({item.entity_type for item in exact_matches}),
            "tool_names": [item["tool"] for item in tool_outputs],
            "semantic": semantic_trace,
            "dedupe_keys": len(seen),
            "calculation_version": CALCULATION_VERSION,
        }
        request.context_chars = context_chars
        request.retrieval_ms = elapsed_ms
        request.trace = trace
        self.db.commit()
        return RetrievalOut(
            request_id=request.id,
            question=payload.question,
            normalized_query=normalized_query,
            intent=intent,
            strategy=strategy,
            filters=filters.model_dump(mode="json"),
            evidence=evidence,
            exact_matches=exact_matches,
            deterministic_tool_outputs=tool_outputs,
            candidate_count=candidate_count,
            exact_count=len(exact_matches),
            keyword_count=request.keyword_count,
            vector_count=request.vector_count,
            selected_count=len(selected),
            duplicates_removed=duplicates_removed,
            context_chars=context_chars,
            retrieval_ms=elapsed_ms,
            trace=trace,
        )

    def _resolve_strategy(self, requested: str, filters: RetrievalFiltersIn) -> str:
        if requested == "auto":
            return "hybrid" if settings.gemini_configured else "keyword"
        if requested == "semantic" and not settings.gemini_configured:
            return "keyword"
        return requested

    def _default_source_type(self, intent: str) -> str | None:
        return {
            "settlement": "settlement_summary",
            "processing_fees": "settlement_summary",
            "reconciliation": "reconciliation_explanation",
            "document": "document",
        }.get(intent)

    def _source_url(self, source: KnowledgeSource) -> str:
        if source.source_type == "document" and source.document_id:
            return f"/documents/{source.document_id}"
        if source.source_type == "settlement_summary":
            return "/settlements"
        if source.source_type == "reconciliation_explanation":
            return "/reconciliation"
        return "/knowledge"

    def _exact_matches(
        self, merchant_id: str, refs: set[str], intent: str
    ) -> list[ExactMatchOut]:
        if not refs:
            return []
        ordered = sorted(refs)
        matches: list[ExactMatchOut] = []
        for reference in ordered[:8]:
            transaction = self.db.scalar(
                select(Transaction).where(
                    Transaction.merchant_id == merchant_id,
                    or_(Transaction.id == reference, Transaction.payment_id == reference),
                )
            )
            if transaction is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="transaction",
                        entity_id=transaction.id,
                        reference=transaction.payment_id,
                        merchant_id=merchant_id,
                        fields={
                            "amount_paise": int(transaction.amount_paise or 0),
                            "currency": transaction.currency,
                            "status": self._enum_value(transaction.payment_status),
                        },
                    )
                )
            settlement = self.db.scalar(
                select(Settlement).where(
                    Settlement.merchant_id == merchant_id,
                    or_(
                        Settlement.id == reference,
                        Settlement.settlement_reference == reference,
                        Settlement.utr_reference == reference,
                    ),
                )
            )
            if settlement is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="settlement",
                        entity_id=settlement.id,
                        reference=settlement.settlement_reference,
                        merchant_id=merchant_id,
                        fields={
                            "expected_payout_paise": int(settlement.expected_payout_paise or 0),
                            "actual_payout_paise": int(settlement.actual_payout_paise or 0),
                            "status": self._enum_value(settlement.settlement_status),
                        },
                    )
                )
            refund = self.db.scalar(
                select(Refund).where(
                    Refund.merchant_id == merchant_id,
                    or_(Refund.id == reference, Refund.refund_reference == reference),
                )
            )
            if refund is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="refund",
                        entity_id=refund.id,
                        reference=refund.refund_reference,
                        merchant_id=merchant_id,
                        fields={
                            "amount_paise": int(refund.amount_paise or 0),
                            "status": self._enum_value(refund.refund_status),
                        },
                    )
                )
            invoice = self.db.scalar(
                select(Invoice).where(
                    Invoice.merchant_id == merchant_id,
                    or_(Invoice.id == reference, Invoice.invoice_number == reference),
                )
            )
            if invoice is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="invoice",
                        entity_id=invoice.id,
                        reference=invoice.invoice_number,
                        merchant_id=merchant_id,
                        fields={"total_amount_paise": int(invoice.total_amount_paise or 0)},
                    )
                )
            run = self.db.scalar(
                select(ReconciliationRun).where(
                    ReconciliationRun.merchant_id == merchant_id,
                    or_(
                        ReconciliationRun.id == reference,
                        ReconciliationRun.reconciliation_reference == reference,
                    ),
                )
            )
            if run is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="reconciliation_run",
                        entity_id=run.id,
                        reference=run.reconciliation_reference,
                        merchant_id=merchant_id,
                        fields={
                            "difference_paise": int(run.difference_paise or 0),
                            "discrepancy_count": int(run.discrepancy_count or 0),
                        },
                    )
                )
            document = self.db.scalar(
                select(Document).where(
                    Document.merchant_id == merchant_id,
                    Document.processing_status == DocumentProcessingStatus.PROCESSED,
                    or_(Document.id == reference, Document.original_filename == reference),
                )
            )
            if document is not None:
                matches.append(
                    ExactMatchOut(
                        entity_type="document",
                        entity_id=document.id,
                        reference=document.original_filename,
                        merchant_id=merchant_id,
                        fields={
                            "document_type": self._enum_value(document.document_type),
                            "checksum": document.checksum,
                        },
                    )
                )
        return matches[:10]

    @staticmethod
    def _enum_value(value: Any) -> str:
        return str(value.value if hasattr(value, "value") else value)

    def _tool_outputs(
        self, merchant_id: str, matches: list[ExactMatchOut], intent: str
    ) -> list[dict[str, Any]]:
        calls: list[tuple[str, dict[str, str]]] = []
        for match in matches:
            if match.entity_type == "transaction":
                calls.append(("get_transaction_details", {"transaction_id": match.entity_id}))
            elif match.entity_type == "settlement":
                calls.append(("get_settlement_breakdown", {"settlement_id": match.entity_id}))
            elif match.entity_type == "refund":
                calls.append(("get_refund_details", {"refund_id": match.entity_id}))
            elif match.entity_type == "invoice":
                calls.append(("get_invoice_details", {"invoice_id": match.entity_id}))
            elif match.entity_type == "document":
                calls.append(("get_document_evidence", {"document_id": match.entity_id}))
        if not calls and intent in {"settlement", "reconciliation", "processing_fees"}:
            calls.append(("compare_payout_periods", {}))
        outputs: list[dict[str, Any]] = []
        for name, arguments in calls[:4]:
            started = time.monotonic()
            try:
                result = execute_tool(self.db, merchant_id, name, arguments)
                outputs.append(
                    {
                        "tool": name,
                        "arguments": arguments,
                        "result": result,
                        "calculation_version": CALCULATION_VERSION,
                        "duration_ms": int((time.monotonic() - started) * 1000),
                        "status": "completed",
                    }
                )
            except (ToolValidationError, ValueError):
                outputs.append(
                    {
                        "tool": name,
                        "arguments": arguments,
                        "result": {},
                        "calculation_version": CALCULATION_VERSION,
                        "duration_ms": int((time.monotonic() - started) * 1000),
                        "status": "invalid_arguments",
                    }
                )
        return outputs

    def _candidate_chunks(
        self,
        merchant_id: str,
        filters: RetrievalFiltersIn,
        normalized_query: str,
        refs: set[str],
    ) -> tuple[list[tuple[KnowledgeChunk, KnowledgeSource, KnowledgeEmbedding | None]], int]:
        statement = (
            select(KnowledgeChunk, KnowledgeSource, KnowledgeEmbedding)
            .join(
                KnowledgeSource,
                (KnowledgeChunk.source_id == KnowledgeSource.id)
                & (KnowledgeChunk.merchant_id == KnowledgeSource.merchant_id),
            )
            .outerjoin(
                KnowledgeEmbedding,
                (KnowledgeEmbedding.chunk_id == KnowledgeChunk.id)
                & (KnowledgeEmbedding.merchant_id == KnowledgeChunk.merchant_id)
                & (KnowledgeEmbedding.status == "completed"),
            )
            .where(
                KnowledgeChunk.merchant_id == merchant_id,
                KnowledgeSource.availability == "active",
                KnowledgeSource.index_status == "completed",
                KnowledgeChunk.currency == filters.currency,
                or_(KnowledgeEmbedding.id.is_not(None), KnowledgeSource.source_metadata["keyword_only"].as_boolean().is_(True)),
            )
        )
        if filters.source_type:
            statement = statement.where(KnowledgeSource.source_type == filters.source_type)
        if filters.document_ref:
            statement = statement.where(
                or_(
                    KnowledgeSource.source_ref == filters.document_ref,
                    KnowledgeSource.document_id == filters.document_ref,
                    KnowledgeSource.title.ilike(f"%{filters.document_ref}%"),
                )
            )
        if filters.verification_status == "verified":
            statement = statement.where(KnowledgeChunk.verification_status == "verified")
        elif filters.verification_status == "unverified":
            statement = statement.where(KnowledgeChunk.verification_status == "unverified")
        if filters.period_start:
            statement = statement.where(
                or_(KnowledgeChunk.period_end.is_(None), KnowledgeChunk.period_end >= filters.period_start)
            )
        if filters.period_end:
            statement = statement.where(
                or_(KnowledgeChunk.period_start.is_(None), KnowledgeChunk.period_start <= filters.period_end)
            )
        if filters.financial_ref or refs:
            target_refs = sorted(refs | ({filters.financial_ref} if filters.financial_ref else set()))
            json_conditions = [KnowledgeChunk.financial_refs.op("?")(value) for value in target_refs]
            if json_conditions:
                statement = statement.where(or_(*json_conditions))
        rows = list(
            self.db.execute(
                statement.order_by(KnowledgeChunk.created_at.desc()).limit(settings.rag_max_candidates)
            ).all()
        )
        return rows, len(rows)

    def _keyword_scores(
        self,
        candidates: list[tuple[KnowledgeChunk, KnowledgeSource, KnowledgeEmbedding | None]],
        question: str,
        refs: set[str],
    ) -> dict[str, float]:
        if not candidates:
            return {}
        tokens = [token for token in tokenize(question) if len(token) > 2]
        scores: dict[str, float] = {}
        for chunk, source, _ in candidates:
            content = chunk.content.lower()
            metadata_text = " ".join(str(value) for value in (chunk.source_metadata or {}).values()).lower()
            haystack = f"{content} {metadata_text} {source.title.lower()}"
            matches = sum(1 for token in tokens if token in haystack)
            coverage = matches / len(tokens) if tokens else 0.0
            overlap = len(refs & set(chunk.financial_refs or []))
            scores[chunk.id] = min(1.0, coverage * 0.85 + min(overlap, 3) * 0.25)
        return scores

    def _vector_scores(
        self,
        candidates: list[tuple[KnowledgeChunk, KnowledgeSource, KnowledgeEmbedding | None]],
        question: str,
        strategy: str,
    ) -> tuple[dict[str, float], dict[str, Any]]:
        if strategy not in {"semantic", "hybrid"} or not any(embedding is not None for _, _, embedding in candidates):
            return {}, {"used": False, "reason": "keyword_or_exact_strategy"}
        if not settings.gemini_configured:
            return {}, {"used": False, "reason": "gemini_not_configured"}
        try:
            query_result = self.embeddings.embed_texts([normalize_query(question)], purpose="query")[0]
        except GeminiError as exc:
            return {}, {"used": False, "reason": exc.category}
        query_vector = query_result["vector"]
        scores: dict[str, float] = {}
        for chunk, _, embedding in candidates:
            if embedding is None:
                continue
            stored = embedding.vector or []
            if len(stored) != len(query_vector):
                continue
            value = cosine_similarity(query_vector, [float(item) for item in stored])
            scores[chunk.id] = max(0.0, value)
        return scores, {
            "used": True,
            "model": query_result["model"],
            "version": query_result["version"],
            "dimension": int(query_result["dimension"]),
            "backend": "python_cosine_fallback",
        }
