from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import ValidationError
from sqlalchemy import select

from app.api.v1.deps import DbSession, collection_query, require_local_simulation_control
from app.api.v1.financial import paginated
from app.core.enums import PaymentMethod, RefundStatus
from app.core.errors import APIError
from app.models import Refund, Transaction
from app.schemas.financial import CollectionQuery, Page, RefundOut, RefundStatusUpdate
from app.schemas.refund_intelligence import (
    RefundCreateIntelligent,
    RefundEligibilityOut,
    RefundFailRequest,
    RefundIntelligenceQuery,
    RefundMutationOut,
)
from app.services.financial import MerchantService, RefundService, utcnow
from app.services.refund_intelligence import RefundIntelligenceService

router = APIRouter(prefix="/refunds", tags=["refund-intelligence"])
alias_router = APIRouter(tags=["refund-intelligence"])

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
DateBasisParam = Annotated[Literal["created_at", "processed_at", "status_updated_at"], Query()]
RateBasisParam = Annotated[Literal["amount", "count"], Query()]
GranularityParam = Annotated[Literal["day", "week", "month"], Query()]
RefundTypeParam = Annotated[Literal["full", "partial"] | None, Query()]
DeductionStatusParam = Annotated[
    Literal["deducted_current", "requires_review", "deducted_other", "not_deducted"] | None,
    Query(),
]
RefundSortParam = Annotated[
    Literal[
        "created_at",
        "initiated_at",
        "processed_at",
        "status_updated_at",
        "amount_paise",
        "captured_amount_paise",
        "refund_reference",
        "payment_id",
        "refund_status",
        "refund_type",
        "deduction_status",
        "processing_duration_seconds",
        "id",
    ],
    Query(),
]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]
LocalControl = Annotated[None, Depends(require_local_simulation_control)]


def explorer_query(
    range: RangeParam = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    date_basis: DateBasisParam = "created_at",
    rate_basis: RateBasisParam = "amount",
    granularity: GranularityParam = "day",
    search: Annotated[str | None, Query(max_length=120)] = None,
    refund_id: Annotated[str | None, Query(max_length=80)] = None,
    refund_reference: Annotated[str | None, Query(max_length=80)] = None,
    payment_id: Annotated[str | None, Query(max_length=80)] = None,
    order_reference: Annotated[str | None, Query(max_length=80)] = None,
    customer_reference: Annotated[str | None, Query(max_length=120)] = None,
    invoice_reference: Annotated[str | None, Query(max_length=80)] = None,
    settlement_reference: Annotated[str | None, Query(max_length=80)] = None,
    refund_status: RefundStatus | None = None,
    refund_type: RefundTypeParam = None,
    payment_method: PaymentMethod | None = None,
    reason: Annotated[str | None, Query(max_length=300)] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    deduction_status: DeductionStatusParam = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: RefundSortParam = "initiated_at",
    sort_order: SortOrderParam = "desc",
) -> RefundIntelligenceQuery:
    try:
        return RefundIntelligenceQuery(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            rate_basis=rate_basis,
            granularity=granularity,
            search=search,
            refund_id=refund_id,
            refund_reference=refund_reference,
            payment_id=payment_id,
            order_reference=order_reference,
            customer_reference=customer_reference,
            invoice_reference=invoice_reference,
            settlement_reference=settlement_reference,
            refund_status=refund_status,
            refund_type=refund_type,
            payment_method=payment_method,
            reason=reason,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            deduction_status=deduction_status,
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


@router.get("/summary")
def refund_summary(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).summary(query)


@router.get("/trends")
def refund_trends(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).trends(query)


@router.get("/reasons")
def refund_reasons(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).reasons(query)


@router.get("/failures")
def refund_failures(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).failures(query)


@router.get("/aging")
def refund_aging(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).aging(query)


@router.get("/explorer")
def refund_explorer(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).explorer(query)


@router.get("/export")
def refund_export(
    db: DbSession,
    query: RefundIntelligenceQuery = Depends(explorer_query),
):
    return RefundIntelligenceService(db).export_rows(query)


@router.get("/eligibility/{payment_id}", response_model=RefundEligibilityOut)
def refund_eligibility(db: DbSession, payment_id: str) -> RefundEligibilityOut:
    return RefundIntelligenceService(db).eligibility(payment_id)


@router.get("", response_model=Page[RefundOut])
def legacy_list_refunds(
    db: DbSession,
    query: Annotated[CollectionQuery, Depends(collection_query)],
) -> Page[RefundOut]:
    items, total = RefundService(db).list(query)
    return paginated(items, total, query, RefundOut)


@router.post("", response_model=RefundOut, status_code=201)
def legacy_create_refund(db: DbSession, payload: RefundCreateIntelligent) -> RefundOut:
    MerchantService(db).ensure_demo_merchant()
    refund = RefundIntelligenceService(db).create_refund(payload)
    db.commit()
    db.refresh(refund)
    return RefundOut.model_validate(refund)


@router.get("/{refund_id}/detail")
def refund_detail(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).detail(refund_id)


@router.get("/{refund_id}/timeline")
def refund_timeline(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).timeline(refund_id)


@router.get("/{refund_id}/financial-impact")
def refund_financial_impact(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).financial_impact(refund_id)


@router.get("/{refund_id}/settlements")
def refund_settlements(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).settlements(refund_id)


@router.get("/{refund_id}/invoice")
def refund_invoice(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).invoice(refund_id)


@router.get("/{refund_id}/evidence")
def refund_evidence(db: DbSession, refund_id: str):
    return RefundIntelligenceService(db).evidence(refund_id)


@router.post("/{refund_id}/process", response_model=RefundMutationOut)
def process_refund(db: DbSession, refund_id: str, _: LocalControl) -> RefundMutationOut:
    refund = RefundIntelligenceService(db).process_refund(refund_id)
    db.commit()
    db.refresh(refund)
    return RefundIntelligenceService(db).mutation_out(refund)


@router.post("/{refund_id}/fail", response_model=RefundMutationOut)
def fail_refund(
    db: DbSession,
    refund_id: str,
    _: LocalControl,
    payload: RefundFailRequest | None = None,
) -> RefundMutationOut:
    refund = RefundIntelligenceService(db).fail_refund(refund_id, payload)
    db.commit()
    db.refresh(refund)
    return RefundIntelligenceService(db).mutation_out(refund)


@router.get("/{refund_id}", response_model=RefundOut)
def legacy_get_refund(db: DbSession, refund_id: str) -> RefundOut:
    return RefundOut.model_validate(RefundService(db).get(refund_id))


@router.post("/{refund_id}/status", response_model=RefundOut)
def legacy_update_refund_status(
    db: DbSession,
    refund_id: str,
    payload: RefundStatusUpdate,
) -> RefundOut:
    refund = RefundService(db).transition_status(refund_id, payload.refund_status)
    transaction = db.get(Transaction, refund.transaction_id)
    captured = int(transaction.amount_paise) if transaction is not None else 0
    processed = sum(
        int(row.amount_paise)
        for row in db.scalars(
            select(Refund).where(
                Refund.merchant_id == refund.merchant_id,
                Refund.transaction_id == refund.transaction_id,
                Refund.id != refund.id,
                Refund.refund_status == RefundStatus.PROCESSED,
            )
        ).all()
    )
    if refund.refund_type not in {"full", "partial"}:
        refund.refund_type = "full" if int(refund.amount_paise) >= captured - processed else "partial"
    refund.status_updated_at = refund.processed_at or utcnow()
    db.commit()
    db.refresh(refund)
    return RefundOut.model_validate(refund)


@alias_router.get("/transactions/{payment_id}/refund-eligibility", response_model=RefundEligibilityOut)
def transaction_refund_eligibility(db: DbSession, payment_id: str) -> RefundEligibilityOut:
    return RefundIntelligenceService(db).eligibility(payment_id)
