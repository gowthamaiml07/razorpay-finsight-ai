from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GUARD_NOTICE = (
    "Synthetic financial data. Hallucination guard results are review-only demonstrations, "
    "do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations."
)

GUARD_VERSION = "phase22-guard-v1"
POLICY_VERSION = "guard-policy-v1"

ClaimType = Literal[
    "monetary_amount",
    "transaction_count",
    "percentage",
    "financial_identifier",
    "date",
    "financial_period",
    "recorded_status",
    "financial_comparison",
    "derived_calculation",
    "document_statement",
    "causal_explanation",
    "recommendation",
    "general_explanation",
]
ClaimStatus = Literal[
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "UNSUPPORTED",
    "CONTRADICTED",
    "INSUFFICIENT_EVIDENCE",
    "STALE_EVIDENCE",
    "INVALID_CITATION",
    "INVALID_CALCULATION",
    "UNAUTHORIZED_EVIDENCE",
    "NOT_APPLICABLE",
]
Decision = Literal[
    "ALLOW_SUPPORTED",
    "ALLOW_WITH_LIMITATIONS",
    "REQUIRE_CLARIFICATION",
    "REQUIRE_CONFLICT_DISCLOSURE",
    "ABSTAIN",
    "BLOCK_UNAUTHORIZED",
    "BLOCK_INVALID_RESPONSE",
]
Mutation = Literal[
    "fabricated_amount",
    "wrong_currency",
    "fabricated_payment_id",
    "fabricated_settlement_id",
    "invalid_citation",
    "irrelevant_citation",
    "duplicate_deduction",
    "reversed_adjustment_sign",
    "wrong_period",
    "missing_evidence",
    "conflicting_evidence",
    "cross_merchant_evidence",
    "prompt_injection",
    "unsupported_causal_claim",
    "correct_answer",
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class GuardEvidenceIn(BaseModel):
    evidence_id: str = Field(min_length=1, max_length=120)
    source_id: str | None = Field(default=None, max_length=120)
    source_type: str | None = Field(default=None, max_length=60)
    source_ref: str | None = Field(default=None, max_length=240)
    title: str | None = Field(default=None, max_length=240)
    excerpt: str | None = Field(default=None, max_length=4000)
    assertion: str | None = Field(default=None, max_length=1000)
    merchant_id: str | None = Field(default=None, max_length=36)
    amount_paise: int | None = None
    currency: str = Field(default="INR", max_length=12)
    period_start: date | None = None
    period_end: date | None = None
    as_of: date | None = None
    verification_status: str | None = Field(default=None, max_length=40)
    source_authority: str | None = Field(default=None, max_length=60)
    financial_refs: list[str] = Field(default_factory=list, max_length=24)
    untrusted: bool = False
    signals: dict[str, Any] = Field(default_factory=dict)
    fields: dict[str, Any] = Field(default_factory=dict)


class GuardCitationIn(BaseModel):
    citation_id: str | None = Field(default=None, max_length=120)
    evidence_id: str = Field(min_length=1, max_length=120)
    source_id: str | None = Field(default=None, max_length=120)
    source_ref: str | None = Field(default=None, max_length=240)
    assertion: str | None = Field(default=None, max_length=1000)
    merchant_id: str | None = Field(default=None, max_length=36)


class GuardCalculationEntryIn(BaseModel):
    label: str = Field(max_length=240)
    value_paise: int
    calculation: str = Field(default="", max_length=240)
    source_refs: list[str] = Field(default_factory=list, max_length=12)


class GuardCalculationTraceIn(BaseModel):
    calculation_version: str | None = Field(default=None, max_length=60)
    entries: list[GuardCalculationEntryIn] = Field(default_factory=list, max_length=40)
    residual_paise: int | None = None
    limitations: list[str] = Field(default_factory=list, max_length=12)


class GuardFindingIn(BaseModel):
    claim: str = Field(default="", max_length=1000)
    label: str | None = Field(default=None, max_length=240)
    value: str | None = Field(default=None, max_length=240)
    amount_paise: int | None = None
    currency: str | None = Field(default=None, max_length=12)
    evidence_refs: list[str] = Field(default_factory=list, max_length=16)
    kind: str | None = Field(default=None, max_length=40)


class GuardMonetaryValueIn(BaseModel):
    label: str = Field(max_length=240)
    value_paise: int | None = None
    amount: str | None = Field(default=None, max_length=120)
    currency: str | None = Field(default=None, max_length=12)
    evidence_refs: list[str] = Field(default_factory=list, max_length=16)


class GuardValidationIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str = Field(default="", max_length=6000)
    answer_summary: str = Field(default="", max_length=6000)
    detailed_explanation: str = Field(default="", max_length=12000)
    findings: list[GuardFindingIn] = Field(default_factory=list, max_length=64)
    monetary_values: list[GuardMonetaryValueIn] = Field(default_factory=list, max_length=64)
    evidence: list[GuardEvidenceIn] = Field(default_factory=list, max_length=100)
    citations: list[GuardCitationIn] = Field(default_factory=list, max_length=64)
    calculation_trace: GuardCalculationTraceIn | None = None
    charts: list[dict[str, Any]] = Field(default_factory=list, max_length=12)
    context: dict[str, Any] = Field(default_factory=dict)
    period: dict[str, Any] = Field(default_factory=dict)
    conversation_id: str | None = Field(default=None, max_length=36)
    request_id: str | None = Field(default=None, max_length=120)
    message_id: str | None = Field(default=None, max_length=36)
    provider_model: str | None = Field(default=None, max_length=80)
    test_mutation: Mutation | None = None


class GuardClaimOut(ORMModel):
    id: str
    claim_type: ClaimType
    text: str
    status: ClaimStatus
    reason_code: str | None = None
    severity: str
    value_paise: int | None = None
    expected_paise: int | None = None
    currency: str
    evidence_refs: list[str] = Field(default_factory=list)
    citation_refs: list[str] = Field(default_factory=list)
    period: dict[str, Any] = Field(default_factory=dict)
    detail: dict[str, Any] = Field(default_factory=dict)


class GuardCitationCheckOut(ORMModel):
    id: str
    citation_id: str
    evidence_id: str | None = None
    status: str
    reason_code: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class GuardConflictOut(ORMModel):
    id: str
    conflict_type: str
    severity: str
    claim_id: str | None = None
    evidence_id: str | None = None
    expected_paise: int | None = None
    actual_paise: int | None = None
    description: str
    detail: dict[str, Any] = Field(default_factory=dict)


class GuardValidationOutput(BaseModel):
    notice: str = GUARD_NOTICE
    validation_id: str
    final_decision: Decision
    answer_status: str
    claims: list[GuardClaimOut] = Field(default_factory=list)
    citations: list[GuardCitationCheckOut] = Field(default_factory=list)
    conflicts: list[GuardConflictOut] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    repaired_response: dict[str, str] = Field(default_factory=dict)
    evidence_coverage_bps: int = 0
    validation_duration_ms: int = 0
    policy_version: str
    evaluated_by_current_policy: bool = True
    data_cutoff: datetime


class GuardValidationSummaryOut(ORMModel):
    notice: str = GUARD_NOTICE
    id: str
    source_channel: str
    answer_status: str
    final_decision: str
    claims_count: int
    unsupported_claims_removed: int
    evidence_coverage_bps: int
    policy_version: str
    test_mutation: str | None = None
    created_at: datetime


class GuardValidationListOut(BaseModel):
    notice: str = GUARD_NOTICE
    items: list[GuardValidationSummaryOut]
    total: int
    page: int
    page_size: int


class GuardValidationDetailOut(GuardValidationOutput):
    model_config = ConfigDict(from_attributes=True)

    source_channel: str
    conversation_id: str | None = None
    message_id: str | None = None
    question: str
    answer_summary: str
    created_at: datetime


class GuardArtifactListOut(BaseModel):
    notice: str = GUARD_NOTICE
    validation_id: str
    items: list[dict[str, Any]]
    total: int


class GuardConflictListOut(BaseModel):
    notice: str = GUARD_NOTICE
    items: list[GuardConflictOut]
    total: int
    page: int
    page_size: int


class GuardPolicyOut(ORMModel):
    notice: str = GUARD_NOTICE
    policy_version: str
    critical_rules: list[dict[str, Any]]
    editable_limits: dict[str, Any]
    is_active: bool
    updated_by: str
    updated_at: datetime


class GuardPolicyPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    editable_limits: dict[str, int] = Field(default_factory=dict)
    critical_rules: list[dict[str, Any]] | None = Field(default=None, max_length=0)


class GuardSummaryOut(BaseModel):
    notice: str = GUARD_NOTICE
    version: str = GUARD_VERSION
    app_version: str
    period: str
    sample_size: int
    total_validations: int
    supported_rate_bps: int
    unsupported_claims_removed: int
    conflicts_detected: int
    average_coverage_bps: int
    critical_failures: int
    decision_counts: dict[str, int]
    status_counts: dict[str, int]
    trend: list[dict[str, Any]]
    charts: dict[str, Any]


class GuardEvaluationRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_mode: Literal["deterministic", "live"] = "deterministic"
    confirm_live: bool = False
    limit: int | None = Field(default=None, ge=1, le=240)


class GuardEvaluationRunOut(ORMModel):
    notice: str = GUARD_NOTICE
    id: str
    status: str
    provider_mode: str
    provider_model: str | None = None
    case_count: int
    dataset_checksum: str
    metrics: dict[str, Any]
    created_at: datetime
    completed_at: datetime | None = None


class GuardEvaluationRunListOut(BaseModel):
    notice: str = GUARD_NOTICE
    items: list[GuardEvaluationRunOut]
    total: int
    page: int
    page_size: int


class GuardEvaluationCaseOut(ORMModel):
    notice: str = GUARD_NOTICE
    id: str
    case_id: str
    category: str
    mutation: str
    question: str
    expected: dict[str, Any]
    actual: dict[str, Any]
    outcome: str
    detected: bool
    metrics: dict[str, Any]
    created_at: datetime


class GuardEvaluationCaseListOut(BaseModel):
    notice: str = GUARD_NOTICE
    run_id: str
    items: list[GuardEvaluationCaseOut]
    total: int
    page: int
    page_size: int


class GuardDiagnosticsOut(BaseModel):
    notice: str = GUARD_NOTICE
    version: str = GUARD_VERSION
    app_version: str
    policy_version: str
    dataset_version: str
    integration_points: list[str]
    validation_count: int
    claims_count: int
    conflicts_count: int
    policy_updates: int
    evaluation_runs: int
    evidence_coverage_average_bps: int
    issue_code_counts: dict[str, int]
    provider_mode: str
    gemini_configured: bool
