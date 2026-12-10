from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums import ReconciliationRunStatus

SYNTHETIC_DATA_NOTICE = (
    "Synthetic financial data. Reconciliation results are deterministic demonstrations for review "
    "and do not represent confirmed financial loss, fraud, official filings or real financial corrections."
)
CALCULATION_VERSION = "phase17-reconciliation-v1"
MATCHING_RULE_VERSION = "phase17-matching-v1"

RunTrigger = Literal["manual", "entity", "period", "incremental", "scheduled", "event"]
Granularity = Literal["day", "week", "month"]
SortOrder = Literal["asc", "desc"]
ReviewStatus = Literal["unreviewed", "in_review", "accepted", "rejected", "resolved"]


class ReconciliationQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    range_key: str | None = Field(default=None, max_length=30)
    start_date: date | None = None
    end_date: date | None = None
    granularity: Granularity = "day"
    status: str | None = Field(default=None, max_length=40)
    category: str | None = Field(default=None, max_length=80)
    entity_type: str | None = Field(default=None, max_length=40)
    entity_id: str | None = Field(default=None, max_length=80)
    evidence_status: str | None = Field(default=None, max_length=40)
    priority: str | None = Field(default=None, max_length=20)
    search: str | None = Field(default=None, max_length=120)
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=25, ge=1, le=200)
    sort_by: str = Field(default="evaluated_at", max_length=60)
    sort_order: SortOrder = "desc"

    @model_validator(mode="after")
    def validate_amounts(self) -> "ReconciliationQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class ReconciliationKpisOut(BaseModel):
    expected_payout_paise: int
    actual_payout_paise: int
    unreconciled_difference_paise: int
    match_rate_bps: int | None
    eligible_records: int
    matched_records: int
    partially_matched_records: int
    unmatched_records: int
    missing_evidence_records: int
    requires_review_records: int
    confirmed_settlement_shortfalls: int
    confirmed_excess_payouts: int
    absolute_discrepancy_exposure_paise: int
    pending_settlement_value_paise: int


class ReconciliationWaterfallOut(BaseModel):
    gross_allocated_paise: int
    refund_deduction_paise: int
    processing_fee_paise: int
    gst_deduction_paise: int
    signed_adjustment_paise: int
    expected_payout_paise: int
    actual_payout_paise: int
    reconciliation_difference_paise: int


class SummaryOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    generated_at: datetime
    engine_status: Literal["operational", "unavailable"]
    last_successful_reconciliation_at: datetime | None
    kpis: ReconciliationKpisOut
    waterfall: ReconciliationWaterfallOut


class TrendPointOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    expected_payout_paise: int
    actual_payout_paise: int
    match_rate_bps: int | None
    shortfall_count: int
    excess_count: int
    absolute_discrepancy_paise: int


class TrendsOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    granularity: Granularity
    points: list[TrendPointOut]


class DiscrepancyOut(BaseModel):
    id: str
    reconciliation_reference: str
    entity_type: str
    entity_id: str
    entity_reference: str
    discrepancy_category: str
    expected_amount_paise: int
    actual_amount_paise: int
    signed_difference_paise: int
    absolute_difference_paise: int
    evidence_status: str
    review_priority: str
    reconciliation_status: str
    evaluated_at: datetime
    source_path: str


class DiscrepanciesOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    items: list[DiscrepancyOut]
    total: int
    page: int
    page_size: int
    sort_by: str
    sort_order: SortOrder


class PeriodOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime


class ContributionOut(BaseModel):
    key: str
    label: str
    amount_paise: int
    note: str
    references: list[str]


class PayoutExplanationOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    explanation_id: str
    current_period: PeriodOut
    previous_period: PeriodOut | None
    current_actual_payout_paise: int
    previous_actual_payout_paise: int
    absolute_change_paise: int
    change_bps: int
    contributions: list[ContributionOut]
    explained_total_paise: int
    residual_paise: int
    evidence_limitations: list[str]
    comparison_disclosure: str


class RunRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trigger_type: RunTrigger = "manual"
    range_key: str | None = Field(default=None, max_length=30)
    start_date: date | None = None
    end_date: date | None = None
    entity_type: str | None = Field(default=None, max_length=40)
    entity_id: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def validate_custom_range(self) -> "RunRequestIn":
        if self.range_key == "custom" and (self.start_date is None or self.end_date is None):
            raise ValueError("Custom reconciliation runs require start_date and end_date.")
        return self


class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    execution_reference: str
    status: ReconciliationRunStatus
    execution_status: str
    trigger_type: str
    range_key: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    records_evaluated: int
    items_evaluated: int
    discrepancies_found: int
    error_message: str | None = None
    calculation_version: str
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE


class ExecutionsOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    items: list[ExecutionOut]
    total: int
    page: int
    page_size: int


class CalculationBreakdownItemOut(BaseModel):
    key: str
    label: str
    amount_paise: int
    note: str = ""


class RelatedRecordOut(BaseModel):
    entity_type: str
    entity_id: str
    reference: str
    relationship: str
    source_path: str


class ReviewEventOut(BaseModel):
    id: str
    actor_label: str
    previous_review_status: str | None
    new_review_status: str
    note: str | None
    created_at: datetime


class ResultDetailOut(BaseModel):
    id: str
    reconciliation_reference: str
    merchant_id: str
    entity_type: str
    entity_id: str
    entity_reference: str
    reconciliation_status: str
    discrepancy_category: str
    expected_amount_paise: int
    actual_amount_paise: int
    signed_difference_paise: int
    absolute_difference_paise: int
    matching_method: str
    matched_amount_paise: int
    unmatched_amount_paise: int
    matching_rule_version: str
    evidence_status: str
    review_status: str
    calculation_version: str
    evaluated_at: datetime
    calculation_breakdown: list[CalculationBreakdownItemOut]
    related_records: list[RelatedRecordOut]
    review_events: list[ReviewEventOut]
    related_alerts: list[str]
    source_path: str
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE


class EvidenceItemOut(BaseModel):
    evidence_id: str
    merchant_id: str
    source_entity_type: str
    source_entity_id: str
    source_field: str
    recorded_value: Any
    amount_paise: int | None
    currency: str
    period_start: datetime | None
    period_end: datetime | None
    calculation_reference: str | None
    source_record_at: datetime | None
    evidence_created_at: datetime
    source_navigation_path: str
    classification: str
    calculation_version: str


class EvidenceOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    items: list[EvidenceItemOut]


class CalculationTraceOut(BaseModel):
    calculation_id: str
    calculation_name: str
    formula_version: str
    inputs: dict[str, Any] | list[Any]
    intermediate_totals: dict[str, Any] | list[Any]
    operations: list[dict[str, Any]]
    final_result_paise: int
    missing_inputs: list[str]
    rounding_rules: list[str]
    executed_at: datetime


class CalculationOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation: CalculationTraceOut
    items: list[CalculationTraceOut] = Field(default_factory=list)


class RelationshipNodeOut(BaseModel):
    id: str
    type: str
    label: str
    reference: str
    source_path: str


class RelationshipEdgeOut(BaseModel):
    from_id: str
    to_id: str
    relationship: str
    amount_paise: int | None


class RelationshipsOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    nodes: list[RelationshipNodeOut]
    edges: list[RelationshipEdgeOut]
    items: list[RelationshipNodeOut] = Field(default_factory=list)


class AssistantFindingOut(BaseModel):
    label: str
    value: str
    evidence_ids: list[str]


class AssistantContextOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    suggested_questions: list[str]
    deterministic_findings: list[AssistantFindingOut]
    evidence_state: Literal["deterministic PostgreSQL records only"] = "deterministic PostgreSQL records only"
    gemini_configured: Literal[False] = False
    articles: list[Any] = Field(default_factory=list)


class SourceDataOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    calculation_version: str = CALCULATION_VERSION
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int


class ReviewRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: ReviewStatus
    note: str | None = Field(default=None, max_length=4000)
    actor_label: str | None = Field(default=None, max_length=120)


class NoteRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(min_length=1, max_length=4000)
    actor_label: str | None = Field(default=None, max_length=120)
