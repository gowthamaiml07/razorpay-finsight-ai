from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AI_SYNTHETIC_NOTICE = (
    "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, "
    "do not execute transactions or create official records, and must never replace "
    "authoritative financial calculations."
)

AICategory = Literal["financial_question", "payout_explanation", "document_analysis", "general"]
AIStatus = Literal["completed", "failed", "cancelled", "insufficient_evidence", "provider_error", "rate_limited", "timeout"]


class AIModelOut(BaseModel):
    id: str
    display_name: str
    input_token_limit: int
    output_token_limit: int
    capabilities: list[str]
    available: bool


class AICapabilitiesOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    text: bool = True
    structured_output: bool = True
    streaming: bool = True
    function_calling: bool = True
    multimodal_documents: bool = True
    embeddings: bool = False
    full_rag: bool = False
    official_tax_filing: bool = False
    real_payment_execution: bool = False


class AIStatusOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    configured: bool
    state: str
    provider: str = "Google Gemini"
    selected_model: str
    embedding_model: str
    sdk_version: str
    models_available: int
    streaming_enabled: bool
    tool_calling_enabled: bool
    mfa_available: bool = False
    checked_at: datetime


class AIConnectionTestOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    success: bool
    model: str
    latency_ms: int
    structured_output_valid: bool
    streaming_available: bool
    capabilities: AICapabilitiesOut
    limitations: list[str]
    checked_at: datetime


class AIConfigurationPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    model_id: str | None = Field(default=None, max_length=80)
    temperature: float | None = Field(default=None, ge=0, le=1)
    max_output_tokens: int | None = Field(default=None, ge=128, le=32768)
    evidence_limit: int | None = Field(default=None, ge=1, le=20)
    tools_enabled: bool | None = None
    document_analysis_enabled: bool | None = None
    streaming_enabled: bool | None = None
    prompt_version: str | None = Field(default=None, max_length=40)


class AIConfigurationOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    enabled: bool
    model_id: str
    temperature: float
    max_output_tokens: int
    evidence_limit: int
    tools_enabled: bool
    document_analysis_enabled: bool
    streaming_enabled: bool
    prompt_version: str
    updated_at: datetime | None
    effective_source: Literal["database", "environment"]


class AIGenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=3, max_length=12000)
    category: AICategory | None = None
    document_id: str | None = Field(default=None, max_length=36)
    requested_model: str | None = Field(default=None, max_length=80)


class AIEvidenceRefOut(BaseModel):
    ref: str
    kind: str
    label: str
    source_path: str
    record_id: str | None = None
    verified: bool = False
    amount_paise: int | None = None
    description: str


class AICalculationEntryOut(BaseModel):
    label: str
    value_paise: int
    calculation: str
    source_refs: list[str]


class AICalculationTraceOut(BaseModel):
    calculation_version: str
    authority: Literal["PostgreSQL"] = "PostgreSQL"
    entries: list[AICalculationEntryOut]
    residual_paise: int | None = None
    limitations: list[str]


class AIUsageOut(BaseModel):
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    tokens_estimated: bool


class AIResponseOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    request_id: str
    status: AIStatus
    category: AICategory
    model_id: str
    generated_explanation: str
    generated_explanation_authoritative: bool = False
    financial_claims: list[dict[str, Any]]
    calculation_trace: AICalculationTraceOut
    evidence: list[AIEvidenceRefOut]
    evidence_status: Literal["verified", "insufficient", "unverified"]
    limitations: list[str]
    unsupported_claims_removed: list[str]
    usage: AIUsageOut
    prompt_version: str
    latency_ms: int
    checked_at: datetime
    guard: dict[str, Any] | None = None


class AIStreamEventOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    event: Literal["started", "delta", "completed", "error"]
    request_id: str
    text: str = ""
    status: AIStatus | None = None
    error_category: str | None = None
    guard: dict[str, Any] | None = None


class AIRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    status: str
    model_id: str
    input_chars: int
    output_chars: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    duration_ms: int
    tool_calls: int
    retries: int
    error_category: str | None
    created_at: datetime
    completed_at: datetime | None


class AIRequestListOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    items: list[AIRequestOut]
    total: int
    page: int
    page_size: int


class AIUsageSummaryOut(BaseModel):
    request_count: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    average_latency_ms: int
    tool_calls: int
    failed_requests: int


class AIUsageOutReport(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    summary: AIUsageSummaryOut
    trend: list[dict[str, Any]]
    by_model: list[dict[str, Any]]
    by_category: list[dict[str, Any]]
    cost_estimate: dict[str, Any]
    checked_at: datetime


class AIDiagnosticsOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    provider: str = "Google Gemini"
    configured: bool
    sdk_version: str
    selected_model: str
    request_limits: dict[str, Any]
    rate_limits: dict[str, Any]
    cache: dict[str, Any]
    concurrency: dict[str, Any]
    error_counts: dict[str, int]
    privacy: dict[str, Any]
    checked_at: datetime


class AIToolOut(BaseModel):
    name: str
    description: str
    permission: str
    mutates_financial_records: bool = False
    accepts_merchant_id: bool = False


class AIToolListOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    tools: list[AIToolOut]
    calculation_version: str


class AIDocumentCandidateOut(BaseModel):
    id: str
    document_id: str
    field_name: str
    candidate_value: str
    original_ocr: str
    confidence: str
    page_number: int | None
    source_reference: str
    model_id: str
    validation_status: str
    review_status: str
    created_at: datetime


class AIDocumentAnalysisOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    request_id: str
    document_id: str
    candidates: list[AIDocumentCandidateOut]
    validation_findings: list[str]
    evidence: list[AIEvidenceRefOut]
    review_required: bool = True
    model_id: str
    checked_at: datetime


class AICancelOut(BaseModel):
    synthetic_data_notice: str = AI_SYNTHETIC_NOTICE
    request_id: str
    status: Literal["cancelled", "not_running"]
    checked_at: datetime
