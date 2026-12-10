from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.report_periods import DATE_BASES, GROUPINGS, RANGE_PRESETS
from app.services.report_templates import TEMPLATES

ReportFormat = Literal["csv", "xlsx", "pdf"]
ReportLifecycle = Literal["queued", "processing", "completed", "failed", "cancelled"]

FILTER_KEYS = (
    "payment_method",
    "transaction_status",
    "settlement_status",
    "refund_status",
    "invoice_status",
    "customer_reference",
    "min_amount_paise",
    "max_amount_paise",
    "tax_category",
    "reconciliation_status",
    "search",
)


class ReportConfigIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str = Field(min_length=3, max_length=80)
    name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    range_key: str | None = Field(default=None, max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    financial_year: str | None = Field(default=None, max_length=9)
    quarter: Literal["Q1", "Q2", "Q3", "Q4"] | None = None
    date_basis: str = Field(default="captured_at", max_length=60)
    filters: dict[str, Any] = Field(default_factory=dict)
    columns: list[str] = Field(default_factory=list)
    grouping: str = Field(default="none", max_length=40)
    export_format: ReportFormat = "csv"
    include_comparison: bool = False
    idempotency_key: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def validate_configuration(self) -> "ReportConfigIn":
        template = TEMPLATES.get(self.template_id)
        if template is None:
            raise ValueError("Unknown report template.")
        if self.range_key is not None and self.range_key not in RANGE_PRESETS:
            raise ValueError("Unsupported report range.")
        if self.date_basis not in DATE_BASES or self.date_basis not in template.date_bases:
            raise ValueError("Date basis is not supported by this template.")
        if self.grouping not in GROUPINGS or (self.grouping != "none" and self.grouping not in template.groupings):
            raise ValueError("Grouping is not supported by this template.")
        allowed_filters = set(template.filters) | {"search"}
        unknown_filters = sorted(set(self.filters) - allowed_filters)
        if unknown_filters:
            raise ValueError(f"Unsupported filters: {', '.join(unknown_filters)}")
        if len(self.columns) > len(template.columns):
            raise ValueError("Too many report columns.")
        allowed_columns = {key for key, _ in template.columns}
        unknown_columns = [key for key in self.columns if key not in allowed_columns]
        if unknown_columns:
            raise ValueError(f"Unsupported report columns: {', '.join(unknown_columns)}")
        if len(set(self.columns)) != len(self.columns):
            raise ValueError("Report columns must be unique.")
        for key in ("min_amount_paise", "max_amount_paise"):
            if key in self.filters and self.filters[key] is not None:
                value = self.filters[key]
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ValueError(f"{key} must be a non-negative integer.")
        lower, upper = self.filters.get("min_amount_paise"), self.filters.get("max_amount_paise")
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("min_amount_paise cannot exceed max_amount_paise.")
        for key in (
            "payment_method",
            "transaction_status",
            "settlement_status",
            "refund_status",
            "invoice_status",
            "customer_reference",
            "tax_category",
            "reconciliation_status",
            "search",
        ):
            if key in self.filters and self.filters[key] is not None and not isinstance(self.filters[key], str):
                raise ValueError(f"{key} must be a string.")
            if key in self.filters and isinstance(self.filters[key], str) and len(self.filters[key]) > 120:
                raise ValueError(f"{key} is too long.")
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            raise ValueError("start_date must be before end_date.")
        return self

    @field_validator("columns")
    @classmethod
    def normalize_columns(cls, values: list[str]) -> list[str]:
        return [value for value in values if value]


class ReportConfigurationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=1000)
    config: ReportConfigIn


class ReportConfigurationPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    config: ReportConfigIn | None = None


class ReportConfigurationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    name: str
    description: str
    template_id: str
    config: dict[str, Any]
    relative_period: bool
    created_at: datetime
    updated_at: datetime


class ScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configuration_id: str = Field(min_length=1, max_length=36)
    name: str = Field(min_length=2, max_length=200)
    frequency: Literal["daily", "weekly", "monthly", "quarterly"] = "daily"
    time_ist: str = Field(default="09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    enabled: bool = True


class SchedulePatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    frequency: Literal["daily", "weekly", "monthly", "quarterly"] | None = None
    time_ist: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    enabled: bool | None = None


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    configuration_id: str
    name: str
    frequency: str
    time_ist: str
    next_run_at: datetime
    last_run_at: datetime | None
    enabled: bool
    last_result: str | None
    created_at: datetime
    updated_at: datetime


class ScheduleRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    schedule_id: str
    occurrence_key: str
    report_id: str | None
    run_status: str
    started_at: datetime
    finished_at: datetime | None
    error_message: str | None


class ReportPreviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: ReportConfigIn
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=25, ge=1, le=100)


class PreviewOut(BaseModel):
    title: str
    template_id: str
    template_name: str
    period: dict[str, str]
    date_basis: str
    merchant: dict[str, str]
    generated_at: datetime
    live_preview: bool = True
    summary: dict[str, Any]
    comparison: dict[str, Any] | None = None
    charts: list[dict[str, Any]]
    insights: list[dict[str, Any]] = Field(default_factory=list)
    columns: list[dict[str, str]]
    filters: dict[str, Any]
    rows: list[dict[str, Any]]
    total_records: int
    page: int
    page_size: int
    grouping: str
    calculation_definitions: list[str]
    limitations: list[str]
    evidence_coverage: dict[str, Any]
    synthetic_data_notice: str


class GeneratedReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    configuration_id: str | None
    schedule_id: str | None
    idempotency_key: str
    name: str
    template_id: str
    report_status: ReportLifecycle
    export_format: ReportFormat
    config: dict[str, Any]
    period_start: datetime
    period_end: datetime
    period_label: str
    date_basis: str
    currency: str
    calculation_version: str
    source_cutoff: datetime | None
    generated_at: datetime | None
    record_count: int
    totals: dict[str, Any]
    file_name: str | None
    file_size: int | None
    checksum: str | None
    error_message: str | None
    retry_of: str | None
    created_at: datetime
    updated_at: datetime
    has_download: bool = False


class GenerateReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: ReportConfigIn
    configuration_id: str | None = Field(default=None, max_length=36)
    idempotency_key: str | None = Field(default=None, max_length=160)


class ReportRecordPageOut(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReportEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    report_id: str
    source_type: str
    source_id: str
    recorded_value_paise: int | None
    calculation_definition: str
    date_cohort: str
    source_resource: str
    recorded_at: datetime | None


class SummaryOut(BaseModel):
    total_reports: int
    reports_this_month: int
    completed_reports: int
    pending_reports: int
    failed_reports: int
    templates_available: int
    saved_configurations: int
    scheduled_reports: int
    total_export_bytes: int
    most_recent_report: GeneratedReportOut | None
    generated_at: datetime
    data_source: str = "generated_reports"
    synthetic_data_notice: str


class AssistantContextOut(BaseModel):
    report_id: str
    template_id: str
    period: dict[str, str]
    suggested_questions: list[str]
    context: dict[str, Any]
    ai_status: str = "development_not_configured"
    synthetic_data_notice: str
