import math
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response, status as http_status

from app.api.v1.deps import DbSession, collection_query
from app.models import Document, Report
from app.repositories.base import DocumentRepository, ReportRepository
from app.schemas.settings import SYNTHETIC_NOTICE
from app.schemas.financial import (
    AlertCreate,
    AlertOut,
    CollectionQuery,
    DocumentOut,
    FinancialMetricsOut,
    InvoiceCreate,
    InvoiceOut,
    Page,
    PaymentStatusUpdate,
    ReportOut,
    SettlementCreate,
    SettlementItemCreate,
    SettlementItemOut,
    SettlementOut,
    SettlementStatusUpdate,
    SettingsOut,
    TaxRecordCreate,
    TaxRecordOut,
    TransactionCreate,
    TransactionOut,
)
from app.services.dashboard import DashboardService, resolve_range
from app.services.financial import (
    AlertService,
    InvoiceService,
    MerchantService,
    SettlementService,
    TaxService,
    TransactionService,
)
router = APIRouter(tags=["financial"])


def paginated(items: list[Any], total: int, query: CollectionQuery, out_type: type[Any]) -> Page[Any]:
    return Page[out_type](
        items=[out_type.model_validate(item) for item in items],
        total=total,
        page=query.page,
        page_size=query.page_size,
        total_pages=math.ceil(total / query.page_size) if total else 0,
    )


@router.get("/merchant", response_model=SettingsOut)
def current_merchant(db: DbSession) -> SettingsOut:
    return SettingsOut.model_validate(MerchantService(db).get_settings())


@router.get("/settings", response_model=SettingsOut, description=SYNTHETIC_NOTICE)
def merchant_settings(db: DbSession) -> SettingsOut:
    return SettingsOut.model_validate(MerchantService(db).get_settings())


@router.get("/metrics", response_model=FinancialMetricsOut)
def financial_metrics(
    db: DbSession,
    period_days: Annotated[int, Query(ge=1, le=365)] = 365,
    range: Annotated[
        Literal["today", "7d", "30d", "90d", "365d"] | None,
        Query(description="Named reporting range; overrides period_days."),
    ] = None,
) -> FinancialMetricsOut:
    days, key = resolve_range(range, period_days)
    return DashboardService(db).metrics(days, key)


@router.get("/transactions", response_model=Page[TransactionOut])
def list_transactions(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = TransactionService(db).list(query)
    return paginated(items, total, query, TransactionOut)


@router.post("/transactions", response_model=TransactionOut, status_code=http_status.HTTP_201_CREATED)
def create_transaction(db: DbSession, payload: TransactionCreate) -> TransactionOut:
    MerchantService(db).ensure_demo_merchant()
    transaction = TransactionService(db).create(payload)
    db.commit()
    db.refresh(transaction)
    return TransactionOut.model_validate(transaction)


@router.get("/transactions/{transaction_id}", response_model=TransactionOut)
def get_transaction(db: DbSession, transaction_id: str) -> TransactionOut:
    return TransactionOut.model_validate(TransactionService(db).get(transaction_id))


@router.post("/transactions/{transaction_id}/status", response_model=TransactionOut)
def update_transaction_status(
    db: DbSession,
    transaction_id: str,
    payload: PaymentStatusUpdate,
) -> TransactionOut:
    transaction = TransactionService(db).transition_status(transaction_id, payload.payment_status)
    db.commit()
    db.refresh(transaction)
    return TransactionOut.model_validate(transaction)


@router.get("/settlements", response_model=Page[SettlementOut])
def list_settlements(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = SettlementService(db).list(query)
    return paginated(items, total, query, SettlementOut)


@router.post("/settlements", response_model=SettlementOut, status_code=http_status.HTTP_201_CREATED)
def create_settlement(db: DbSession, payload: SettlementCreate) -> SettlementOut:
    MerchantService(db).ensure_demo_merchant()
    settlement = SettlementService(db).create(payload)
    db.commit()
    db.refresh(settlement)
    return SettlementOut.model_validate(settlement)


@router.get("/settlements/{settlement_id}", response_model=SettlementOut)
def get_settlement(db: DbSession, settlement_id: str) -> SettlementOut:
    return SettlementOut.model_validate(SettlementService(db).get(settlement_id))


@router.get("/settlements/{settlement_id}/items", response_model=list[SettlementItemOut])
def list_settlement_items(db: DbSession, settlement_id: str) -> list[SettlementItemOut]:
    return [SettlementItemOut.model_validate(item) for item in SettlementService(db).list_items(settlement_id)]


@router.post(
    "/settlements/{settlement_id}/items",
    response_model=SettlementItemOut,
    status_code=http_status.HTTP_201_CREATED,
)
def add_settlement_item(db: DbSession, settlement_id: str, payload: SettlementItemCreate) -> SettlementItemOut:
    item = SettlementService(db).add_item(settlement_id, payload)
    db.commit()
    db.refresh(item)
    return SettlementItemOut.model_validate(item)


@router.post("/settlements/{settlement_id}/status", response_model=SettlementOut)
def update_settlement_status(
    db: DbSession,
    settlement_id: str,
    payload: SettlementStatusUpdate,
) -> SettlementOut:
    settlement = SettlementService(db).transition_status(settlement_id, payload.settlement_status)
    db.commit()
    db.refresh(settlement)
    return SettlementOut.model_validate(settlement)


@router.get("/invoices", response_model=Page[InvoiceOut])
def list_invoices(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = InvoiceService(db).list(query)
    return paginated(items, total, query, InvoiceOut)


@router.post("/invoices", response_model=InvoiceOut, status_code=http_status.HTTP_201_CREATED)
def create_invoice(db: DbSession, payload: InvoiceCreate) -> InvoiceOut:
    MerchantService(db).ensure_demo_merchant()
    invoice = InvoiceService(db).create(payload)
    db.commit()
    db.refresh(invoice)
    return InvoiceOut.model_validate(invoice)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(db: DbSession, invoice_id: str) -> InvoiceOut:
    return InvoiceOut.model_validate(InvoiceService(db).get(invoice_id))


@router.get("/tax/records", response_model=Page[TaxRecordOut])
def list_tax_records(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = TaxService(db).list(query)
    return paginated(items, total, query, TaxRecordOut)


@router.post("/tax/records", response_model=TaxRecordOut, status_code=http_status.HTTP_201_CREATED)
def create_tax_record(db: DbSession, payload: TaxRecordCreate) -> TaxRecordOut:
    MerchantService(db).ensure_demo_merchant()
    record = TaxService(db).create(payload)
    db.commit()
    db.refresh(record)
    return TaxRecordOut.model_validate(record)


@router.get("/tax/records/{record_id}", response_model=TaxRecordOut)
def get_tax_record(db: DbSession, record_id: str) -> TaxRecordOut:
    return TaxRecordOut.model_validate(TaxService(db).get(record_id))


@router.get("/tax/summary")
def tax_summary(db: DbSession, period: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]) -> Any:
    return DashboardService(db).tax_summary(period)


@router.get("/alerts", response_model=Page[AlertOut], include_in_schema=False)
def list_alerts(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = AlertService(db).list(query)
    return paginated(items, total, query, AlertOut)


@router.get("/alerts/{alert_id}", response_model=AlertOut, include_in_schema=False)
def get_alert(db: DbSession, alert_id: str) -> AlertOut:
    return AlertOut.model_validate(AlertService(db).get(alert_id))


@router.post("/alerts", response_model=AlertOut, status_code=http_status.HTTP_201_CREATED, include_in_schema=False)
def create_alert(db: DbSession, payload: AlertCreate) -> AlertOut:
    MerchantService(db).ensure_demo_merchant()
    alert = AlertService(db).create(payload)
    db.commit()
    db.refresh(alert)
    return AlertOut.model_validate(alert)


@router.get("/reports", response_model=Page[ReportOut])
def list_reports(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = ReportRepository(db).list("merchant_finsight_demo", query)
    return paginated(items, total, query, ReportOut)


@router.get("/documents", response_model=Page[DocumentOut])
def list_documents(db: DbSession, query: Annotated[CollectionQuery, Depends(collection_query)]) -> Page[Any]:
    items, total = DocumentRepository(db).list("merchant_finsight_demo", query)
    return paginated(items, total, query, DocumentOut)
