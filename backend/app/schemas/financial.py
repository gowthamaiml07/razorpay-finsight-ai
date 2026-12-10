from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator

from app.core.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    DocumentProcessingStatus,
    DocumentType,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    ReconciliationStatus,
    RefundStatus,
    ReportStatus,
    ReportType,
    SettlementStatus,
    SimulationStateStatus,
    TaxReferenceType,
    VerificationStatus,
)
from app.schemas.reconciliation import SummaryOut

Money = Annotated[int, Field(strict=True, ge=0)]
SignedMoney = Annotated[int, Field(strict=True)]
T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = {"from_attributes": True}


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class CollectionQuery(BaseModel):
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    search: str | None = Field(default=None, max_length=120)
    status: str | None = Field(default=None, max_length=60)
    start_date: datetime | None = None
    end_date: datetime | None = None
    payment_method: PaymentMethod | None = None
    sort_by: str = Field(default="created_at", max_length=60)
    sort_order: Literal["asc", "desc"] = "desc"

    @model_validator(mode="after")
    def validate_dates(self) -> "CollectionQuery":
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must be before or equal to end_date")
        return self


class MerchantOut(ORMModel):
    id: str
    merchant_code: str
    business_name: str
    business_category: str
    email: str
    currency: str
    timezone: str
    status: MerchantStatus
    created_at: datetime
    updated_at: datetime


class SettingsOut(ORMModel):
    timezone: str
    currency: str
    notification_preferences: dict
    simulation_preferences: dict


class DatabaseHealthOut(BaseModel):
    status: Literal["ok", "unavailable"]
    database: str
    ready: bool
    checked_at: datetime
    latency_ms: int
    pool_size: int
    checked_database: str | None = None


class SimulationStatusOut(BaseModel):
    status: SimulationStateStatus
    speed: int
    interval_ms: int
    total_events_generated: int
    last_event_at: datetime | None
    supported_event_types: tuple[str, ...]
    phase_label: str = "Not implemented until Phase 04"


class TransactionOut(ORMModel):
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
    net_paise: int = 0

    @model_validator(mode="after")
    def calculate_net_paise(self) -> "TransactionOut":
        self.net_paise = self.amount_paise - self.fee_paise - self.gst_paise
        return self


class TransactionDetailOut(TransactionOut):
    pass


class TransactionCreate(BaseModel):
    id: str | None = None
    payment_id: str = Field(min_length=1, max_length=80)
    order_id: str = Field(min_length=1, max_length=80)
    customer_reference: str = Field(min_length=1, max_length=120)
    amount_paise: Money
    payment_method: PaymentMethod
    payment_status: PaymentStatus = PaymentStatus.CREATED
    fee_paise: Money = 0
    gst_paise: Money = 0
    captured_at: datetime | None = None
    data_source: DataSource = DataSource.SYNTHETIC


class SettlementOut(ORMModel):
    id: str
    merchant_id: str
    settlement_reference: str
    gross_amount_paise: int
    refund_amount_paise: int
    fee_amount_paise: int
    gst_amount_paise: int
    adjustment_amount_paise: int
    expected_payout_paise: int
    actual_payout_paise: int
    settlement_status: SettlementStatus
    utr_reference: str | None
    settlement_date: datetime
    created_at: datetime
    updated_at: datetime
    data_source: DataSource
    difference_paise: int = 0

    @model_validator(mode="after")
    def calculate_difference_paise(self) -> "SettlementOut":
        self.difference_paise = self.actual_payout_paise - self.expected_payout_paise
        return self


class SettlementItemOut(ORMModel):
    id: str
    merchant_id: str
    settlement_id: str
    transaction_id: str
    amount_paise: int
    fee_paise: int
    gst_paise: int
    refund_paise: int
    net_amount_paise: int
    created_at: datetime


class SettlementCreate(BaseModel):
    id: str | None = None
    settlement_reference: str = Field(min_length=1, max_length=80)
    gross_amount_paise: Money
    refund_amount_paise: Money
    fee_amount_paise: Money
    gst_amount_paise: Money
    adjustment_amount_paise: SignedMoney
    actual_payout_paise: Money
    settlement_status: SettlementStatus
    utr_reference: str | None = Field(default=None, max_length=80)
    settlement_date: datetime
    data_source: DataSource = DataSource.SYNTHETIC

    @property
    def expected_payout_paise(self) -> int:
        return (
            self.gross_amount_paise
            - self.refund_amount_paise
            - self.fee_amount_paise
            - self.gst_amount_paise
            + self.adjustment_amount_paise
        )

    @model_validator(mode="after")
    def validate_expected_nonnegative(self) -> "SettlementCreate":
        if self.expected_payout_paise < 0:
            raise ValueError("expected payout cannot be negative")
        return self


class SettlementItemCreate(BaseModel):
    id: str | None = None
    transaction_id: str = Field(min_length=1, max_length=36)
    amount_paise: Money
    fee_paise: Money = 0
    gst_paise: Money = 0
    refund_paise: Money = 0
    net_amount_paise: Money


class RefundOut(ORMModel):
    id: str
    merchant_id: str
    transaction_id: str
    refund_reference: str
    amount_paise: int
    refund_status: RefundStatus
    refund_reason: str
    initiated_at: datetime
    processed_at: datetime | None
    created_at: datetime
    data_source: DataSource


class RefundCreate(BaseModel):
    id: str | None = None
    transaction_id: str = Field(min_length=1, max_length=36)
    refund_reference: str = Field(min_length=1, max_length=80)
    amount_paise: Money
    refund_reason: str = Field(min_length=1, max_length=300)
    refund_status: RefundStatus = RefundStatus.PENDING
    initiated_at: datetime
    processed_at: datetime | None = None
    data_source: DataSource = DataSource.SYNTHETIC


class InvoiceItemOut(ORMModel):
    id: str
    merchant_id: str
    invoice_id: str
    description: str
    quantity: int
    unit_price_paise: int
    tax_amount_paise: int
    total_amount_paise: int


class InvoiceOut(ORMModel):
    id: str
    merchant_id: str
    invoice_number: str
    customer_reference: str
    subtotal_paise: int
    tax_amount_paise: int
    total_amount_paise: int
    invoice_status: InvoiceStatus
    issued_at: datetime
    due_at: datetime
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime
    data_source: DataSource


class InvoiceItemCreate(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    quantity: int = Field(ge=1)
    unit_price_paise: Money
    tax_amount_paise: Money = 0

    @property
    def total_amount_paise(self) -> int:
        return self.quantity * self.unit_price_paise + self.tax_amount_paise


class InvoiceCreate(BaseModel):
    id: str | None = None
    invoice_number: str = Field(min_length=1, max_length=80)
    customer_reference: str = Field(min_length=1, max_length=160)
    items: list[InvoiceItemCreate] = Field(min_length=1)
    invoice_status: InvoiceStatus = InvoiceStatus.DRAFT
    issued_at: datetime
    due_at: datetime
    paid_at: datetime | None = None
    data_source: DataSource = DataSource.SYNTHETIC

    @model_validator(mode="after")
    def validate_dates(self) -> "InvoiceCreate":
        if self.due_at < self.issued_at:
            raise ValueError("due_at must be after issued_at")
        if self.invoice_status == InvoiceStatus.PAID and self.paid_at is None:
            raise ValueError("paid invoices require paid_at")
        return self


class TaxRecordOut(ORMModel):
    id: str
    merchant_id: str
    reference_type: TaxReferenceType
    reference_id: str
    taxable_amount_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    tax_period: str
    created_at: datetime


class TaxRecordCreate(BaseModel):
    id: str | None = None
    reference_type: TaxReferenceType
    reference_id: str = Field(min_length=1, max_length=80)
    taxable_amount_paise: Money
    cgst_paise: Money
    sgst_paise: Money
    igst_paise: Money = 0
    tax_period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")

    @property
    def total_tax_paise(self) -> int:
        return self.cgst_paise + self.sgst_paise + self.igst_paise


class TaxSummaryOut(BaseModel):
    period: str
    processing_fee_gst_paise: int
    sales_gst_paise: int
    invoice_gst_paise: int
    total_tax_paise: int
    record_count: int
    generated_at: datetime
    note: str = "Processing-fee GST and merchant-sales GST are reported separately."


class AlertOut(ORMModel):
    id: str
    merchant_id: str
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    description: str
    entity_type: str
    entity_id: str
    alert_status: AlertStatus
    created_at: datetime
    read_at: datetime | None
    resolved_at: datetime | None


class AlertCreate(BaseModel):
    id: str | None = None
    alert_type: AlertType
    severity: AlertSeverity
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    entity_type: str = Field(min_length=1, max_length=60)
    entity_id: str = Field(min_length=1, max_length=80)
    alert_status: AlertStatus = AlertStatus.OPEN


class ReportOut(ORMModel):
    id: str
    merchant_id: str
    report_type: ReportType
    period_start: datetime
    period_end: datetime
    report_status: ReportStatus
    storage_path: str | None
    created_at: datetime


class DocumentOut(ORMModel):
    id: str
    merchant_id: str
    document_type: DocumentType
    original_filename: str
    storage_path: str
    mime_type: str
    file_size: int
    checksum: str
    processing_status: DocumentProcessingStatus
    uploaded_at: datetime
    processed_at: datetime | None


class BreakdownItemOut(BaseModel):
    label: str
    amount_paise: int
    color: str


class MonthlyPointOut(BaseModel):
    label: str
    sales_paise: int
    refunds_paise: int
    expected_payout_paise: int
    actual_payout_paise: int


class InsightOut(BaseModel):
    id: str
    category: str
    severity: AlertSeverity
    title: str
    detail: str
    impact_paise: int


class DashboardSummaryOut(BaseModel):
    period_start: datetime
    period_end: datetime
    gross_sales_paise: int
    refunds_paise: int
    fees_paise: int
    processing_fee_gst_paise: int
    adjustments_paise: int
    expected_payout_paise: int
    actual_payout_paise: int
    settlement_difference_paise: int
    transaction_count: int
    settlement_count: int
    payment_methods: list[BreakdownItemOut]
    settlements: list[BreakdownItemOut]
    monthly_points: list[MonthlyPointOut]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class DashboardActivityOut(BaseModel):
    recent_transactions: list[TransactionOut]
    insights: list[InsightOut]
    alerts: list[AlertOut]
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class DashboardRangeOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    comparison_label: str
    comparison_start: datetime
    comparison_end: datetime
    granularity: Literal["hour", "day", "week", "month"]
    timezone: str = "Asia/Kolkata"


class MetricComparisonOut(BaseModel):
    key: str
    label: str
    value: int
    previous_value: int
    change_bps: int
    unit: Literal["paise", "bps", "count"]
    caption: str


class DashboardTrendPointOut(BaseModel):
    label: str
    start: datetime
    sales_paise: int
    refunds_paise: int
    fees_paise: int
    net_payout_paise: int
    transaction_count: int


class DashboardTrendOut(BaseModel):
    granularity: Literal["hour", "day", "week", "month"]
    points: list[DashboardTrendPointOut]


class DashboardBreakdownItemOut(BaseModel):
    label: str
    amount_paise: int
    transaction_count: int
    percentage_bps: int
    color: str


class SettlementBreakdownItemOut(BaseModel):
    label: str
    status: str
    settlement_count: int
    expected_payout_paise: int
    actual_payout_paise: int
    percentage_bps: int
    color: str


class DashboardDeductionsOut(BaseModel):
    gross_sales_paise: int
    refunds_paise: int
    fees_paise: int
    processing_gst_paise: int
    adjustments_paise: int
    expected_payout_paise: int
    actual_payout_paise: int
    variance_paise: int


class DashboardInsightOut(BaseModel):
    id: str
    rule_id: str
    category: str
    severity: AlertSeverity
    title: str
    detail: str
    impact_paise: int
    href: str
    evidence: list[str]


class FinancialHealthCheckOut(BaseModel):
    id: str
    label: str
    status: Literal["ok", "warning", "danger"]
    detail: str
    observed_at: datetime
    href: str


class DashboardOverviewOut(BaseModel):
    selected_range: DashboardRangeOut
    kpis: dict[str, MetricComparisonOut]
    trend: DashboardTrendOut
    payment_methods: list[DashboardBreakdownItemOut]
    settlement_breakdown: list[SettlementBreakdownItemOut]
    deductions: DashboardDeductionsOut
    recent_transactions: list[TransactionOut]
    upcoming_settlements: list[SettlementOut]
    insights: list[DashboardInsightOut]
    health: list[FinancialHealthCheckOut]
    reconciliation: SummaryOut | None = None
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class FinancialMetricsOut(BaseModel):
    period_start: datetime
    period_end: datetime
    refund_count: int
    processed_refund_count: int
    pending_refund_count: int
    failed_refund_count: int
    refunded_paise: int
    invoice_count: int
    paid_invoice_count: int
    outstanding_invoice_count: int
    billed_paise: int
    invoice_tax_paise: int
    alert_count: int
    open_alert_count: int
    monitoring_alert_count: int
    resolved_alert_count: int
    document_count: int
    processed_document_count: int
    tax_record_count: int
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class EventOutboxOut(BaseModel):
    event_id: str
    event_type: str
    merchant_id: str
    occurred_at: datetime
    entity_id: str
    payload: dict
    created_at: datetime
    published_at: datetime | None


class VerificationOut(BaseModel):
    message_id: str
    verification_status: VerificationStatus
    citation_count: int


class PaymentStatusUpdate(BaseModel):
    payment_status: PaymentStatus


class RefundStatusUpdate(BaseModel):
    refund_status: RefundStatus


class SettlementStatusUpdate(BaseModel):
    settlement_status: SettlementStatus
