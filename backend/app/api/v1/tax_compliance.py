from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.core.enums import TaxReferenceType
from app.core.errors import APIError
from app.schemas.tax_compliance import (
    DataQualityStatus,
    ReconciliationV2Status,
    ReportType,
    TaxComplianceEnvelopeOut,
    TaxComplianceQuery,
    TaxReviewNoteOut,
    TaxReviewNoteUpsertIn,
    TaxReviewReminderCreateIn,
    TaxReviewReminderOut,
    TaxReviewReminderPatchIn,
)
from app.services.tax_compliance import TaxComplianceService

router = APIRouter(prefix="/tax/intelligence", tags=["tax-compliance"])
alias_router = APIRouter(prefix="/tax/compliance", tags=["tax-compliance"], include_in_schema=False)

PeriodParam = Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
RangeParam = Annotated[
    Literal["today", "yesterday", "7d", "30d", "90d", "365d", "12m", "this_month", "last_month", "custom"] | None,
    Query(max_length=30, alias="range"),
]
DateBasisParam = Annotated[Literal["created_at", "tax_period", "issued_at", "captured_at", "settlement_date", "processed_at"], Query()]
GranularityParam = Annotated[Literal["day", "week", "month", "quarter", "year"], Query()]
ReferenceTypeParam = Annotated[TaxReferenceType | None, Query()]
QuarterParam = Annotated[Literal["Q1", "Q2", "Q3", "Q4"] | None, Query()]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]
ReconStatusParam = Annotated[ReconciliationV2Status | None, Query()]
DQStatusParam = Annotated[DataQualityStatus | None, Query()]


def compliance_query(
    period: PeriodParam = None,
    range: RangeParam = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    date_basis: DateBasisParam = "created_at",
    granularity: GranularityParam = "day",
    financial_year: Annotated[str | None, Query(max_length=9)] = None,
    quarter: QuarterParam = None,
    reference_type: ReferenceTypeParam = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    reference_id: Annotated[str | None, Query(max_length=80)] = None,
    payment_method: Annotated[str | None, Query(max_length=40)] = None,
    invoice_status: Annotated[str | None, Query(max_length=40)] = None,
    settlement_id: Annotated[str | None, Query(max_length=80)] = None,
    refund_id: Annotated[str | None, Query(max_length=80)] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    reconciliation_status: ReconStatusParam = None,
    data_quality_status: DQStatusParam = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: Annotated[str, Query(max_length=60)] = "created_at",
    sort_order: SortOrderParam = "desc",
) -> TaxComplianceQuery:
    try:
        return TaxComplianceQuery(
            period=period,
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            granularity=granularity,
            financial_year=financial_year,
            quarter=quarter,
            reference_type=reference_type,
            search=search,
            reference_id=reference_id,
            payment_method=payment_method,
            invoice_status=invoice_status,
            settlement_id=settlement_id,
            refund_id=refund_id,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            reconciliation_status=reconciliation_status,
            data_quality_status=data_quality_status,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    except ValidationError as exc:
        raise APIError(
            422,
            "validation_error",
            "Request validation failed.",
            {
                "errors": [
                    {
                        "loc": [str(part) for part in error.get("loc", ())],
                        "message": str(error.get("msg", "Invalid value.")),
                    }
                    for error in exc.errors()
                ]
            },
        ) from exc


def _register(target: APIRouter) -> None:
    @target.get("/financial-years", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_financial_years")
    def financial_years(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).financial_years(query)

    @target.get("/processing-fees", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_processing_fees")
    def processing_fees(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).processing_fees(query)

    @target.get("/invoice-gst", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_invoice_gst")
    def invoice_gst(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).invoice_gst(query)

    @target.get("/gst-components", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_gst_components")
    def gst_components(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).gst_components(query)

    @target.get("/gst-rates", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_gst_rates")
    def gst_rates(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).gst_rates(query)

    @target.get("/settlement-deductions", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_settlement_deductions")
    def settlement_deductions(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).settlement_deductions(query)

    @target.get("/refund-adjustments", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_refund_adjustments")
    def refund_adjustments(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).refund_adjustments(query)

    @target.get("/credit-adjustments", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_credit_adjustments")
    def credit_adjustments(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).credit_adjustments(query)

    @target.get("/reconciliation-v2", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_reconciliation_v2")
    def reconciliation_v2(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).reconciliation_v2(query)

    @target.get("/data-quality", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_data_quality")
    def data_quality(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).data_quality(query)

    @target.get("/insights", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_insights")
    def insights(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).insights(query)

    @target.get("/evidence", response_model=TaxComplianceEnvelopeOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_evidence")
    def evidence(db: DbSession, query: TaxComplianceQuery = Depends(compliance_query)) -> TaxComplianceEnvelopeOut:
        return TaxComplianceService(db).evidence(query)

    @target.get("/review-note", response_model=TaxReviewNoteOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_review_note_get")
    def get_review_note(
        db: DbSession,
        financial_year: Annotated[str, Query(min_length=4, max_length=9)],
        tax_period: PeriodParam = None,
    ) -> TaxReviewNoteOut:
        return TaxComplianceService(db).get_review_note(financial_year, tax_period)

    @target.put("/review-note", response_model=TaxReviewNoteOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_review_note_put")
    def put_review_note(db: DbSession, payload: TaxReviewNoteUpsertIn) -> TaxReviewNoteOut:
        return TaxComplianceService(db).upsert_review_note(payload)

    @target.get("/review-reminders", response_model=list[TaxReviewReminderOut], operation_id=f"{target.prefix.replace('/','_').strip('_')}_review_reminders_get")
    def get_review_reminders(
        db: DbSession,
        financial_year: Annotated[str | None, Query(min_length=4, max_length=9)] = None,
    ) -> list[TaxReviewReminderOut]:
        return TaxComplianceService(db).list_review_reminders(financial_year)

    @target.post("/review-reminders", response_model=TaxReviewReminderOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_review_reminders_post")
    def post_review_reminder(db: DbSession, payload: TaxReviewReminderCreateIn) -> TaxReviewReminderOut:
        return TaxComplianceService(db).create_review_reminder(payload)

    @target.patch("/review-reminders/{reminder_id}", response_model=TaxReviewReminderOut, operation_id=f"{target.prefix.replace('/','_').strip('_')}_review_reminders_patch")
    def patch_review_reminder(db: DbSession, reminder_id: str, payload: TaxReviewReminderPatchIn) -> TaxReviewReminderOut:
        return TaxComplianceService(db).patch_review_reminder(reminder_id, payload)

    @target.get("/reports/export", operation_id=f"{target.prefix.replace('/','_').strip('_')}_reports_export")
    def reports_export(
        db: DbSession,
        report: ReportType = Query(...),
        format: Literal["csv", "pdf"] = Query(default="csv"),
        query: TaxComplianceQuery = Depends(compliance_query),
    ) -> Response:
        return TaxComplianceService(db).export_report(report, format, query)


_register(router)
_register(alias_router)


