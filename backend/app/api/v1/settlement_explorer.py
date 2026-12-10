from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.core.errors import APIError
from app.schemas.financial import Page
from app.schemas.settlement_explorer import (
    NestedQuery,
    SettlementAdjustmentRowOut,
    SettlementDetailOut,
    SettlementDiscrepancyOut,
    SettlementEvidenceOut,
    SettlementExplorerQuery,
    SettlementExplorerRowOut,
    SettlementExplorerSummaryOut,
    SettlementRefundRowOut,
    SettlementTimelineEntryOut,
    SettlementTransactionRowOut,
    SettlementTrendOut,
)
from app.services.settlement_explorer import SettlementExplorerService

router = APIRouter(prefix="/settlements", tags=["settlement-explorer"])

DateBasisParam = Annotated[
    Literal["settlement_date", "created_at", "completed_at"],
    Query(description="completed_at uses the recorded updated_at completion proxy."),
]
StatusParam = Annotated[
    Literal["pending", "processing", "completed", "failed", "all"],
    Query(),
]
ReconciliationParam = Annotated[
    Literal[
        "not_eligible",
        "matched",
        "payout_shortfall",
        "payout_excess",
        "insufficient_evidence",
        "requires_review",
        "all",
    ],
    Query(),
]
DiscrepancyParam = Annotated[Literal["all", "none", "shortfall", "excess"], Query()]
ScheduledParam = Annotated[Literal["all", "upcoming", "not_upcoming"], Query()]
SortByParam = Annotated[
    Literal["settlement_date", "created_at", "expected_payout_paise", "actual_payout_paise", "id"],
    Query(),
]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]
GranularityParam = Annotated[Literal["day", "week", "month"], Query()]


def explorer_query(
    range: Annotated[str | None, Query(max_length=30)] = None,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    date_basis: DateBasisParam = "settlement_date",
    status: StatusParam = "all",
    search: Annotated[str | None, Query(max_length=120)] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    reconciliation_status: ReconciliationParam = "all",
    discrepancy: DiscrepancyParam = "all",
    scheduled_status: ScheduledParam = "all",
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: SortByParam = "settlement_date",
    sort_order: SortOrderParam = "desc",
    granularity: GranularityParam = "day",
) -> SettlementExplorerQuery:
    try:
        return SettlementExplorerQuery(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            status=status,
            search=search,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            reconciliation_status=reconciliation_status,
            discrepancy=discrepancy,
            scheduled_status=scheduled_status,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
            granularity=granularity,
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


def nested_query(
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    search: Annotated[str | None, Query(max_length=120)] = None,
    sort_by: Annotated[str, Query(max_length=60)] = "created_at",
    sort_order: SortOrderParam = "desc",
) -> NestedQuery:
    return NestedQuery(
        page=page,
        page_size=page_size,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/summary", response_model=SettlementExplorerSummaryOut)
def settlement_summary(
    db: DbSession,
    query: SettlementExplorerQuery = Depends(explorer_query),
) -> SettlementExplorerSummaryOut:
    return SettlementExplorerService(db).summary(query)


@router.get("/trends", response_model=SettlementTrendOut)
def settlement_trends(
    db: DbSession,
    query: SettlementExplorerQuery = Depends(explorer_query),
) -> SettlementTrendOut:
    return SettlementExplorerService(db).trends(query)


@router.get("/explorer", response_model=Page[SettlementExplorerRowOut])
def settlement_explorer(
    db: DbSession,
    query: SettlementExplorerQuery = Depends(explorer_query),
) -> Page[SettlementExplorerRowOut]:
    return SettlementExplorerService(db).explorer(query)


@router.get("/export")
def settlement_export(
    db: DbSession,
    query: SettlementExplorerQuery = Depends(explorer_query),
    scope: str = "settlements",
) -> Response:
    return SettlementExplorerService(db).export_settlements(query, scope)


@router.get("/{settlement_id}/detail", response_model=SettlementDetailOut)
def settlement_detail(db: DbSession, settlement_id: str) -> SettlementDetailOut:
    return SettlementExplorerService(db).detail(settlement_id)


@router.get("/{settlement_id}/breakdown")
def settlement_breakdown(db: DbSession, settlement_id: str) -> dict:
    return SettlementExplorerService(db).breakdown(settlement_id).model_dump()


@router.get("/{settlement_id}/transactions", response_model=Page[SettlementTransactionRowOut])
def settlement_transactions(
    db: DbSession,
    settlement_id: str,
    query: NestedQuery = Depends(nested_query),
) -> Page[SettlementTransactionRowOut]:
    return SettlementExplorerService(db).transactions(settlement_id, query)


@router.get("/{settlement_id}/refunds", response_model=Page[SettlementRefundRowOut])
def settlement_refunds(
    db: DbSession,
    settlement_id: str,
    query: NestedQuery = Depends(nested_query),
) -> Page[SettlementRefundRowOut]:
    return SettlementExplorerService(db).refunds(settlement_id, query)


@router.get("/{settlement_id}/adjustments", response_model=Page[SettlementAdjustmentRowOut])
def settlement_adjustments(
    db: DbSession,
    settlement_id: str,
    query: NestedQuery = Depends(nested_query),
) -> Page[SettlementAdjustmentRowOut]:
    return SettlementExplorerService(db).adjustments(settlement_id, query)


@router.get("/{settlement_id}/timeline", response_model=list[SettlementTimelineEntryOut])
def settlement_timeline(db: DbSession, settlement_id: str) -> list[SettlementTimelineEntryOut]:
    return SettlementExplorerService(db).timeline(settlement_id)


@router.get("/{settlement_id}/evidence", response_model=list[SettlementEvidenceOut])
def settlement_evidence(db: DbSession, settlement_id: str) -> list[SettlementEvidenceOut]:
    return SettlementExplorerService(db).evidence(settlement_id)


@router.get("/{settlement_id}/discrepancy", response_model=SettlementDiscrepancyOut)
def settlement_discrepancy(db: DbSession, settlement_id: str) -> SettlementDiscrepancyOut:
    return SettlementExplorerService(db).discrepancy(settlement_id)


@router.get("/{settlement_id}/export")
def settlement_record_export(
    db: DbSession,
    settlement_id: str,
    scope: str = "breakdown",
) -> Response:
    return SettlementExplorerService(db).export_settlement(settlement_id, scope)
