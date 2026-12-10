from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.knowledge.indexing import KnowledgeIndexingService
from app.knowledge.worker import knowledge_indexing_worker
from app.models.knowledge import KnowledgeEmbedding, KnowledgeIndexJob, KnowledgeSource
from app.schemas.rag import (
    KnowledgeChunkListOut,
    KnowledgeChunkOut,
    KnowledgeIndexRunIn,
    KnowledgeJobListOut,
    KnowledgeJobOut,
    KnowledgeSourceListOut,
    KnowledgeSourceOut,
    KnowledgeSummaryOut,
    RAG_SYNTHETIC_NOTICE,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def service(db: Session) -> KnowledgeIndexingService:
    return KnowledgeIndexingService(db)


def _enqueue_merchant_jobs(db: Session, merchant_id: str) -> int:
    rows = list(
        db.scalars(
            select(KnowledgeIndexJob).where(
                KnowledgeIndexJob.merchant_id == merchant_id,
                KnowledgeIndexJob.status == "queued",
            )
        ).all()
    )
    for row in rows:
        knowledge_indexing_worker.enqueue(merchant_id, row.id)
    return len(rows)


@router.get("/summary", response_model=KnowledgeSummaryOut)
def knowledge_summary(db: DbSession, context: RequestContext = Depends(get_merchant_context)) -> Any:
    return service(db).summary(context.merchant_id)


@router.get("/sources", response_model=KnowledgeSourceListOut)
def knowledge_sources(
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    source_type: Annotated[str | None, Query(max_length=40)] = None,
    status: Annotated[str | None, Query(max_length=30)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = service(db).sources(
        context.merchant_id,
        search=search,
        source_type=source_type,
        status=status,
        page=page,
        page_size=page_size,
    )
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "items": [KnowledgeSourceOut.model_validate(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/sources/{source_id}", response_model=KnowledgeSourceOut)
def knowledge_source(
    source_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    return service(db).source_detail(context.merchant_id, source_id)


@router.get("/sources/{source_id}/chunks", response_model=KnowledgeChunkListOut)
def knowledge_source_chunks(
    source_id: str,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = service(db).source_chunks(context.merchant_id, source_id, page, page_size)
    items: list[KnowledgeChunkOut] = []
    for chunk, embedding in rows:
        payload = KnowledgeChunkOut.model_validate(chunk)
        if embedding is not None:
            payload.embedding_model = embedding.embedding_model
            payload.embedding_dimension = embedding.dimension
        items.append(payload)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/index/run")
def run_index(
    payload: KnowledgeIndexRunIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    created = service(db).ensure_sources(context.merchant_id, context.user_id, payload.limit)
    forced_jobs = 0
    if payload.force:
        statement = select(KnowledgeSource).where(
            KnowledgeSource.merchant_id == context.merchant_id
        )
        if payload.source_type:
            statement = statement.where(KnowledgeSource.source_type == payload.source_type)
        rows = list(db.scalars(statement).all())
        for row in rows:
            service(db).create_job(context.merchant_id, row.id, "reindex", context.user_id)
            forced_jobs += 1
    enqueued = _enqueue_merchant_jobs(db, context.merchant_id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "sources_created": created,
        "forced_jobs": forced_jobs,
        "jobs_enqueued": enqueued,
    }


@router.post("/sources/{source_id}/index")
def index_source(
    source_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    service(db).activate_source(context.merchant_id, source_id)
    job = service(db).create_job(context.merchant_id, source_id, "index", context.user_id)
    knowledge_indexing_worker.enqueue(context.merchant_id, job.id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "job_id": job.id,
        "status": job.status,
    }


@router.post("/sources/{source_id}/reindex")
def reindex_source(
    source_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    service(db).activate_source(context.merchant_id, source_id)
    job = service(db).create_job(context.merchant_id, source_id, "reindex", context.user_id)
    knowledge_indexing_worker.enqueue(context.merchant_id, job.id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "job_id": job.id,
        "status": job.status,
    }


@router.post("/sources/{source_id}/exclude")
def exclude_source(
    source_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    source = service(db).exclude_source(context.merchant_id, source_id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "source_id": source.id,
        "availability": source.availability,
    }


@router.get("/jobs", response_model=KnowledgeJobListOut)
def knowledge_jobs(
    db: DbSession,
    status: Annotated[str | None, Query(max_length=30)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> Any:
    rows, total = service(db).jobs(
        context.merchant_id, status=status, page=page, page_size=page_size
    )
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "items": [KnowledgeJobOut.model_validate(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/jobs/{job_id}/retry")
def retry_job(
    job_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    job = service(db).retry_job(context.merchant_id, job_id)
    knowledge_indexing_worker.enqueue(context.merchant_id, job.id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "job_id": job.id,
        "status": job.status,
    }


@router.post("/jobs/{job_id}/cancel")
def cancel_job(
    job_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    job = service(db).cancel_job(context.merchant_id, job_id)
    return {
        "notice": RAG_SYNTHETIC_NOTICE,
        "job_id": job.id,
        "status": job.status,
        "cancel_requested": job.cancel_requested,
    }


@router.get("/embeddings/status")
def embedding_status(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return {"notice": RAG_SYNTHETIC_NOTICE, **service(db).embeddings.status(context.merchant_id)}


@router.get("/diagnostics")
def knowledge_diagnostics(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return {"notice": RAG_SYNTHETIC_NOTICE, **service(db).diagnostics(context.merchant_id)}


@router.get("/worker/status")
def worker_status() -> dict[str, Any]:
    return {"notice": RAG_SYNTHETIC_NOTICE, **knowledge_indexing_worker.status()}
