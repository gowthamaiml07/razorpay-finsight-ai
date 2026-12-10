import csv
import io
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context, require_permission
from app.core.auth_context import RequestContext
from app.core.permissions import Permission
from app.schemas.guard import (
    GUARD_NOTICE,
    GuardArtifactListOut,
    GuardConflictListOut,
    GuardDiagnosticsOut,
    GuardEvaluationCaseListOut,
    GuardEvaluationRunIn,
    GuardEvaluationRunListOut,
    GuardEvaluationRunOut,
    GuardPolicyOut,
    GuardPolicyPatchIn,
    GuardSummaryOut,
    GuardValidationDetailOut,
    GuardValidationIn,
    GuardValidationListOut,
    GuardValidationOutput,
)
from app.services.guard import GuardService

router = APIRouter(prefix="/guard", tags=["guard"])

ReadPermission = require_permission(Permission.GUARD_READ)
ValidatePermission = require_permission(Permission.GUARD_VALIDATE)
EvaluatePermission = require_permission(Permission.GUARD_EVALUATE)
DiagnosticsPermission = require_permission(Permission.GUARD_DIAGNOSTICS)
ManagePermission = require_permission(Permission.GUARD_MANAGE)

PeriodParam = Annotated[Literal["24h", "7d", "30d", "90d"], Query()]


@router.get("/summary", response_model=GuardSummaryOut, operation_id="guard_summary")
def summary(
    db: DbSession,
    period: PeriodParam = "24h",
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    return GuardService(db).summary(context.merchant_id, period)


@router.get("/validations", response_model=GuardValidationListOut, operation_id="guard_validations")
def validations(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    status: Annotated[str | None, Query(max_length=60)] = None,
    decision: Annotated[str | None, Query(max_length=60)] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    period: Annotated[str | None, Query(max_length=12)] = None,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    rows, total = GuardService(db).validations(
        context.merchant_id, page, page_size, status=status, decision=decision, search=search, period=period
    )
    return {
        "notice": GUARD_NOTICE,
        "items": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/validations/{validation_id}", response_model=GuardValidationDetailOut, operation_id="guard_validation_detail")
def validation_detail(
    validation_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    return GuardService(db).validation_detail(context.merchant_id, validation_id)


@router.get("/validations/{validation_id}/claims", response_model=GuardArtifactListOut, operation_id="guard_validation_claims")
def validation_claims(
    validation_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    items = GuardService(db).validation_claims(context.merchant_id, validation_id)
    return {"notice": GUARD_NOTICE, "validation_id": validation_id, "items": items, "total": len(items)}


@router.get("/validations/{validation_id}/citations", response_model=GuardArtifactListOut, operation_id="guard_validation_citations")
def validation_citations(
    validation_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    items = GuardService(db).validation_citations(context.merchant_id, validation_id)
    return {"notice": GUARD_NOTICE, "validation_id": validation_id, "items": items, "total": len(items)}


@router.get("/conflicts", response_model=GuardConflictListOut, operation_id="guard_conflicts")
def conflicts(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    rows, total = GuardService(db).conflicts(context.merchant_id, page, page_size)
    return {"notice": GUARD_NOTICE, "items": rows, "total": total, "page": page, "page_size": page_size}


@router.get("/policies", response_model=list[GuardPolicyOut], operation_id="guard_policies")
def policies(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    return GuardService(db).policies(context.merchant_id)


@router.patch("/policies/{policy_version}", response_model=GuardPolicyOut, operation_id="guard_policy_update")
def update_policy(
    policy_version: str,
    payload: GuardPolicyPatchIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ManagePermission),
) -> Any:
    if payload.critical_rules:
        from app.core.errors import APIError

        raise APIError(422, "critical_rules_immutable", "Critical integrity rules cannot be modified.")
    return GuardService(db).update_policy(context.merchant_id, context.user_id, policy_version, payload.editable_limits)


@router.post("/validate", response_model=GuardValidationOutput, operation_id="guard_validate")
def validate(
    payload: GuardValidationIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ValidatePermission),
) -> Any:
    return GuardService(db).validate(
        context.merchant_id,
        payload,
        user_id=context.user_id,
        source_channel="manual",
        source_request_id=payload.request_id,
    )


@router.get("/evaluation/runs", response_model=GuardEvaluationRunListOut, operation_id="guard_evaluation_runs")
def evaluation_runs(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    rows, total = GuardService(db).evaluation_runs(context.merchant_id, page, page_size)
    return {"notice": GUARD_NOTICE, "items": rows, "total": total, "page": page, "page_size": page_size}


@router.post("/evaluation/run", response_model=GuardEvaluationRunOut, operation_id="guard_evaluation_run")
def run_evaluation(
    payload: GuardEvaluationRunIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(EvaluatePermission),
) -> Any:
    return GuardService(db).run_evaluation(
        context.merchant_id,
        context.user_id,
        provider_mode=payload.provider_mode,
        confirm_live=payload.confirm_live,
        limit=payload.limit,
    )


@router.get("/evaluation/runs/{run_id}", response_model=GuardEvaluationRunOut, operation_id="guard_evaluation_run_detail")
def evaluation_run(
    run_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    return GuardService(db).evaluation_run(context.merchant_id, run_id)


@router.get("/evaluation/runs/{run_id}/cases", response_model=GuardEvaluationCaseListOut, operation_id="guard_evaluation_cases")
def evaluation_cases(
    run_id: str,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    outcome: Annotated[str | None, Query(max_length=4)] = None,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Any:
    rows, total = GuardService(db).evaluation_cases(context.merchant_id, run_id, page, page_size, outcome)
    return {
        "notice": GUARD_NOTICE,
        "run_id": run_id,
        "items": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/diagnostics", response_model=GuardDiagnosticsOut, operation_id="guard_diagnostics")
def diagnostics(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(DiagnosticsPermission),
) -> Any:
    return GuardService(db).diagnostics(context.merchant_id)


@router.get("/export", operation_id="guard_export")
def export(
    db: DbSession,
    format: Annotated[Literal["csv"], Query()] = "csv",
    context: RequestContext = Depends(get_merchant_context),
    _: RequestContext = Depends(ReadPermission),
) -> Response:
    rows, _ = GuardService(db).validations(context.merchant_id, 1, 10000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["notice", "validation_id", "created_at", "source_channel", "answer_status", "final_decision", "claims_count", "unsupported_claims_removed", "evidence_coverage_bps", "policy_version"])
    if not rows:
        writer.writerow([GUARD_NOTICE, "", "", "", "", "", "", "", "", ""])
    for row in rows:
        writer.writerow([GUARD_NOTICE, row.id, row.created_at.isoformat(), row.source_channel, row.answer_status, row.final_decision, row.claims_count, row.unsupported_claims_removed, row.evidence_coverage_bps, row.policy_version])
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="guard-validations.csv"',
            "X-Guard-Notice": GUARD_NOTICE,
        },
    )
