from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import DataSource, PaymentMethod, PaymentStatus, RefundStatus, SettlementStatus
from app.schemas.financial import Page, RefundCreate

RangeKey = Literal[
    "today",
    "yesterday",
    "7d",
    "30d",
    "90d",
    "365d",
    "12m",
    "this_month",
    "last_month",
    "custom",
]
DateBasis = Literal["created_at", "processed_at", "status_updated_at"]
RateBasis = Literal["amount", "count"]
Granularity = Literal["day", "week", "month"]
SortOrder = Literal["asc", "desc"]
RefundType = Literal["full", "partial"]
DeductionStatus = Literal[
    "deducted_current",
    "requires_review",
    "deducted_other",
    "not_deducted",
]
UNRECORDED_REASON = "Refund reason not recorded"
UNRECORDED_FAILURE = "Failure reason not recorded"


class RefundIntelligenceQuery(BaseModel):
    range_key: RangeKey | None = None
    start_date: date | None = None
    end_date: date | None = None
    date_basis: DateBasis = "created_at"
    rate_basis: RateBasis = "amount"
    granularity: Granularity = "day"
    search: str | None = Field(default=None, max_length=120)
    refund_id: str | None = Field(default=None, max_length=80)
    refund_reference: str | None = Field(default=None, max_length=80)
    payment_id: str | None = Field(default=None, max_length=80)
    order_reference: str | None = Field(default=None, max_length=80)
    customer_reference: str | None = Field(default=None, max_length=120)
    invoice_reference: str | None = Field(default=None, max_length=80)
    settlement_reference: str | None = Field(default=None, max_length=80)
    refund_status: RefundStatus | None = None
    refund_type: RefundType | None = None
    payment_method: PaymentMethod | None = None
    reason: str | None = Field(default=None, max_length=300)
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    deduction_status: DeductionStatus | None = None
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: str = Field(default="initiated_at", max_length=60)
    sort_order: SortOrder = "desc"

    @model_validator(mode="after")
    def validate_query(self) -> "RefundIntelligenceQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class CohortOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    timezone: str = "Asia/Kolkata"


class PaymentMethodShareOut(BaseModel):
    payment_method: str
    count: int
    amount_paise: int
    share_bps: int


class RefundSummaryOut(BaseModel):
    cohort: CohortOut
    date_basis: DateBasis
    rate_basis: RateBasis
    kpis: dict[str, int]
    metrics: dict[str, int]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TrendPointOut(BaseModel):
    start: datetime
    label: str
    processed_refund_amount_paise: int
    request_count: int
    processed_refund_count: int
    failed_refund_count: int
    pending_refund_count: int
    refund_rate_bps: int
    amount_refund_rate_bps: int
    count_refund_rate_bps: int
    average_processing_duration_seconds: int
    full_refund_count: int
    partial_refund_count: int


class RefundTrendOut(BaseModel):
    cohort: CohortOut
    date_basis: DateBasis
    rate_basis: RateBasis
    granularity: Granularity
    points: list[TrendPointOut]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class ReasonItemOut(BaseModel):
    key: str
    label: str
    count: int
    processed_amount_paise: int
    share_bps: int
    average_amount_paise: int
    payment_methods: list[PaymentMethodShareOut]


class RefundReasonOut(BaseModel):
    cohort: CohortOut
    items: list[ReasonItemOut]
    request_count: int
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class FailurePointOut(BaseModel):
    start: datetime
    label: str
    count: int
    amount_paise: int


class FailedRefundRowOut(BaseModel):
    id: str
    refund_reference: str
    payment_id: str
    order_reference: str
    amount_paise: int
    refund_reason: str
    failure_reason: str
    initiated_at: datetime
    status_updated_at: datetime | None


class FailureItemOut(BaseModel):
    key: str
    label: str
    count: int
    amount_paise: int
    share_bps: int


class RefundFailureOut(BaseModel):
    cohort: CohortOut
    total_failed_count: int
    failed_amount_paise: int
    items: list[FailureItemOut]
    trend: list[FailurePointOut]
    recent_failed: list[FailedRefundRowOut]
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class AgingBucketOut(BaseModel):
    key: str
    label: str
    count: int
    amount_paise: int


class RefundAgingOut(BaseModel):
    cohort: CohortOut
    buckets: list[AgingBucketOut]
    pending_count: int
    pending_amount_paise: int
    oldest_refund_id: str | None
    oldest_age_seconds: int
    average_age_seconds: int
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class RefundRowOut(BaseModel):
    id: str
    merchant_id: str
    transaction_id: str
    refund_reference: str
    payment_id: str
    order_reference: str
    customer_reference: str
    invoice_reference: str | None
    settlement_references: list[str]
    amount_paise: int
    currency: str
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    refund_status: RefundStatus
    refund_type: RefundType | None
    refund_reason: str
    failure_reason: str | None
    initiated_at: datetime
    processed_at: datetime | None
    status_updated_at: datetime | None
    created_at: datetime
    data_source: DataSource
    captured_amount_paise: int
    previously_refunded_paise: int
    remaining_refundable_paise: int
    processing_duration_seconds: int | None
    deduction_status: DeductionStatus
    deducted_amount_paise: int


class RefundPageOut(Page[RefundRowOut]):
    pass


class RefundCustomerContextOut(BaseModel):
    customer_reference: str
    email: str | None
    gstin: str | None
    invoice_reference: str | None


class MerchantContextOut(BaseModel):
    merchant_id: str
    currency: str
    timezone: str = "Asia/Kolkata"


class RefundDetailOut(RefundRowOut):
    captured_at: datetime | None
    fee_paise: int
    gst_paise: int
    net_paise: int
    current_refund_status: PaymentStatus
    associated_refund_count: int
    customer_context: RefundCustomerContextOut
    merchant_context: MerchantContextOut
    data_freshness_at: datetime


class RefundTimelineEntryOut(BaseModel):
    id: str
    event_type: str
    title: str
    description: str
    occurred_at: datetime | None
    entity_id: str
    source: Literal["persisted_event", "recorded_timestamp"]
    data_source: str
    recorded: bool


class RefundTimelineOut(BaseModel):
    refund_id: str
    items: list[RefundTimelineEntryOut]
    total: int
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class RefundFinancialImpactOut(BaseModel):
    refund_id: str
    original_captured_paise: int
    processing_fee_paise: int
    processing_gst_paise: int
    current_refund_amount_paise: int
    previous_processed_refund_paise: int
    current_pending_reservation_paise: int
    remaining_refundable_paise: int
    net_captured_paise: int
    fee_reversal_paise: int | None
    tax_adjustment_paise: int | None
    fee_reversal_available: bool
    tax_adjustment_available: bool
    settlement_deduction_paise: int
    estimated_future_deduction_paise: int
    deduction_status: DeductionStatus
    notes: list[str]
    data_mode: Literal["synthetic"] = "synthetic"


class RefundSettlementOut(BaseModel):
    settlement_id: str
    settlement_reference: str
    settlement_status: SettlementStatus
    item_id: str
    payment_allocation_refund_paise: int
    deduction_amount_paise: int
    deduction_timestamp: datetime
    remaining_unallocated_paise: int
    payout_date: datetime
    utr_reference: str | None
    duplicate_prevention_evidence: bool
    deduction_status: DeductionStatus
    detail_url: str


class RefundSettlementsOut(BaseModel):
    refund_id: str
    items: list[RefundSettlementOut]
    total: int
    deducted_amount_paise: int
    remaining_unallocated_paise: int
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class RefundInvoiceLinkOut(BaseModel):
    id: str
    invoice_number: str
    customer_reference: str
    invoice_status: str
    total_amount_paise: int
    collected_paise: int
    credited_paise: int
    refunded_amount_paise: int
    outstanding_paise: int
    issued_at: datetime
    due_at: datetime
    paid_at: datetime | None


class RefundInvoiceAllocationOut(BaseModel):
    id: str
    invoice_id: str
    transaction_id: str
    amount_paise: int
    refunded_amount_paise: int
    created_at: datetime


class RefundCreditOut(BaseModel):
    id: str
    invoice_id: str
    amount_paise: int
    reason: str
    created_at: datetime
    data_source: DataSource


class RefundInvoiceOut(BaseModel):
    refund_id: str
    invoice: RefundInvoiceLinkOut | None
    allocations: list[RefundInvoiceAllocationOut]
    credits: list[RefundCreditOut]
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class RefundEvidenceOut(BaseModel):
    type: str
    reference: str
    field: str
    value: Any
    timestamp: datetime | None
    source: str
    navigation_action: str


class RefundEligibilityOut(BaseModel):
    payment_id: str
    transaction_id: str | None
    captured_amount_paise: int
    processed_refund_amount_paise: int
    active_pending_reservation_paise: int
    available_refund_amount_paise: int
    eligible: bool
    payment_status: PaymentStatus | None
    refund_status: RefundStatus | None
    currency: str
    related_invoice_reference: str | None
    settlement_allocations: list[str]
    reason: str
    data_mode: Literal["synthetic"] = "synthetic"


class RefundCreateIntelligent(RefundCreate):
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=120)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    refund_type: RefundType | None = None


class RefundFailRequest(BaseModel):
    failure_reason: str = Field(default=UNRECORDED_FAILURE, min_length=1, max_length=300)


class RefundMutationOut(BaseModel):
    id: str
    merchant_id: str
    transaction_id: str
    payment_id: str
    refund_reference: str
    amount_paise: int
    currency: str
    refund_status: RefundStatus
    refund_type: RefundType | None
    refund_reason: str
    failure_reason: str | None
    idempotency_key: str | None
    payment_status: PaymentStatus
    initiated_at: datetime
    processed_at: datetime | None
    status_updated_at: datetime | None
    created_at: datetime
    data_source: DataSource
    event_type: str
    event_types: list[str]
    idempotent_replay: bool = False
