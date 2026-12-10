from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.financial import MetricComparisonOut, ORMModel, RefundOut, SettlementOut

RangeKey = Literal[
    "today",
    "yesterday",
    "7d",
    "30d",
    "90d",
    "365d",
    "this_month",
    "last_month",
    "custom",
]
DateBasis = Literal["settlement_date", "created_at", "completed_at"]
StatusFilter = Literal["pending", "processing", "completed", "failed", "all"]
ReconciliationFilter = Literal[
    "not_eligible",
    "matched",
    "payout_shortfall",
    "payout_excess",
    "insufficient_evidence",
    "requires_review",
    "all",
]
DiscrepancyFilter = Literal["all", "none", "shortfall", "excess"]
ScheduledFilter = Literal["all", "upcoming", "not_upcoming"]
ExplorerSort = Literal["settlement_date", "created_at", "expected_payout_paise", "actual_payout_paise", "id"]
SortOrder = Literal["asc", "desc"]


class SettlementExplorerQuery(BaseModel):
    range_key: RangeKey | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    date_basis: DateBasis = "settlement_date"
    status: StatusFilter = "all"
    search: str | None = Field(default=None, max_length=120)
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    reconciliation_status: ReconciliationFilter = "all"
    discrepancy: DiscrepancyFilter = "all"
    scheduled_status: ScheduledFilter = "all"
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: ExplorerSort = "settlement_date"
    sort_order: SortOrder = "desc"
    granularity: Literal["day", "week", "month"] = "day"

    @model_validator(mode="after")
    def validate_amounts(self) -> "SettlementExplorerQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class NestedQuery(BaseModel):
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    search: str | None = Field(default=None, max_length=120)
    sort_by: str = Field(default="created_at", max_length=60)
    sort_order: SortOrder = "desc"


class SettlementRangeOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: DateBasis
    granularity: str | None = None
    timezone: str = "Asia/Kolkata"


class SettlementExplorerMetricsOut(BaseModel):
    settlement_count: int
    completed_count: int
    pending_count: int
    processing_count: int
    failed_count: int
    completion_rate_bps: int
    expected_payout_paise: int
    actual_payout_paise: int
    gross_amount_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    refund_deductions_paise: int
    signed_adjustments_paise: int
    net_discrepancy_paise: int
    absolute_discrepancy_paise: int
    next_settlement_at: datetime | None
    outstanding_pending_paise: int
    outstanding_processing_paise: int
    outstanding_failed_paise: int


class SettlementBreakdownBucketOut(BaseModel):
    key: str
    label: str
    count: int
    amount_paise: int
    percentage_bps: int


class SettlementExplorerSummaryOut(BaseModel):
    selected_range: SettlementRangeOut
    kpis: dict[str, MetricComparisonOut]
    metrics: SettlementExplorerMetricsOut
    status_breakdown: list[SettlementBreakdownBucketOut]
    reconciliation_breakdown: list[SettlementBreakdownBucketOut]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class SettlementExplorerRowOut(SettlementOut):
    reconciliation_status: str
    discrepancy_paise: int
    absolute_discrepancy_paise: int
    evidence_complete: bool
    transaction_count: int
    scheduled_status: Literal["upcoming", "not_upcoming"]
    completion_proxy_minutes: int | None


class SettlementTrendPointOut(BaseModel):
    label: str
    start: datetime
    expected_payout_paise: int
    actual_payout_paise: int
    settlement_count: int
    completed_count: int
    discrepancy_count: int
    absolute_discrepancy_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    average_completion_proxy_minutes: int


class SettlementFeeTaxTotalsOut(BaseModel):
    processing_fees_paise: int
    processing_gst_paise: int
    refund_deductions_paise: int
    signed_adjustments_paise: int
    absolute_discrepancy_paise: int


class SettlementTrendOut(BaseModel):
    selected_range: SettlementRangeOut
    granularity: Literal["day", "week", "month"]
    points: list[SettlementTrendPointOut]
    status_distribution: list[SettlementBreakdownBucketOut]
    reconciliation_distribution: list[SettlementBreakdownBucketOut]
    fee_tax_totals: SettlementFeeTaxTotalsOut
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class SettlementBreakdownOut(BaseModel):
    gross_captured_paise: int
    refund_deductions_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    signed_adjustments_paise: int
    expected_payout_paise: int
    actual_payout_paise: int
    discrepancy_paise: int
    absolute_discrepancy_paise: int
    evidence_complete: bool
    item_count: int
    item_gross_paise: int
    item_refunds_paise: int
    item_fees_paise: int
    item_gst_paise: int
    item_net_paise: int
    allocation_variance_paise: int


class SettlementDetailOut(BaseModel):
    settlement: SettlementExplorerRowOut
    breakdown: SettlementBreakdownOut
    reconciliation_status: str
    transaction_count: int
    refund_count: int
    adjustment_count: int
    evidence_count: int
    timeline_count: int
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class SettlementTransactionRowOut(BaseModel):
    id: str
    transaction_id: str
    payment_id: str
    order_id: str
    payment_method: str
    payment_status: str
    captured_at: datetime | None
    transaction_amount_paise: int
    allocated_amount_paise: int
    fee_paise: int
    gst_paise: int
    refund_deduction_paise: int
    net_contribution_paise: int
    allocation_share_bps: int
    created_at: datetime


class SettlementRefundRowOut(RefundOut):
    payment_id: str
    deduction_status: Literal["deducted_current", "deducted_other", "not_deducted", "requires_review"]
    deducted_amount_paise: int
    settlement_reference: str


class SettlementAdjustmentRowOut(ORMModel):
    id: str
    settlement_id: str
    adjustment_type: str
    signed_amount_paise: int
    reason: str
    reference: str | None
    created_at: datetime


class SettlementTimelineEntryOut(BaseModel):
    id: str
    event_type: str
    label: str
    detail: str
    occurred_at: datetime | None
    scheduled_for: datetime | None
    source: Literal["persisted_event", "recorded_timestamp", "expected_future"]
    entity_id: str


class SettlementEvidenceOut(BaseModel):
    evidence_type: str
    entity_id: str
    field: str
    recorded_value: Any
    recorded_at: datetime | None
    source_table_or_api: str
    navigation_href: str


class SettlementCauseOut(BaseModel):
    rule_id: str
    label: str
    detail: str
    evidence: list[str]


class SettlementDiscrepancyOut(BaseModel):
    expected_payout_paise: int
    actual_payout_paise: int
    signed_discrepancy_paise: int
    absolute_discrepancy_paise: int
    reconciliation_status: str
    evidence_complete: bool
    causes: list[SettlementCauseOut]
    conclusion: str
