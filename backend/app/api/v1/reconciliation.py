from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.core.errors import APIError
from app.core.permissions import Permission
from app.schemas.reconciliation import (
    AssistantContextOut,
    CalculationOut,
    DiscrepanciesOut,
    EvidenceOut,
    ExecutionOut,
    ExecutionsOut,
    NoteRequestIn,
    PayoutExplanationOut,
    ReconciliationQuery,
    RelationshipsOut,
    ResultDetailOut,
    ReviewRequestIn,
    RunRequestIn,
    SourceDataOut,
    SummaryOut,
    TrendsOut,
)
from app.services.reconciliation import ReconciliationService

GranularityParam = Annotated[Literal["day", "week", "month"], Query()]
SortOrderParam = Annotated[Literal["asc", "desc"], Query()]
FormatParam = Annotated[Literal["csv", "xlsx", "pdf"], Query()]
ScopeParam = Annotated[Literal["summary", "discrepancies", "evidence"], Query()]


def require_permission(permission: Permission):
    def dependency(context: RequestContext = Depends(get_merchant_context)) -> RequestContext:
        if not context.has_permission(permission):
            raise APIError(
                status_code=403,
                code="permission_denied",
                message="Your role does not allow this operation.",
                details={"permission": permission.value},
            )
        return context

    return dependency


ReadPermission = require_permission(Permission.RECONCILIATION_READ)
ExecutePermission = require_permission(Permission.RECONCILIATION_EXECUTE)
ReviewPermission = require_permission(Permission.RECONCILIATION_REVIEW)
ExportPermission = require_permission(Permission.RECONCILIATION_EXPORT)

router = APIRouter(
    prefix="/reconciliation",
    tags=["reconciliation"],
    dependencies=[Depends(ReadPermission)],
)


def reconciliation_query(
    range_key: Annotated[str | None, Query(max_length=30)] = None,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    granularity: GranularityParam = "day",
    status: Annotated[str | None, Query(max_length=40)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    entity_type: Annotated[str | None, Query(max_length=40)] = None,
    entity_id: Annotated[str | None, Query(max_length=80)] = None,
    evidence_status: Annotated[str | None, Query(max_length=40)] = None,
    priority: Annotated[str | None, Query(max_length=20)] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    sort_by: Annotated[str, Query(max_length=60)] = "evaluated_at",
    sort_order: SortOrderParam = "desc",
) -> ReconciliationQuery:
    try:
        return ReconciliationQuery(
            range_key=range_key,
            start_date=start_date,
            end_date=end_date,
            granularity=granularity,
            status=status,
            category=category,
            entity_type=entity_type,
            entity_id=entity_id,
            evidence_status=evidence_status,
            priority=priority,
            search=search,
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


def _actor_label(context: RequestContext, explicit: str | None = None) -> str:
    return (explicit or context.email or "Local user").strip()[:120]


@router.get("/summary", response_model=SummaryOut, operation_id="reconciliation_summary")
def summary(db: DbSession, query=Depends(reconciliation_query)) -> SummaryOut:
    return ReconciliationService(db).summary(query)


@router.get("/trends", response_model=TrendsOut, operation_id="reconciliation_trends")
def trends(db: DbSession, query=Depends(reconciliation_query)) -> TrendsOut:
    return ReconciliationService(db).trends(query)


@router.get("/settlements", response_model=SourceDataOut, operation_id="reconciliation_settlements")
def settlements(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("settlements", query)


@router.get("/transactions", response_model=SourceDataOut, operation_id="reconciliation_transactions")
def transactions(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("transactions", query)


@router.get("/refunds", response_model=SourceDataOut, operation_id="reconciliation_refunds")
def refunds(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("refunds", query)


@router.get("/invoices", response_model=SourceDataOut, operation_id="reconciliation_invoices")
def invoices(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("invoices", query)


@router.get("/fees", response_model=SourceDataOut, operation_id="reconciliation_fees")
def fees(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("fees", query)


@router.get("/tax", response_model=SourceDataOut, operation_id="reconciliation_tax")
def tax(db: DbSession, query=Depends(reconciliation_query)) -> SourceDataOut:
    return ReconciliationService(db).source_data("tax", query)


@router.get("/discrepancies", response_model=DiscrepanciesOut, operation_id="reconciliation_discrepancies")
def discrepancies(db: DbSession, query=Depends(reconciliation_query)) -> DiscrepanciesOut:
    return ReconciliationService(db).discrepancies(query)


@router.get(
    "/payout-analysis",
    response_model=PayoutExplanationOut,
    operation_id="reconciliation_payout_analysis",
)
def payout_analysis(db: DbSession, query=Depends(reconciliation_query)) -> PayoutExplanationOut:
    return ReconciliationService(db).payout_explanation(query)


@router.get(
    "/payout-explanation",
    response_model=PayoutExplanationOut,
    operation_id="reconciliation_payout_explanation",
)
def payout_explanation(db: DbSession, query=Depends(reconciliation_query)) -> PayoutExplanationOut:
    return ReconciliationService(db).payout_explanation(query)


@router.post("/run", response_model=ExecutionOut, operation_id="reconciliation_run")
def run(
    db: DbSession,
    payload: RunRequestIn,
    context: RequestContext = Depends(ExecutePermission),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=120)] = None,
) -> ExecutionOut:
    if idempotency_key and not payload.idempotency_key:
        payload.idempotency_key = idempotency_key
    return ExecutionOut(**ReconciliationService(db).run(payload, actor_label=_actor_label(context)))


@router.get("/executions", response_model=ExecutionsOut, operation_id="reconciliation_executions")
def executions(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
) -> ExecutionsOut:
    return ReconciliationService(db).executions(page, page_size)


@router.get("/executions/{execution_id}", response_model=ExecutionOut, operation_id="reconciliation_execution")
def execution(db: DbSession, execution_id: str) -> ExecutionOut:
    return ExecutionOut(**ReconciliationService(db).execution(execution_id))


@router.get("/results/{result_id}", response_model=ResultDetailOut, operation_id="reconciliation_result")
def result(db: DbSession, result_id: str) -> ResultDetailOut:
    return ReconciliationService(db).result(result_id)


@router.get(
    "/results/{result_id}/evidence",
    response_model=EvidenceOut,
    operation_id="reconciliation_evidence",
)
def evidence(db: DbSession, result_id: str) -> EvidenceOut:
    return ReconciliationService(db).evidence(result_id)


@router.get(
    "/results/{result_id}/calculation",
    response_model=CalculationOut,
    operation_id="reconciliation_calculation",
)
def calculation(db: DbSession, result_id: str) -> CalculationOut:
    return ReconciliationService(db).calculation(result_id)


@router.get(
    "/results/{result_id}/relationships",
    response_model=RelationshipsOut,
    operation_id="reconciliation_relationships",
)
def relationships(db: DbSession, result_id: str) -> RelationshipsOut:
    return ReconciliationService(db).relationships(result_id)


@router.get(
    "/results/{result_id}/assistant-context",
    response_model=AssistantContextOut,
    operation_id="reconciliation_assistant_context",
)
def assistant_context(db: DbSession, result_id: str) -> AssistantContextOut:
    return ReconciliationService(db).assistant_context(result_id)


@router.post(
    "/results/{result_id}/review",
    response_model=ResultDetailOut,
    operation_id="reconciliation_review",
)
def review(
    db: DbSession,
    result_id: str,
    payload: ReviewRequestIn,
    context: RequestContext = Depends(ReviewPermission),
) -> ResultDetailOut:
    return ReconciliationService(db).review(result_id, payload, actor_label=_actor_label(context))


@router.post(
    "/results/{result_id}/notes",
    response_model=ResultDetailOut,
    operation_id="reconciliation_note",
)
def add_note(
    db: DbSession,
    result_id: str,
    payload: NoteRequestIn,
    context: RequestContext = Depends(ReviewPermission),
) -> ResultDetailOut:
    service = ReconciliationService(db)
    return service.add_note(
        result_id,
        payload.note,
        actor_label=_actor_label(context, payload.actor_label),
    )


@router.get("/export", operation_id="reconciliation_export")
def export(
    db: DbSession,
    format: FormatParam = "csv",
    scope: ScopeParam = "summary",
    query=Depends(reconciliation_query),
    _context: RequestContext = Depends(ExportPermission),
) -> Response:
    return ReconciliationService(db).export(format, scope, query)
