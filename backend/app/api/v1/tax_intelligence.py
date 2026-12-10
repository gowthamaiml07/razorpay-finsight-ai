from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.core.enums import TaxReferenceType
from app.core.errors import APIError
from app.schemas.tax_intelligence import (
    TaxAdjustmentsOut,
    TaxAnomaliesOut,
    TaxBreakdownOut,
    TaxEvidenceEntryOut,
    TaxFilingChecklistOut,
    TaxIntelligenceQuery,
    TaxLinkedSourceOut,
    TaxPageOut,
    TaxPeriodsOut,
    TaxReconciliationOut,
    TaxRecordDetailOut,
    TaxSummaryOut,
    TaxTimelineOut,
    TaxTrendOut,
)
from app.services.tax_intelligence import TaxIntelligenceService

router = APIRouter(prefix="/tax/intelligence", tags=["tax-intelligence"])

PeriodParam = Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
RangeParam = Annotated[
    Literal[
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
    | None,
    Query(max_length=30),
]
DateBasisParam = Annotated[Literal["created_at", "tax_period"], Query()]
GranularityParam = Annotated[Literal["day", "week", "month"], Query()]
ReferenceTypeParam = Annotated[TaxReferenceType | None, Query()]
SortByParam = Annotated[
    Literal[
        "created_at",
        "tax_period",
        "reference_type",
        "reference_id",
        "taxable_amount_paise",
        "cgst_paise",
        "sgst_paise",
        "igst_paise",
        "total_tax_paise",
        "id",
    ],
    Query(),
]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]


def intelligence_query(
    period: PeriodParam = None,
    range: RangeParam = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    date_basis: DateBasisParam = "created_at",
    granularity: GranularityParam = "day",
    reference_type: ReferenceTypeParam = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    reference_id: Annotated[str | None, Query(max_length=80)] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: SortByParam = "created_at",
    sort_order: SortOrderParam = "desc",
) -> TaxIntelligenceQuery:
    try:
        return TaxIntelligenceQuery(
            period=period,
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            granularity=granularity,
            reference_type=reference_type,
            search=search,
            reference_id=reference_id,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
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


@router.get("/summary", response_model=TaxSummaryOut)
def tax_summary(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxSummaryOut:
    return TaxIntelligenceService(db).summary(query)


@router.get("/trends", response_model=TaxTrendOut)
def tax_trends(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxTrendOut:
    return TaxIntelligenceService(db).trends(query)


@router.get("/breakdown", response_model=TaxBreakdownOut)
def tax_breakdown(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxBreakdownOut:
    return TaxIntelligenceService(db).breakdown(query)


@router.get("/periods", response_model=TaxPeriodsOut)
def tax_periods(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxPeriodsOut:
    return TaxIntelligenceService(db).periods(query)


@router.get("/anomalies", response_model=TaxAnomaliesOut)
def tax_anomalies(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxAnomaliesOut:
    return TaxIntelligenceService(db).anomalies(query)


@router.get("/reconciliation", response_model=TaxReconciliationOut)
def tax_reconciliation(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxReconciliationOut:
    return TaxIntelligenceService(db).reconciliation(query)


@router.get("/filing-checklist", response_model=TaxFilingChecklistOut)
def tax_filing_checklist(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxFilingChecklistOut:
    return TaxIntelligenceService(db).filing_checklist(query)


@router.get("/explorer", response_model=TaxPageOut)
def tax_explorer(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)) -> TaxPageOut:
    return TaxIntelligenceService(db).explorer(query)


@router.get("/export")
def tax_export(db: DbSession, query: TaxIntelligenceQuery = Depends(intelligence_query)):
    return TaxIntelligenceService(db).export_rows(query)


@router.get("/records/{record_id}/detail", response_model=TaxRecordDetailOut)
def tax_record_detail(db: DbSession, record_id: str) -> TaxRecordDetailOut:
    return TaxIntelligenceService(db).detail(record_id)


@router.get("/records/{record_id}/evidence", response_model=list[TaxEvidenceEntryOut])
def tax_record_evidence(db: DbSession, record_id: str) -> list[TaxEvidenceEntryOut]:
    return TaxIntelligenceService(db).evidence(record_id)


@router.get("/records/{record_id}/linked-source", response_model=TaxLinkedSourceOut)
def tax_record_linked_source(db: DbSession, record_id: str) -> TaxLinkedSourceOut:
    return TaxIntelligenceService(db).linked_source(record_id)


@router.get("/records/{record_id}/timeline", response_model=TaxTimelineOut)
def tax_record_timeline(db: DbSession, record_id: str) -> TaxTimelineOut:
    return TaxIntelligenceService(db).timeline(record_id)


@router.get("/records/{record_id}/adjustments", response_model=TaxAdjustmentsOut)
def tax_record_adjustments(db: DbSession, record_id: str) -> TaxAdjustmentsOut:
    return TaxIntelligenceService(db).adjustments(record_id)
