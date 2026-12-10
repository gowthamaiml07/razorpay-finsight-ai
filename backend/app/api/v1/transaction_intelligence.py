from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.core.enums import PaymentMethod, PaymentStatus, RefundStatus, SettlementStatus
from app.core.errors import APIError
from app.schemas.financial import Page
from app.schemas.transaction_intelligence import (
    BreakdownOut,
    DetailOut,
    EvidenceOut,
    ExplorerItemOut,
    FailuresOut,
    InvoiceOut,
    PaymentMethodsOut,
    RefundsOut,
    SettlementsOut,
    SummaryOut,
    TimelineEntryOut,
    TransactionIntelligenceQuery,
    TrendsOut,
)
from app.services.transaction_intelligence import TransactionIntelligenceService

router = APIRouter(prefix="/transactions", tags=["transaction-intelligence"])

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
DateBasisParam = Annotated[Literal["created_at", "captured_at", "updated_at"], Query()]
GranularityParam = Annotated[Literal["hour", "day", "week", "month"], Query()]
SortByParam = Annotated[
    Literal[
        "created_at",
        "updated_at",
        "captured_at",
        "amount_paise",
        "fee_paise",
        "payment_id",
        "id",
    ],
    Query(),
]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]
DiscrepancyParam = Annotated[Literal["all", "associated", "none"], Query()]


def explorer_query(
    range: RangeParam = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    date_basis: DateBasisParam = "created_at",
    search: Annotated[str | None, Query(max_length=120)] = None,
    payment_id: Annotated[str | None, Query(max_length=80)] = None,
    order_id: Annotated[str | None, Query(max_length=80)] = None,
    customer_reference: Annotated[str | None, Query(max_length=120)] = None,
    invoice_reference: Annotated[str | None, Query(max_length=80)] = None,
    settlement_reference: Annotated[str | None, Query(max_length=80)] = None,
    payment_method: PaymentMethod | None = None,
    status: PaymentStatus | None = None,
    refund_status: RefundStatus | None = None,
    settlement_status: SettlementStatus | None = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    failure_category: Annotated[str | None, Query(max_length=120)] = None,
    discrepancy: DiscrepancyParam = "all",
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: SortByParam = "created_at",
    sort_order: SortOrderParam = "desc",
    granularity: GranularityParam = "day",
) -> TransactionIntelligenceQuery:
    try:
        return TransactionIntelligenceQuery(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            search=search,
            payment_id=payment_id,
            order_id=order_id,
            customer_reference=customer_reference,
            invoice_reference=invoice_reference,
            settlement_reference=settlement_reference,
            payment_method=payment_method,
            status=status,
            refund_status=refund_status,
            settlement_status=settlement_status,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            failure_category=failure_category,
            discrepancy=discrepancy,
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


@router.get("/summary", response_model=SummaryOut)
def transaction_summary(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
) -> SummaryOut:
    return TransactionIntelligenceService(db).summary(query)


@router.get("/trends", response_model=TrendsOut)
def transaction_trends(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
) -> TrendsOut:
    return TransactionIntelligenceService(db).trends(query)


@router.get("/payment-methods", response_model=PaymentMethodsOut)
def transaction_payment_methods(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
) -> PaymentMethodsOut:
    return TransactionIntelligenceService(db).payment_methods(query)


@router.get("/failures", response_model=FailuresOut)
def transaction_failures(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
) -> FailuresOut:
    return TransactionIntelligenceService(db).failures(query)


@router.get("/explorer", response_model=Page[ExplorerItemOut])
def transaction_explorer(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
) -> Page[ExplorerItemOut]:
    return TransactionIntelligenceService(db).explorer(query)


@router.get("/export")
def transaction_export(
    db: DbSession,
    query: TransactionIntelligenceQuery = Depends(explorer_query),
):
    return TransactionIntelligenceService(db).export(query)


@router.get("/{payment_id}/detail", response_model=DetailOut)
def transaction_detail(db: DbSession, payment_id: str) -> DetailOut:
    return TransactionIntelligenceService(db).detail(payment_id)


@router.get("/{payment_id}/timeline", response_model=list[TimelineEntryOut])
def transaction_timeline(db: DbSession, payment_id: str) -> list[TimelineEntryOut]:
    return TransactionIntelligenceService(db).timeline(payment_id)


@router.get("/{payment_id}/breakdown", response_model=BreakdownOut)
def transaction_breakdown(db: DbSession, payment_id: str) -> BreakdownOut:
    return TransactionIntelligenceService(db).breakdown(payment_id)


@router.get("/{payment_id}/settlements", response_model=SettlementsOut)
def transaction_settlements(db: DbSession, payment_id: str) -> SettlementsOut:
    return TransactionIntelligenceService(db).settlements(payment_id)


@router.get("/{payment_id}/refunds", response_model=RefundsOut)
def transaction_refunds(db: DbSession, payment_id: str) -> RefundsOut:
    return TransactionIntelligenceService(db).refunds(payment_id)


@router.get("/{payment_id}/invoice", response_model=InvoiceOut)
def transaction_invoice(db: DbSession, payment_id: str) -> InvoiceOut:
    return TransactionIntelligenceService(db).invoice(payment_id)


@router.get("/{payment_id}/evidence", response_model=list[EvidenceOut])
def transaction_evidence(db: DbSession, payment_id: str) -> list[EvidenceOut]:
    return TransactionIntelligenceService(db).evidence(payment_id)
