from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.rag import CitationOut, EvidenceOut, RAGFinding
from app.services.conversation_intelligence import Depth
from app.schemas.response_composition import ResponseEnvelope

ASSISTANT_SYNTHETIC_NOTICE = (
    "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, "
    "do not execute transactions or create official records, and must never replace authoritative financial calculations."
)

AssistantResponseStatus = Literal[
    "processing",
    "supported",
    "partially_supported",
    "insufficient_evidence",
    "conflicting_evidence",
    "clarification_required",
    "provider_unavailable",
    "validation_failed",
    "cancelled",
]

ChartKind = Literal[
    "payment_trend",
    "payout_comparison",
    "settlement_status",
    "payment_method",
    "refund_trend",
    "invoice_aging",
    "deduction_waterfall",
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AssistantContextIn(BaseModel):
    settlement_id: str | None = Field(default=None, max_length=120)
    transaction_id: str | None = Field(default=None, max_length=120)
    payment_id: str | None = Field(default=None, max_length=120)
    invoice_id: str | None = Field(default=None, max_length=120)
    refund_id: str | None = Field(default=None, max_length=120)
    document_id: str | None = Field(default=None, max_length=36)
    report_id: str | None = Field(default=None, max_length=120)
    period_start: date | None = None
    period_end: date | None = None
    references: list[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def validate_period(self) -> "AssistantContextIn":
        if bool(self.period_start) != bool(self.period_end) or (
            self.period_start and self.period_end and self.period_start > self.period_end
        ):
            raise ValueError("Provide an ordered start and end date.")
        return self


class AssistantMessageIn(BaseModel):
    content: str = Field(min_length=3, max_length=12000)
    context: AssistantContextIn = Field(default_factory=AssistantContextIn)
    client_request_id: str | None = Field(default=None, max_length=80)
    strategy: Literal["auto", "exact", "keyword", "semantic", "hybrid"] = "auto"
    response_depth: Depth | None = None


class AssistantConversationIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    context: AssistantContextIn = Field(default_factory=AssistantContextIn)


class AssistantConversationPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    pinned: bool | None = None
    archived: bool | None = None
    context: AssistantContextIn | None = None
    response_depth: Depth | None = None
    reset_context: bool = False


class AssistantConversationOut(ORMModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    id: str
    title: str
    pinned: bool
    archived: bool
    context: dict[str, Any]
    preferences: dict[str, Any]
    message_count: int
    last_message_at: datetime | None
    data_cutoff: datetime | None
    created_at: datetime
    updated_at: datetime


class AssistantConversationListOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    items: list[AssistantConversationOut]
    total: int
    page: int
    page_size: int


class AssistantChartOut(BaseModel):
    kind: ChartKind
    title: str
    labels: list[str] = Field(default_factory=list)
    series: list[dict[str, Any]] = Field(default_factory=list)
    table_headers: list[str] = Field(default_factory=list)
    table_rows: list[list[str]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class AssistantCalculationEntryOut(BaseModel):
    label: str
    value_paise: int
    calculation: str
    source_refs: list[str] = Field(default_factory=list)


class AssistantCalculationTraceOut(BaseModel):
    calculation_version: str
    authority: Literal["PostgreSQL"]
    entries: list[AssistantCalculationEntryOut] = Field(default_factory=list)
    residual_paise: int | None = None
    limitations: list[str] = Field(default_factory=list)


class AssistantStructuredResponse(BaseModel):
    composition: ResponseEnvelope | None = None
    answer_status: AssistantResponseStatus
    answer_summary: str
    detailed_explanation: str
    findings: list[RAGFinding] = Field(default_factory=list)
    monetary_values: list[dict[str, Any]] = Field(default_factory=list)
    financial_period: dict[str, Any] = Field(default_factory=dict)
    evidence: list[EvidenceOut] = Field(default_factory=list)
    citations: list[CitationOut] = Field(default_factory=list)
    calculation_trace: AssistantCalculationTraceOut | None = None
    charts: list[AssistantChartOut] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    validation: dict[str, Any] = Field(default_factory=dict)
    retrieval_request_id: str | None = None
    rag_request_id: str | None = None
    provider_model: str | None = None
    data_cutoff: datetime | None = None


class AssistantMessageOut(ORMModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    status: str
    structured_response: AssistantStructuredResponse | None = None
    evidence: list[EvidenceOut] = Field(default_factory=list)
    retrieval_request_id: str | None = None
    financial_period: dict[str, Any] = Field(default_factory=dict)
    data_cutoff: datetime | None = None
    model_id: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    latency: dict[str, Any] = Field(default_factory=dict)
    response_version: int = 1
    parent_message_id: str | None = None
    saved: bool = False
    created_at: datetime


class AssistantMessageListOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    conversation_id: str
    items: list[AssistantMessageOut]
    total: int
    next_cursor: str | None = None


class AssistantFeedbackIn(BaseModel):
    helpful: bool
    note: str | None = Field(default=None, max_length=1000)


class AssistantFeedbackOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    message_id: str
    helpful: bool
    created_at: datetime


class AssistantSaveOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    message_id: str
    saved: bool


class AssistantEvidenceOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    message_id: str
    items: list[EvidenceOut]
    total: int


class AssistantStreamEventOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    event: Literal[
        "started",
        "stage",
        "completed",
        "error",
        "cancelled",
    ]
    request_id: str
    message_id: str
    stage: Literal[
        "understanding_question",
        "retrieving_financial_records",
        "searching_supporting_documents",
        "calculating_financial_results",
        "validating_evidence",
        "preparing_response",
    ] | None = None
    response: AssistantMessageOut | None = None
    error_category: str | None = None


class AssistantCancelOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    request_id: str
    status: Literal["cancelled", "not_running"]
    checked_at: datetime


class AssistantExportOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    conversation_id: str
    format: Literal["markdown", "json"]
    filename: str
    content: str


class AssistantSummaryOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    conversation_count: int
    message_count: int
    assistant_message_count: int
    supported_responses: int
    insufficient_evidence_responses: int
    failed_responses: int
    cancelled_responses: int
    saved_responses: int
    latest_conversation_at: datetime | None
    data_cutoff: datetime | None
    version: str


class AssistantDiagnosticsOut(BaseModel):
    notice: str = ASSISTANT_SYNTHETIC_NOTICE
    provider_model: str | None
    prompt_version: str
    calculation_version: str
    context_limit: int
    request_limit_per_minute: int
    max_input_chars: int
    conversation_count: int
    message_count: int
    retrieval_request_count: int
    tool_execution_count: int
    average_retrieval_ms: float
    average_generation_ms: float
    average_validation_ms: float
    average_total_ms: float
    timeout_events: int
    rate_limit_events: int
    cancellation_events: int
    limitations: list[str]
