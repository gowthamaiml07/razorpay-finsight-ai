from typing import Any, Generic, TypeVar

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.models import (
    Alert,
    Document,
    Invoice,
    Refund,
    Report,
    Settlement,
    SettlementItem,
    TaxRecord,
    Transaction,
)
from app.schemas.financial import CollectionQuery

ModelT = TypeVar("ModelT")


class MerchantScopedRepository(Generic[ModelT]):
    model: type[ModelT]
    search_fields: tuple[str, ...] = ()
    status_field: str | None = None
    date_field: str = "created_at"
    payment_method_field: str | None = None
    sortable_fields: tuple[str, ...] = ("created_at", "id")

    def __init__(self, db: Session) -> None:
        self.db = db

    def base_query(self, merchant_id: str) -> sa.Select[tuple[ModelT]]:
        return select(self.model).where(self.model.merchant_id == merchant_id)

    def list(self, merchant_id: str, query: CollectionQuery) -> tuple[list[ModelT], int]:
        stmt = self.base_query(merchant_id)

        if query.search and self.search_fields:
            pattern = f"%{query.search}%"
            stmt = stmt.where(
                sa.or_(*(getattr(self.model, field).ilike(pattern) for field in self.search_fields))
            )

        if query.status and self.status_field:
            stmt = stmt.where(getattr(self.model, self.status_field) == query.status)

        if query.payment_method and self.payment_method_field:
            stmt = stmt.where(getattr(self.model, self.payment_method_field) == query.payment_method)

        date_column = getattr(self.model, self.date_field)
        if query.start_date:
            stmt = stmt.where(date_column >= query.start_date)
        if query.end_date:
            stmt = stmt.where(date_column <= query.end_date)

        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)

        if query.sort_by not in self.sortable_fields:
            raise APIError(
                status_code=400,
                code="invalid_sort_field",
                message="The requested sort field is not supported.",
                details={"sort_by": query.sort_by, "allowed": list(self.sortable_fields)},
            )

        column = getattr(self.model, query.sort_by)
        order = sa.asc if query.sort_order == "asc" else sa.desc
        stmt = stmt.order_by(order(column), order(self.model.id))
        stmt = stmt.offset((query.page - 1) * query.page_size).limit(query.page_size)
        return list(self.db.scalars(stmt).all()), total

    def get_by_id(self, merchant_id: str, entity_id: str) -> ModelT | None:
        stmt = self.base_query(merchant_id).where(self.model.id == entity_id)
        return self.db.scalar(stmt)

    def add(self, entity: ModelT) -> ModelT:
        self.db.add(entity)
        self.db.flush()
        return entity


class TransactionRepository(MerchantScopedRepository[Transaction]):
    model = Transaction
    search_fields = ("payment_id", "order_id", "customer_reference")
    status_field = "payment_status"
    payment_method_field = "payment_method"
    sortable_fields = ("created_at", "captured_at", "amount_paise", "payment_status", "id")


class SettlementRepository(MerchantScopedRepository[Settlement]):
    model = Settlement
    search_fields = ("settlement_reference", "utr_reference")
    status_field = "settlement_status"
    date_field = "settlement_date"
    sortable_fields = ("settlement_date", "expected_payout_paise", "actual_payout_paise", "created_at", "id")


class RefundRepository(MerchantScopedRepository[Refund]):
    model = Refund
    search_fields = ("refund_reference", "refund_reason")
    status_field = "refund_status"
    date_field = "initiated_at"
    sortable_fields = ("initiated_at", "amount_paise", "created_at", "id")


class InvoiceRepository(MerchantScopedRepository[Invoice]):
    model = Invoice
    search_fields = ("invoice_number", "customer_reference")
    status_field = "invoice_status"
    date_field = "issued_at"
    sortable_fields = ("issued_at", "due_at", "total_amount_paise", "created_at", "id")


class TaxRepository(MerchantScopedRepository[TaxRecord]):
    model = TaxRecord
    search_fields = ("reference_id", "tax_period")
    date_field = "created_at"
    sortable_fields = ("tax_period", "total_tax_paise", "created_at", "id")


class AlertRepository(MerchantScopedRepository[Alert]):
    model = Alert
    search_fields = ("title", "description", "entity_id")
    status_field = "alert_status"
    sortable_fields = ("created_at", "severity", "alert_status", "id")


class ReportRepository(MerchantScopedRepository[Report]):
    model = Report
    status_field = "report_status"
    sortable_fields = ("created_at", "period_start", "report_status", "id")


class DocumentRepository(MerchantScopedRepository[Document]):
    model = Document
    search_fields = ("original_filename", "checksum")
    date_field = "uploaded_at"
    sortable_fields = ("uploaded_at", "file_size", "id")


class SettlementItemRepository(MerchantScopedRepository[SettlementItem]):
    model = SettlementItem
    date_field = "created_at"
    sortable_fields = ("created_at", "amount_paise", "id")

    def list_for_settlement(self, merchant_id: str, settlement_id: str) -> list[SettlementItem]:
        stmt = (
            self.base_query(merchant_id)
            .where(SettlementItem.settlement_id == settlement_id)
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
        )
        return list(self.db.scalars(stmt).all())


def repository_for(model: type[Any], db: Session) -> MerchantScopedRepository[Any]:
    mapping: dict[type[Any], type[MerchantScopedRepository[Any]]] = {
        Transaction: TransactionRepository,
        Settlement: SettlementRepository,
        Refund: RefundRepository,
        Invoice: InvoiceRepository,
        TaxRecord: TaxRepository,
        Alert: AlertRepository,
        Report: ReportRepository,
        Document: DocumentRepository,
        SettlementItem: SettlementItemRepository,
    }
    repository_type = mapping.get(model)
    if repository_type is None:
        raise APIError(500, "repository_missing", "No repository is registered for this entity.")
    return repository_type(db)
