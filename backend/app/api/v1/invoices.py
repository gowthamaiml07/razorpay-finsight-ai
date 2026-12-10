from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status as http_status
from pydantic import ValidationError

from app.api.v1.deps import DbSession, require_local_simulation_control
from app.core.errors import APIError
from app.schemas.invoice_intelligence import (
    AgingOut,
    CustomersOut,
    DetailOut,
    EvidenceOut,
    ExplorerItemOut,
    InvoiceCreateRequest,
    InvoiceIntelligenceQuery,
    InvoiceMutationOut,
    InvoicePageOut,
    InvoiceUpdateRequest,
    LineItemOut,
    PaymentsOut,
    ReminderCreate,
    ReminderOut,
    RemindersOut,
    SimulatePaymentOut,
    SimulatePaymentRequest,
    SummaryOut,
    TimelineEntryOut,
    TrendsOut,
)
from app.services.financial import MerchantService
from app.services.invoice_intelligence import InvoiceIntelligenceService

router = APIRouter(prefix="/invoices", tags=["invoice-intelligence"])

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
DateBasisParam = Annotated[Literal["issued_at", "due_at", "updated_at"], Query()]
GranularityParam = Annotated[Literal["hour", "day", "week", "month"], Query()]
StatusParam = Annotated[
    Literal["draft", "issued", "sent", "paid", "overdue", "cancelled"] | None,
    Query(max_length=30),
]
SortByParam = Annotated[
    Literal[
        "issued_at",
        "due_at",
        "updated_at",
        "paid_at",
        "total_amount_paise",
        "outstanding_paise",
        "invoice_number",
        "customer_reference",
        "id",
    ],
    Query(),
]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]


def explorer_query(
    range: RangeParam = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    date_basis: DateBasisParam = "issued_at",
    search: Annotated[str | None, Query(max_length=120)] = None,
    customer_reference: Annotated[str | None, Query(max_length=160)] = None,
    invoice_number: Annotated[str | None, Query(max_length=80)] = None,
    status: StatusParam = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort_by: SortByParam = "issued_at",
    sort_order: SortOrderParam = "desc",
    granularity: GranularityParam = "day",
) -> InvoiceIntelligenceQuery:
    try:
        return InvoiceIntelligenceQuery(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            date_basis=date_basis,
            search=search,
            customer_reference=customer_reference,
            invoice_number=invoice_number,
            status=status,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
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
def invoice_summary(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> SummaryOut:
    return InvoiceIntelligenceService(db).summary(query)


@router.get("/trends", response_model=TrendsOut)
def invoice_trends(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> TrendsOut:
    return InvoiceIntelligenceService(db).trends(query)


@router.get("/aging", response_model=AgingOut)
def invoice_aging(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> AgingOut:
    return InvoiceIntelligenceService(db).aging(query)


@router.get("/customers", response_model=CustomersOut)
def invoice_customers(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> CustomersOut:
    return InvoiceIntelligenceService(db).customers(query)


@router.get("/explorer", response_model=InvoicePageOut)
def invoice_explorer(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> InvoicePageOut:
    return InvoiceIntelligenceService(db).explorer(query)


@router.get("/export")
def invoice_export(
    db: DbSession,
    query: InvoiceIntelligenceQuery = Depends(explorer_query),
) -> Response:
    return InvoiceIntelligenceService(db).export(query)


@router.get("/{invoice_id}/detail", response_model=DetailOut)
def invoice_detail(db: DbSession, invoice_id: str) -> DetailOut:
    return InvoiceIntelligenceService(db).detail(invoice_id)


@router.get("/{invoice_id}/line-items", response_model=list[LineItemOut])
def invoice_line_items(db: DbSession, invoice_id: str) -> list[LineItemOut]:
    return InvoiceIntelligenceService(db).line_items(invoice_id)


@router.get("/{invoice_id}/payments", response_model=PaymentsOut)
def invoice_payments(db: DbSession, invoice_id: str) -> PaymentsOut:
    return InvoiceIntelligenceService(db).payments(invoice_id)


@router.get("/{invoice_id}/timeline", response_model=list[TimelineEntryOut])
def invoice_timeline(db: DbSession, invoice_id: str) -> list[TimelineEntryOut]:
    return InvoiceIntelligenceService(db).timeline(invoice_id)


@router.get("/{invoice_id}/evidence", response_model=list[EvidenceOut])
def invoice_evidence(db: DbSession, invoice_id: str) -> list[EvidenceOut]:
    return InvoiceIntelligenceService(db).evidence(invoice_id)


@router.get("/{invoice_id}/reminders", response_model=RemindersOut)
def invoice_reminders(db: DbSession, invoice_id: str) -> RemindersOut:
    return InvoiceIntelligenceService(db).reminders(invoice_id)


@router.get("/{invoice_id}/pdf")
def invoice_pdf(db: DbSession, invoice_id: str) -> Response:
    return InvoiceIntelligenceService(db).pdf(invoice_id)


def _mutation_response(db: DbSession, invoice_id: str, event_id: str | None = None) -> InvoiceMutationOut:
    service = InvoiceIntelligenceService(db)
    detail = service.detail(invoice_id)
    return InvoiceMutationOut(invoice=detail, event_id=event_id)


@router.post(
    "",
    response_model=InvoiceMutationOut,
    status_code=http_status.HTTP_201_CREATED,
    operation_id="create_invoice_phase10",
)
@router.post(
    "/",
    response_model=InvoiceMutationOut,
    status_code=http_status.HTTP_201_CREATED,
    include_in_schema=False,
    operation_id="create_invoice_phase10_slash",
)
def create_invoice(db: DbSession, payload: InvoiceCreateRequest) -> InvoiceMutationOut:
    MerchantService(db).ensure_demo_merchant()
    invoice = InvoiceIntelligenceService(db).create(payload)
    db.commit()
    db.refresh(invoice)
    return _mutation_response(db, invoice.id)


@router.patch("/{invoice_id}", response_model=InvoiceMutationOut)
def update_invoice(db: DbSession, invoice_id: str, payload: InvoiceUpdateRequest) -> InvoiceMutationOut:
    invoice = InvoiceIntelligenceService(db).update(invoice_id, payload)
    db.commit()
    db.refresh(invoice)
    return _mutation_response(db, invoice.id)


@router.post("/{invoice_id}/issue", response_model=InvoiceMutationOut)
def issue_invoice(db: DbSession, invoice_id: str) -> InvoiceMutationOut:
    invoice = InvoiceIntelligenceService(db).issue(invoice_id)
    db.commit()
    db.refresh(invoice)
    return _mutation_response(db, invoice.id)


@router.post("/{invoice_id}/cancel", response_model=InvoiceMutationOut)
def cancel_invoice(db: DbSession, invoice_id: str) -> InvoiceMutationOut:
    invoice = InvoiceIntelligenceService(db).cancel(invoice_id)
    db.commit()
    db.refresh(invoice)
    return _mutation_response(db, invoice.id)


@router.post(
    "/{invoice_id}/reminders",
    response_model=ReminderOut,
    status_code=http_status.HTTP_201_CREATED,
)
def create_invoice_reminder(
    db: DbSession,
    invoice_id: str,
    payload: ReminderCreate,
    _: Annotated[None, Depends(require_local_simulation_control)],
) -> ReminderOut:
    reminder = InvoiceIntelligenceService(db).create_reminder(invoice_id, payload)
    db.commit()
    db.refresh(reminder)
    return ReminderOut.model_validate(reminder)


@router.post("/{invoice_id}/simulate-payment", response_model=SimulatePaymentOut)
def simulate_invoice_payment(
    db: DbSession,
    invoice_id: str,
    payload: SimulatePaymentRequest,
    _: Annotated[None, Depends(require_local_simulation_control)],
) -> SimulatePaymentOut:
    result = InvoiceIntelligenceService(db).simulate_payment(invoice_id, payload)
    db.commit()
    return result
