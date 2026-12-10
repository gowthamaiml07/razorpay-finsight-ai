from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import DataSource, PaymentMethod, PaymentStatus
from app.schemas.financial import ORMModel, Page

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
DateBasis = Literal["issued_at", "due_at", "updated_at"]
Granularity = Literal["hour", "day", "week", "month"]
SortOrder = Literal["asc", "desc"]
ExplorerSort = Literal[
    "issued_at",
    "due_at",
    "updated_at",
    "paid_at",
    "total_amount_paise",
    "outstanding_paise",
    "invoice_number",
    "customer_reference",
    "id",
]
LifecycleFilter = Literal["draft", "issued", "sent", "paid", "overdue", "cancelled"]
Money = Annotated[int, Field(strict=True, ge=0)]
PositiveMoney = Annotated[int, Field(strict=True, gt=0)]
Bps = Annotated[int, Field(strict=True, ge=0, le=10000)]


class InvoiceIntelligenceQuery(BaseModel):
    range_key: RangeKey | None = None
    start_date: date | None = None
    end_date: date | None = None
    date_basis: DateBasis = "issued_at"
    search: str | None = Field(default=None, max_length=120)
    customer_reference: str | None = Field(default=None, max_length=160)
    invoice_number: str | None = Field(default=None, max_length=80)
    status: LifecycleFilter | None = None
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: ExplorerSort = "issued_at"
    sort_order: SortOrder = "desc"
    granularity: Granularity = "day"

    @model_validator(mode="after")
    def validate_amounts(self) -> "InvoiceIntelligenceQuery":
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


class SummaryOut(BaseModel):
    selected_range: SelectedRangeOut
    kpis: dict[str, MetricItemOut]
    metrics: dict[str, MetricItemOut]
    status_breakdown: list["BreakdownItemOut"]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class BreakdownItemOut(BaseModel):
    key: str
    label: str
    count: int
    amount_paise: int
    percentage_bps: int


class TrendPointOut(BaseModel):
    start: datetime
    label: str
    invoice_count: int
    paid_count: int
    overdue_count: int
    billed_paise: int
    collected_paise: int
    outstanding_paise: int
    collection_rate_bps: int
    average_invoice_paise: int


class TrendsOut(BaseModel):
    selected_range: SelectedRangeOut
    granularity: Granularity
    points: list[TrendPointOut]
    data_mode: Literal["synthetic"] = "synthetic"


class AgingBucketOut(BaseModel):
    key: str
    label: str
    invoice_count: int
    amount_paise: int
    percentage_bps: int


class AgingOut(BaseModel):
    selected_range: SelectedRangeOut
    buckets: list[AgingBucketOut]
    total_outstanding_paise: int
    total_overdue_paise: int
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class CustomerOut(BaseModel):
    customer_reference: str
    invoice_count: int
    paid_count: int
    overdue_count: int
    billed_paise: int
    collected_paise: int
    outstanding_paise: int
    last_issued_at: datetime


class CustomersOut(BaseModel):
    selected_range: SelectedRangeOut
    items: list[CustomerOut]
    total: int
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class LineItemOut(ORMModel):
    id: str
    merchant_id: str
    invoice_id: str
    description: str
    quantity: int
    unit_price_paise: int
    discount_paise: int
    tax_rate_bps: int
    tax_amount_paise: int
    net_amount_paise: int
    total_amount_paise: int


class PaymentRowOut(BaseModel):
    id: str
    allocation_type: Literal["payment", "credit"]
    reference: str
    transaction_id: str | None
    payment_id: str | None
    payment_method: PaymentMethod | None
    payment_status: PaymentStatus | None
    amount_paise: int
    reason: str | None
    data_source: DataSource
    created_at: datetime


class PaymentsOut(BaseModel):
    items: list[PaymentRowOut]
    total: int
    collected_paise: int
    credited_paise: int
    outstanding_paise: int
    note: str
    data_mode: Literal["synthetic"] = "synthetic"


class ExplorerItemOut(BaseModel):
    id: str
    merchant_id: str
    invoice_number: str
    customer_reference: str
    customer_email: str | None
    currency: str
    invoice_status: LifecycleFilter
    stored_invoice_status: str
    subtotal_paise: int
    discount_paise: int
    tax_amount_paise: int
    total_amount_paise: int
    collected_paise: int
    credited_paise: int
    outstanding_paise: int
    overdue_paise: int
    days_overdue: int
    issued_at: datetime
    due_at: datetime
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime
    data_source: DataSource
    failure_reason: None = None
    note: str | None = None


class InvoicePageOut(Page[ExplorerItemOut]):
    pass


class TimelineEntryOut(BaseModel):
    id: str
    event_type: str
    title: str
    description: str
    occurred_at: datetime | None
    entity_id: str
    source: Literal["persisted_event", "recorded_timestamp"]
    data_source: str


class EvidenceOut(BaseModel):
    type: str
    reference: str
    field: str
    value: Any
    timestamp: datetime | None
    source: str
    navigation: str


class ReminderOut(ORMModel):
    id: str
    merchant_id: str
    invoice_id: str
    channel: str
    message: str
    status: str
    created_at: datetime


class RemindersOut(BaseModel):
    items: list[ReminderOut]
    total: int
    data_mode: Literal["synthetic"] = "synthetic"


class DetailOut(ExplorerItemOut):
    billing_address: str | None = None
    gstin: str | None = None
    notes: str | None = None
    terms: str | None = None
    idempotency_key: str | None = None
    line_items: list[LineItemOut] = Field(default_factory=list)
    collected_from_refunds_paise: int = 0
    data_freshness_at: datetime


class InvoiceCreateItem(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    quantity: int = Field(strict=True, ge=1)
    unit_price_paise: Money
    discount_paise: Money = 0
    tax_rate_bps: Bps | None = None
    tax_amount_paise: Money | None = None

    @model_validator(mode="after")
    def validate_totals(self) -> "InvoiceCreateItem":
        net = self.quantity * self.unit_price_paise - self.discount_paise
        if net < 0:
            raise ValueError("discount_paise cannot exceed the line subtotal")
        if self.tax_rate_bps is None and self.tax_amount_paise is None:
            raise ValueError("tax_rate_bps or tax_amount_paise is required")
        return self


class InvoiceCreateRequest(BaseModel):
    id: str | None = Field(default=None, max_length=36)
    invoice_number: str = Field(min_length=1, max_length=80)
    customer_reference: str = Field(min_length=1, max_length=160)
    customer_email: str | None = Field(default=None, max_length=255)
    billing_address: str | None = None
    gstin: str | None = Field(default=None, max_length=32)
    notes: str | None = None
    terms: str | None = None
    currency: str = Field(default="INR", min_length=3, max_length=3)
    items: list[InvoiceCreateItem] = Field(min_length=1)
    invoice_status: Literal["draft", "sent"] = "draft"
    issued_at: datetime
    due_at: datetime
    idempotency_key: str | None = Field(default=None, max_length=120)
    data_source: DataSource = DataSource.SYNTHETIC

    @model_validator(mode="after")
    def validate_dates(self) -> "InvoiceCreateRequest":
        if self.due_at < self.issued_at:
            raise ValueError("due_at must be after issued_at")
        return self


class InvoiceUpdateItem(BaseModel):
    id: str = Field(min_length=1, max_length=36)
    description: str | None = Field(default=None, min_length=1, max_length=300)
    quantity: int | None = Field(default=None, strict=True, ge=1)
    unit_price_paise: Money | None = None
    discount_paise: Money | None = None
    tax_rate_bps: Bps | None = None
    tax_amount_paise: Money | None = None


class InvoiceUpdateRequest(BaseModel):
    customer_reference: str | None = Field(default=None, min_length=1, max_length=160)
    customer_email: str | None = Field(default=None, max_length=255)
    billing_address: str | None = None
    gstin: str | None = Field(default=None, max_length=32)
    notes: str | None = None
    terms: str | None = None
    due_at: datetime | None = None
    items: list[InvoiceUpdateItem] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_changes(self) -> "InvoiceUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class ReminderCreate(BaseModel):
    channel: Literal["email", "sms", "manual"] = "email"
    message: str = Field(min_length=1, max_length=1000)
    idempotency_key: str | None = Field(default=None, max_length=120)


class SimulatePaymentRequest(BaseModel):
    amount_paise: PositiveMoney | None = None
    payment_method: PaymentMethod = PaymentMethod.UPI
    payment_reference: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=300)


class SimulatePaymentOut(BaseModel):
    invoice: DetailOut
    transaction_id: str
    payment_id: str
    allocation_id: str
    amount_paise: int
    outstanding_paise: int
    data_mode: Literal["simulated"] = "simulated"


class InvoiceMutationOut(BaseModel):
    invoice: DetailOut
    event_id: str | None = None


SummaryOut.model_rebuild()
