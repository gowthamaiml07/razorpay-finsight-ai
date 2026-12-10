from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import DataSource, TaxReferenceType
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
DateBasis = Literal["created_at", "tax_period"]
Granularity = Literal["day", "week", "month"]
SortOrder = Literal["asc", "desc"]
ReconciliationStatus = Literal["matched", "variance", "missing", "no_records"]

NO_RECORDED_ADJUSTMENT_NOTE = "No signed tax adjustment is recorded for this tax record."

NO_RECONCILIATION_SOURCE_NOTE = "No linked transaction or invoice was found for this tax record."


class TaxIntelligenceQuery(BaseModel):
    period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    range_key: RangeKey | None = None
    start_date: date | None = None
    end_date: date | None = None
    date_basis: DateBasis = "created_at"
    granularity: Granularity = "day"
    reference_type: TaxReferenceType | None = None
    search: str | None = Field(default=None, max_length=120)
    reference_id: str | None = Field(default=None, max_length=80)
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: str = Field(default="created_at", max_length=60)
    sort_order: SortOrder = "desc"

    @model_validator(mode="after")
    def validate_query(self) -> "TaxIntelligenceQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class TaxCohortOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    timezone: str = "Asia/Kolkata"


class TaxSummaryOut(BaseModel):
    cohort: TaxCohortOut
    period: str | None
    date_basis: DateBasis
    kpis: dict[str, int]
    metrics: dict[str, int]
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxTrendPointOut(BaseModel):
    start: datetime
    label: str
    taxable_amount_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    signed_adjustment_paise: int
    adjusted_tax_paise: int
    record_count: int


class TaxTrendOut(BaseModel):
    cohort: TaxCohortOut
    period: str | None
    date_basis: DateBasis
    granularity: Granularity
    points: list[TaxTrendPointOut]
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxReferenceBreakdownOut(BaseModel):
    reference_type: TaxReferenceType
    record_count: int
    taxable_amount_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    signed_adjustment_paise: int
    adjusted_tax_paise: int
    share_bps: int


class TaxPeriodBreakdownOut(BaseModel):
    tax_period: str
    record_count: int
    total_tax_paise: int
    signed_adjustment_paise: int
    adjusted_tax_paise: int


class TaxBreakdownOut(BaseModel):
    cohort: TaxCohortOut
    components: dict[str, int]
    by_reference_type: list[TaxReferenceBreakdownOut]
    by_tax_period: list[TaxPeriodBreakdownOut]
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxPeriodOut(BaseModel):
    tax_period: str
    record_count: int
    taxable_amount_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    signed_adjustment_paise: int
    adjusted_tax_paise: int
    first_recorded_at: datetime
    last_recorded_at: datetime


class TaxPeriodsOut(BaseModel):
    cohort: TaxCohortOut
    items: list[TaxPeriodOut]
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxAnomalyOut(BaseModel):
    id: str
    anomaly_type: str
    severity: str
    reference_type: TaxReferenceType
    record_id: str | None
    reference_id: str
    tax_period: str
    message: str
    observed_paise: int
    expected_paise: int
    difference_paise: int
    source: str


class TaxAnomaliesOut(BaseModel):
    cohort: TaxCohortOut
    items: list[TaxAnomalyOut]
    total: int
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxReconciliationRowOut(BaseModel):
    reference_type: TaxReferenceType
    record_count: int
    declared_taxable_paise: int
    declared_tax_paise: int
    transaction_gst_paise: int
    settlement_gst_paise: int
    expected_tax_paise: int
    signed_adjustment_paise: int
    adjusted_declared_paise: int
    difference_paise: int
    status: ReconciliationStatus
    note: str


class TaxReconciliationOut(BaseModel):
    cohort: TaxCohortOut
    rows: list[TaxReconciliationRowOut]
    overall_status: ReconciliationStatus
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class FilingChecklistItemOut(BaseModel):
    key: str
    label: str
    status: Literal["ready", "review", "unavailable"]
    detail: str
    evidence: str


class TaxFilingChecklistOut(BaseModel):
    cohort: TaxCohortOut
    period: str | None
    items: list[FilingChecklistItemOut]
    ready_count: int
    review_count: int
    note: str
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"


class TaxRecordRowOut(BaseModel):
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
    signed_adjustment_paise: int
    adjusted_tax_paise: int
    reconciliation_status: ReconciliationStatus
    linked_reference: str | None


class TaxPageOut(Page[TaxRecordRowOut]):
    pass


class TaxLinkedSourceOut(BaseModel):
    reference_type: TaxReferenceType
    reference_id: str
    source_kind: Literal["transaction", "invoice", "unavailable"]
    source_id: str | None
    display_reference: str | None
    fields: dict[str, str | int | None]
    navigation_action: str | None
    note: str


class TaxRecordDetailOut(TaxRecordRowOut):
    linked_source: TaxLinkedSourceOut
    anomaly_count: int
    adjustment_count: int
    note: str
    data_freshness_at: datetime


class TaxEvidenceEntryOut(BaseModel):
    type: str
    reference: str
    field: str
    value: str | int | None
    timestamp: datetime | None
    source: str
    navigation_action: str
    recorded: bool = True


class TaxTimelineEntryOut(BaseModel):
    id: str
    event_type: str
    title: str
    description: str
    occurred_at: datetime
    entity_id: str
    source: str
    recorded: bool = True


class TaxTimelineOut(BaseModel):
    record_id: str
    items: list[TaxTimelineEntryOut]
    total: int
    note: str


class TaxAdjustmentOut(ORMModel):
    id: str
    merchant_id: str
    transaction_id: str
    refund_id: str
    tax_record_id: str
    allocation_sequence: int
    adjustment_type: str
    taxable_amount_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    tax_period: str
    reason: str
    created_at: datetime
    data_source: DataSource


class TaxAdjustmentsOut(BaseModel):
    record_id: str
    items: list[TaxAdjustmentOut]
    total: int
    signed_total_paise: int
    note: str
