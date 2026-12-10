from datetime import date, datetime
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from app.schemas.financial_answer import FinancialFact

RAG_SYNTHETIC_NOTICE = (
    "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, "
    "do not create official records or execute transactions, and must never replace authoritative financial calculations."
)

RetrievalStrategy = Literal["auto", "exact", "keyword", "semantic", "hybrid"]
AnswerStatus = Literal[
    "supported",
    "partially_supported",
    "insufficient_evidence",
    "conflicting_evidence",
    "clarification_required",
    "provider_unavailable",
    "validation_failed",
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class KnowledgeSummaryOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    source_count: int
    chunk_count: int
    embedding_count: int
    pending_jobs: int
    failed_jobs: int
    verified_coverage: float
    stale_chunks: int
    embedding_model: str
    vector_dimension: int
    vector_backend: str
    retrieval_requests: int
    average_retrieval_ms: float
    citation_validation_rate: float
    index_storage_bytes: int
    app_version: str


class KnowledgeSourceOut(ORMModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    id: str
    source_type: str
    source_ref: str
    document_id: str | None
    title: str
    source_version: str
    period_start: date | None
    period_end: date | None
    currency: str
    content_checksum: str
    verification_status: str
    index_status: str
    availability: str
    chunk_count: int
    embedding_count: int
    last_indexed_at: datetime | None
    failure_code: str | None
    failure_message: str | None
    source_metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class KnowledgeSourceListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    items: list[KnowledgeSourceOut]
    total: int
    page: int
    page_size: int


class KnowledgeChunkOut(ORMModel):
    id: str
    source_id: str
    chunk_index: int
    content: str
    content_checksum: str
    source_metadata: dict[str, Any]
    financial_refs: list[str]
    period_start: date | None
    period_end: date | None
    currency: str
    verification_status: str
    source_authority: str
    untrusted: bool
    chunk_size: int
    embedding_status: str
    embedding_model: str | None = None
    embedding_dimension: int | None = None
    created_at: datetime


class KnowledgeChunkListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    items: list[KnowledgeChunkOut]
    total: int
    page: int
    page_size: int


class EmbeddingStatusOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    model: str
    version: str
    dimension: int
    vector_backend: str
    pgvector_available: bool
    completed: int
    pending: int
    failed: int
    cache_entries: int
    cache_hits: int
    cache_misses: int
    last_embedding_at: datetime | None
    provider_mode: str


class KnowledgeJobOut(ORMModel):
    id: str
    source_id: str | None
    status: str
    stage: str
    action: str
    progress_current: int
    progress_total: int
    attempt_count: int
    max_attempts: int
    requested_by: str | None
    cancel_requested: bool
    failure_code: str | None
    failure_message: str | None
    payload: dict[str, Any]
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class KnowledgeJobListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    items: list[KnowledgeJobOut]
    total: int
    page: int
    page_size: int


class RetrievalFiltersIn(BaseModel):
    source_type: str | None = None
    document_ref: str | None = None
    financial_ref: str | None = None
    verification_status: Literal["verified", "unverified", "any"] = "verified"
    period_start: date | None = None
    period_end: date | None = None
    currency: str = "INR"


class RetrievalRequestIn(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    strategy: RetrievalStrategy = "auto"
    top_k: int = Field(default=8, ge=1, le=25)
    filters: RetrievalFiltersIn = Field(default_factory=RetrievalFiltersIn)


class KnowledgeIndexRunIn(BaseModel):
    source_type: str | None = Field(default=None, max_length=40)
    limit: int = Field(default=80, ge=1, le=200)
    force: bool = False


class RAGEvaluationRunIn(BaseModel):
    strategy: RetrievalStrategy | None = None
    provider_mode: Literal["mock", "live"] = "mock"
    limit: int | None = Field(default=None, ge=1, le=50)


class CitationOut(BaseModel):
    evidence_id: str
    source_id: str
    source_type: str
    source_ref: str
    document_id: str | None
    page: int | None = None
    row: int | None = None
    worksheet: str | None = None
    source_url: str | None = None
    assertion: str | None = None


class EvidenceOut(BaseModel):
    evidence_id: str
    chunk_id: str
    source_id: str
    source_type: str
    source_ref: str
    title: str
    excerpt: str
    financial_refs: list[str]
    period_start: date | None
    period_end: date | None
    verification_status: str
    source_authority: str
    untrusted: bool
    score: float
    rank: int
    signals: dict[str, Any]
    citation: CitationOut


class ExactMatchOut(BaseModel):
    entity_type: str
    entity_id: str
    reference: str
    merchant_id: str
    fields: dict[str, Any]


class RetrievalOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    request_id: str
    question: str
    normalized_query: str
    intent: str
    strategy: str
    filters: dict[str, Any]
    evidence: list[EvidenceOut]
    exact_matches: list[ExactMatchOut]
    deterministic_tool_outputs: list[dict[str, Any]]
    candidate_count: int
    exact_count: int
    keyword_count: int
    vector_count: int
    selected_count: int
    duplicates_removed: int
    context_chars: int
    retrieval_ms: int
    trace: dict[str, Any]
    assistant_depth: Literal["auto", "concise", "detailed", "deep_analysis"] | None = Field(default=None, exclude=True)
    assistant_comparison_start: date | None = Field(default=None, exclude=True)
    assistant_facts: list[FinancialFact] = Field(default_factory=list, exclude=True)
    _assistant_cancelled: Callable[[], bool] = PrivateAttr(default_factory=lambda: lambda: False)


class RAGFinding(BaseModel):
    claim: str
    amount_paise: int | None = None
    financial_reference: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class RAGModelOutput(BaseModel):
    answer_status: AnswerStatus
    answer_summary: str
    detailed_explanation: str
    findings: list[RAGFinding] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class RAGQueryOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    request_id: str
    answer_status: str
    answer_summary: str
    detailed_explanation: str
    findings: list[RAGFinding]
    monetary_values: list[dict[str, Any]]
    financial_period: dict[str, Any]
    evidence_ids: list[str]
    calculation_refs: list[str]
    citations: list[CitationOut]
    missing_evidence: list[str]
    conflicts: list[str]
    data_cutoff: datetime
    retrieval_strategy: str
    retrieval_ms: int
    generation_ms: int
    provider_model: str | None
    suggested_followups: list[str]
    limitations: list[str]
    validation: dict[str, Any]


class RAGRequestOut(ORMModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    id: str
    question: str
    normalized_query: str
    intent: str
    strategy: str
    status: str
    filters: dict[str, Any]
    candidate_count: int
    selected_count: int
    duplicate_count: int
    context_chars: int
    retrieval_ms: int
    trace: dict[str, Any]
    created_at: datetime


class RAGRequestListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    items: list[RAGRequestOut]
    total: int
    page: int
    page_size: int


class RAGEvidenceListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    request_id: str
    items: list[EvidenceOut]
    total: int


class RAGAnswerOut(ORMModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    id: str
    request_id: str
    status: str
    provider_model: str | None
    prompt_version: str
    answer: dict[str, Any]
    validation: dict[str, Any]
    context_chars: int
    generation_ms: int
    token_usage: dict[str, Any]
    created_at: datetime


class RAGAnswerLookupOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    request_id: str
    available: bool
    answer: RAGAnswerOut | None = None


class RAGCapabilitiesOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    retrieval_strategies: list[str]
    provider_mode: str
    embedding_model: str
    embedding_dimension: int
    vector_backend: str
    prompt_version: str
    calculation_version: str
    read_only: bool
    mutations_enabled: bool
    limitations: list[str]


class EvaluationRunOut(ORMModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    id: str
    status: str
    strategy: str
    provider_mode: str
    question_count: int
    metrics: dict[str, Any]
    dataset_checksum: str
    requested_by: str | None
    failure_message: str | None
    completed_at: datetime | None
    created_at: datetime


class EvaluationRunListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    items: list[EvaluationRunOut]
    total: int
    page: int
    page_size: int


class EvaluationCaseOut(ORMModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    id: str
    run_id: str
    question: str
    category: str
    expected: dict[str, Any]
    actual: dict[str, Any]
    metrics: dict[str, Any]
    passed: bool
    created_at: datetime


class EvaluationCaseListOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    run_id: str
    items: list[EvaluationCaseOut]
    total: int
    page: int
    page_size: int


class RAGDiagnosticsOut(BaseModel):
    notice: str = RAG_SYNTHETIC_NOTICE
    vector_backend: str
    pgvector_available: bool
    embedding_model: str
    vector_dimension: int
    chunking_version: str
    prompt_version: str
    calculation_version: str
    retrieval_requests: int
    average_retrieval_ms: float
    average_context_chars: int
    citation_validation_rate: float
    failed_indexing_jobs: int
    provider_mode: str
    limitations: list[str]
