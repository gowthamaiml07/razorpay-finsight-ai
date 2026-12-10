from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.core.errors import APIError
from app.knowledge.evaluation import RAGEvaluationService, load_rag_dataset
from app.knowledge.rag import RAGGenerationService
from app.knowledge.retrieval import RAGRetrievalService
from app.schemas.rag import (
    EvaluationCaseListOut,
    EvaluationRunListOut,
    EvaluationRunOut,
    RAGEvaluationRunIn,
    RAGEvidenceListOut,
    RAGQueryOut,
    RAGRequestListOut,
    RAGRequestOut,
    RAG_SYNTHETIC_NOTICE,
    RetrievalOut,
    RetrievalRequestIn,
    RAGAnswerLookupOut,
    RAGCapabilitiesOut,
)

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post("/retrieve", response_model=RetrievalOut)
def retrieve(
    payload: RetrievalRequestIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    return RAGRetrievalService(db).retrieve(context.merchant_id, context.user_id, payload)


@router.post("/query", response_model=RAGQueryOut)
def query(
    payload: RetrievalRequestIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    retrieval = RAGRetrievalService(db).retrieve(context.merchant_id, context.user_id, payload)
    return RAGGenerationService(db).answer(context.merchant_id, context.user_id, retrieval)


@router.get("/requests", response_model=RAGRequestListOut)
def requests(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = RAGGenerationService(db).requests(context.merchant_id, page, page_size)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "items": [RAGRequestOut.model_validate(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/requests/{request_id}", response_model=RAGRequestOut)
def request_detail(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    return RAGGenerationService(db).request_detail(context.merchant_id, request_id)


@router.get("/requests/{request_id}/evidence", response_model=RAGEvidenceListOut)
def request_evidence(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    items = RAGGenerationService(db).request_evidence(context.merchant_id, request_id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "request_id": request_id,
        "items": items,
        "total": len(items),
    }


@router.get("/requests/{request_id}/answer", response_model=RAGAnswerLookupOut)
def request_answer(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    try:
        answer = RAGGenerationService(db).request_answer(context.merchant_id, request_id)
    except APIError as exc:
        if exc.status_code == 404:
            return {
                "notice": RAG_SYNTHETIC_NOTICE,
                "request_id": request_id,
                "available": False,
                "answer": None,
            }
        raise
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "request_id": request_id,
        "available": True,
        "answer": answer,
    }


@router.get("/capabilities", response_model=RAGCapabilitiesOut)
def capabilities(db: DbSession) -> Any:
    return RAGGenerationService(db).capabilities()


@router.get("/diagnostics")
def diagnostics(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return {"notice": RAG_SYNTHETIC_NOTICE, **RAGGenerationService(db).diagnostics(context.merchant_id)}


@router.get("/dataset")
def dataset() -> dict[str, Any]:
    payload, checksum = load_rag_dataset()
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "version": payload.get("version"),
        "checksum": checksum,
        "case_count": len(payload.get("cases") or []),
        "cases": payload.get("cases") or [],
    }


@router.get("/evaluation/runs", response_model=EvaluationRunListOut)
def evaluation_runs(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = RAGEvaluationService(db).runs(page, page_size)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "items": [EvaluationRunOut.model_validate(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/evaluation/run", response_model=EvaluationRunOut)
def run_evaluation(
    payload: RAGEvaluationRunIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    if payload.provider_mode == "live" and payload.limit and payload.limit > 12:
        raise APIError(422, "evaluation_limit_exceeded", "Live evaluation is bounded to 12 cases per run.")
    return RAGEvaluationService(db).run(
        context.merchant_id,
        context.user_id,
        strategy=payload.strategy,
        provider_mode=payload.provider_mode,
        limit=payload.limit,
    )


@router.get("/evaluation/runs/{run_id}", response_model=EvaluationRunOut)
def evaluation_run(
    run_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, _ = RAGEvaluationService(db).runs(1, 1000)
    row = next((item for item in rows if item.id == run_id), None)
    if row is None:
        raise APIError(404, "evaluation_run_not_found", "RAG evaluation run was not found.")
    return row


@router.get("/evaluation/runs/{run_id}/cases", response_model=EvaluationCaseListOut)
def evaluation_cases(
    run_id: str,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = RAGEvaluationService(db).cases(run_id, page, page_size)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "run_id": run_id,
        "items": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
