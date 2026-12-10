from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import (
    DataSource,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
)
from app.schemas.financial import Page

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
DateBasis = Literal["created_at", "captured_at", "updated_at"]
Granularity = Literal["hour", "day", "week", "month"]
SortOrder = Literal["asc", "desc"]
ExplorerSort = Literal[
    "created_at",
    "updated_at",
    "captured_at",
    "amount_paise",
    "fee_paise",
    "payment_id",
    "id",
]
DiscrepancyFilter = Literal["all", "associated", "none"]
FAILURE_CATEGORY = "Failure reason not recorded"


class TransactionIntelligenceQuery(BaseModel):
    range_key: RangeKey | None = None
    start_date: date | None = None
    end_date: date | None = None
    date_basis: DateBasis = "created_at"
    search: str | None = Field(default=None, max_length=120)
    payment_id: str | None = Field(default=None, max_length=80)
    order_id: str | None = Field(default=None, max_length=80)
    customer_reference: str | None = Field(default=None, max_length=120)
    invoice_reference: str | None = Field(default=None, max_length=80)
    settlement_reference: str | None = Field(default=None, max_length=80)
    payment_method: PaymentMethod | None = None
    status: PaymentStatus | None = None
    refund_status: RefundStatus | None = None
    settlement_status: SettlementStatus | None = None
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    failure_category: str | None = Field(default=None, max_length=120)
    discrepancy: DiscrepancyFilter = "all"
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: ExplorerSort = "created_at"
    sort_order: SortOrder = "desc"
    granularity: Granularity = "day"

    @model_validator(mode="after")
    def validate_amounts(self) -> "TransactionIntelligenceQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class SelectedRangeOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    date_basis: DateBasis
    granularity: Granularity
    timezone: str = "Asia/Kolkata"


class MetricItemOut(BaseModel):
    key: str
    label: str
    value: int
    previous_value: int
    change_bps: int
    unit: Literal["paise", "bps", "count"]
    caption: str


class BreakdownItemOut(BaseModel):
    key: str
    label: str
    count: int
    amount_paise: int
    percentage_bps: int


class SummaryOut(BaseModel):
    selected_range: SelectedRangeOut
    kpis: dict[str, MetricItemOut]
    metrics: dict[str, MetricItemOut]
    status_breakdown: list[BreakdownItemOut]
    payment_method_breakdown: list[BreakdownItemOut]
    refund_status_breakdown: list[BreakdownItemOut]
    settlement_status_breakdown: list[BreakdownItemOut]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TrendPointOut(BaseModel):
    start: datetime
    label: str
    transaction_count: int
    successful_count: int
    failed_count: int
    captured_amount_paise: int
    success_rate_bps: int
    failure_rate_bps: int
    average_captured_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    refund_amount_paise: int


class TrendsOut(BaseModel):
    selected_range: SelectedRangeOut
    granularity: Granularity
    points: list[TrendPointOut]
    data_mode: Literal["synthetic"] = "synthetic"


class PaymentMethodItemOut(BaseModel):
    key: str
    label: str
    transaction_count: int
    captured_amount_paise: int
    successful_count: int
    failed_count: int
    success_rate_bps: int
    average_captured_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    percentage_bps: int


class PaymentMethodsOut(BaseModel):
    items: list[PaymentMethodItemOut]
    data_mode: Literal["synthetic"] = "synthetic"


class FailureCategoryOut(BaseModel):
    key: str
    label: str
    count: int
    percentage_bps: int


class FailuresOut(BaseModel):
    total_failed_count: int
    failure_rate_bps: int
    categories: list[FailureCategoryOut]
    by_payment_method: list[FailureCategoryOut]
    recent_failed: list["ExplorerItemOut"]
    data_mode: Literal["synthetic"] = "synthetic"
    note: str


class ExplorerItemOut(BaseModel):
    id: str
    merchant_id: str
    payment_id: str
    order_id: str
    customer_reference: str
    amount_paise: int
    currency: str
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    fee_paise: int
    gst_paise: int
    captured_at: datetime | None
    created_at: datetime
    updated_at: datetime
    data_source: DataSource
    net_paise: int
    refund_amount_paise: int
    refund_status: RefundStatus | None
    settlement_allocation_status: Literal["unallocated", "partial", "allocated"]
    settlement_statuses: list[str]
    settlement_references: list[str]
    allocated_amount_paise: int
    invoice_reference: str | None
    failure_reason: None
    failure_category: str | None
    net_contribution_paise: int
    discrepancy_associated: bool


class TransactionPageOut(Page[ExplorerItemOut]):
    pass


class DetailOut(ExplorerItemOut):
    authorized_at: None
    failed_at: None
    data_freshness_at: datetime


class TimelineEntryOut(BaseModel):
    id: str
    event_type: str
    title: str
    description: str
    occurred_at: datetime | None
    entity_id: str
    source: Literal["persisted_event", "recorded_timestamp"]
    data_source: str


class BreakdownOut(BaseModel):
    gross_captured_paise: int
    processing_fees_paise: int
    processing_gst_paise: int
    processed_refund_paise: int
    pending_refund_paise: int
    eligible_settlement_refund_deduction_paise: int
    signed_adjustment_paise: int
    expected_net_contribution_paise: int
    total_allocated_settlement_contribution_paise: int
    remaining_unallocated_paise: int
    notes: list[str]
    data_mode: Literal["synthetic"] = "synthetic"


class SettlementAllocationOut(BaseModel):
    settlement_id: str
    settlement_reference: str
    item_id: str
    allocated_amount_paise: int
    fee_paise: int
    gst_paise: int
    refund_paise: int
    net_contribution_paise: int
    created_at: datetime
    settlement_status: SettlementStatus
    settlement_date: datetime
    actual_payout_paise: int | None
    utr_reference: str | None
    detail_url: str


class SettlementsOut(BaseModel):
    items: list[SettlementAllocationOut]
    total: int
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class RefundRowOut(BaseModel):
    id: str
    refund_reference: str
    amount_paise: int
    refund_status: RefundStatus
    refund_reason: str
    initiated_at: datetime
    processed_at: datetime | None
    settlement_deduction_paise: int
    data_source: DataSource


class RefundsOut(BaseModel):
    items: list[RefundRowOut]
    total: int
    processed_refund_paise: int
    pending_refund_paise: int
    remaining_refundable_paise: int
    data_mode: Literal["synthetic"] = "synthetic"


class InvoiceLinkOut(BaseModel):
    id: str
    invoice_number: str
    customer_reference: str
    subtotal_paise: int
    tax_amount_paise: int
    total_amount_paise: int
    invoice_status: str
    issued_at: datetime
    due_at: datetime
    paid_at: datetime | None
    data_source: DataSource
    payment_contribution_paise: int
    remaining_paise: int


class InvoiceOut(BaseModel):
    invoice: InvoiceLinkOut | None
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class EvidenceOut(BaseModel):
    type: str
    reference: str
    field: str
    value: Any
    timestamp: datetime | None
    source: str
    navigation: str


FailuresOut.model_rebuild()
