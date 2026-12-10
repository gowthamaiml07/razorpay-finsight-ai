from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import TaxReferenceType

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
DateBasis = Literal["created_at", "tax_period", "issued_at", "captured_at", "settlement_date", "processed_at"]
Granularity = Literal["day", "week", "month", "quarter", "year"]
SortOrder = Literal["asc", "desc"]
ReconciliationV2Status = Literal["matched", "difference_detected", "missing_evidence", "not_applicable", "requires_review"]
DataQualityStatus = Literal["informational", "data_inconsistency", "missing_evidence", "review_required", "satisfied", "not_applicable"]
ReviewStatus = Literal["not_reviewed", "under_review", "reviewed_internally", "additional_evidence_required"]
ReportType = Literal[
    "invoice_gst",
    "processing_fees",
    "settlement_deductions",
    "refund_adjustments",
    "credit_adjustments",
    "reconciliation",
    "missing_evidence",
    "period_summary",
    "accountant_review",
]


class TaxComplianceQuery(BaseModel):
    period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    range_key: RangeKey | None = None
    start_date: date | None = None
    end_date: date | None = None
    date_basis: DateBasis = "created_at"
    granularity: Granularity = "day"
    financial_year: str | None = Field(default=None, max_length=9)
    quarter: str | None = Field(default=None, pattern=r"^Q[1-4]$")
    reference_type: TaxReferenceType | None = None
    search: str | None = Field(default=None, max_length=120)
    reference_id: str | None = Field(default=None, max_length=80)
    payment_method: str | None = Field(default=None, max_length=40)
    invoice_status: str | None = Field(default=None, max_length=40)
    settlement_id: str | None = Field(default=None, max_length=80)
    refund_id: str | None = Field(default=None, max_length=80)
    min_amount_paise: int | None = Field(default=None, ge=0)
    max_amount_paise: int | None = Field(default=None, ge=0)
    reconciliation_status: ReconciliationV2Status | None = None
    data_quality_status: DataQualityStatus | None = None
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=200)
    sort_by: str = Field(default="created_at", max_length=60)
    sort_order: SortOrder = "desc"

    @model_validator(mode="after")
    def validate_query(self) -> "TaxComplianceQuery":
        if (
            self.min_amount_paise is not None
            and self.max_amount_paise is not None
            and self.min_amount_paise > self.max_amount_paise
        ):
            raise ValueError("min_amount_paise cannot exceed max_amount_paise")
        return self


class TaxComplianceCohortOut(BaseModel):
    key: str
    label: str
    start: datetime
    end: datetime
    timezone: str = "Asia/Kolkata"
    financial_year: str | None = None
    quarter: str | None = None
    period: str | None = None
    date_basis: str
    window_source: str
    start_inclusive: datetime
    end_exclusive: datetime
    description: str
    commercial_month_basis: str = "calendar_month"


class TaxComplianceEnvelopeOut(BaseModel):
    cohort: TaxComplianceCohortOut
    generated_at: datetime
    data_mode: Literal["synthetic"] = "synthetic"
    note: str
    metrics: dict[str, Any]
    items: list[dict[str, Any]]
    previous_metrics: dict[str, Any] | None = None


class TaxReviewNoteOut(BaseModel):
    merchant_id: str
    financial_year: str
    tax_period: str | None
    status: ReviewStatus
    note: str
    created_at: datetime
    updated_at: datetime


class TaxReviewNoteUpsertIn(BaseModel):
    financial_year: str = Field(min_length=4, max_length=9)
    tax_period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    status: ReviewStatus = "not_reviewed"
    note: str = Field(default="", max_length=5000)


class TaxReviewReminderOut(BaseModel):
    id: str
    merchant_id: str
    title: str
    financial_year: str
    tax_period: str | None
    due_date: date
    completed: bool
    created_at: datetime
    updated_at: datetime


class TaxReviewReminderCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    financial_year: str = Field(min_length=4, max_length=9)
    tax_period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    due_date: date
    completed: bool = False


class TaxReviewReminderPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    financial_year: str | None = Field(default=None, min_length=4, max_length=9)
    tax_period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    due_date: date | None = None
    completed: bool | None = None
