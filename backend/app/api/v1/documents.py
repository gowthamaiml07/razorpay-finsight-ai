from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile

from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.core.permissions import Permission
from app.documents.service import DocumentService
from app.documents.worker import document_processing_worker
from app.schemas.documents import (
    ProcessRequest,
    ReviewRequest,
    SampleGenerateRequest,
    DocumentQuery,
)


def require_permission(permission: Permission):
    def dependency(context: RequestContext = Depends(get_merchant_context)) -> RequestContext:
        if not context.has_permission(permission):
            from app.core.errors import APIError

            raise APIError(
                status_code=403,
                code="permission_denied",
                message="Your role does not allow this operation.",
                details={"permission": permission.value},
            )
        return context

    return dependency


ReadPermission = require_permission(Permission.DOCUMENT_READ)
UploadPermission = require_permission(Permission.DOCUMENT_UPLOAD)
ProcessPermission = require_permission(Permission.DOCUMENT_PROCESS)
ReviewPermission = require_permission(Permission.DOCUMENT_REVIEW)
ExportPermission = require_permission(Permission.DOCUMENT_DOWNLOAD)
GeneratePermission = require_permission(Permission.DOCUMENT_GENERATE_SAMPLES)

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
    dependencies=[Depends(ReadPermission)],
)

FormatParam = Annotated[Literal["csv", "xlsx", "pdf"], Query()]


def service(db: DbSession) -> DocumentService:
    return DocumentService(db)


@router.get("/capabilities")
def capabilities(db: DbSession) -> dict:
    return service(db).capabilities()


@router.get("/templates")
def templates(db: DbSession) -> dict:
    return service(db).templates()


@router.get("/analytics")
def analytics(db: DbSession, context: RequestContext = Depends(get_merchant_context)) -> dict:
    return service(db).analytics(context.merchant_id)


@router.get("/jobs")
def jobs(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).jobs(context.merchant_id, limit)


@router.get("")
@router.get("/")
def list_documents(
    db: DbSession,
    view: Literal["library", "upload", "processing", "review", "templates", "evidence", "history"] = "library",
    status: Annotated[str | None, Query(max_length=40)] = None,
    document_type: Annotated[str | None, Query(max_length=60)] = None,
    review_status: Annotated[str | None, Query(max_length=30)] = None,
    search: Annotated[str | None, Query(max_length=160)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    sort_by: Annotated[str, Query(max_length=60)] = "uploaded_at",
    sort_order: Literal["asc", "desc"] = "desc",
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    query = DocumentQuery(
        view=view,
        status=status,
        document_type=document_type,
        review_status=review_status,
        search=search,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return service(db).list_documents(context.merchant_id, query)


@router.post("/upload", dependencies=[Depends(UploadPermission)])
async def upload_document(
    db: DbSession,
    file: Annotated[UploadFile, File()],
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    result = await service(db).upload(context.merchant_id, file, context.email)
    document_processing_worker.enqueue(context.merchant_id, result["id"], context.email)
    return result


@router.post("/samples/generate", dependencies=[Depends(GeneratePermission)])
def generate_samples(
    payload: SampleGenerateRequest,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    result = service(db).generate_samples(
        context.merchant_id,
        payload.template,
        payload.count,
        context.email,
        scanned=payload.scanned,
    )
    for document in result["documents"]:
        document_processing_worker.enqueue(context.merchant_id, document["id"], context.email)
    return result


@router.get("/export", dependencies=[Depends(ExportPermission)])
def export_documents(
    db: DbSession,
    format: FormatParam = "csv",
    context: RequestContext = Depends(get_merchant_context),
) -> Response:
    content, media_type, filename = service(db).export(context.merchant_id, format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{document_id}")
def document_detail(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).detail(context.merchant_id, document_id)


@router.post("/{document_id}/process", dependencies=[Depends(ProcessPermission)])
def process_document(
    document_id: str,
    payload: ProcessRequest,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).process(
        context.merchant_id,
        document_id,
        trigger=payload.trigger,
        requested_by=context.email,
        force=payload.force,
    )


@router.post("/{document_id}/reprocess", dependencies=[Depends(ProcessPermission)])
def reprocess_document(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).process(
        context.merchant_id,
        document_id,
        trigger="manual",
        requested_by=context.email,
        force=True,
    )


@router.post("/{document_id}/review", dependencies=[Depends(ReviewPermission)])
def review_document(
    document_id: str,
    payload: ReviewRequest,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).review(
        context.merchant_id,
        document_id,
        payload.review_status,
        payload.note,
        payload.actor_label or context.email,
    )


@router.get("/{document_id}/download", dependencies=[Depends(ExportPermission)])
def download_document(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> Response:
    content, media_type, filename = service(db).download(context.merchant_id, document_id)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{document_id}/export", dependencies=[Depends(ExportPermission)])
def export_document(
    document_id: str,
    db: DbSession,
    format: FormatParam = "csv",
    context: RequestContext = Depends(get_merchant_context),
) -> Response:
    content, media_type, filename = service(db).export(context.merchant_id, format, document_id)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{document_id}/text")
def document_text(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).text(context.merchant_id, document_id)


@router.get("/{document_id}/pages")
def document_pages(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {"synthetic_data_notice": detail["synthetic_data_notice"], "pages": detail["extraction"]["pages"]}


@router.get("/{document_id}/tables")
def document_tables(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "tables": detail["extraction"]["tables"],
    }


@router.get("/{document_id}/fields")
def document_fields(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "fields": detail["extraction"]["fields"],
    }


@router.get("/{document_id}/validations")
def document_validations(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "validations": detail["extraction"]["validations"],
    }


@router.get("/{document_id}/evidence")
def document_evidence(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "evidence": detail["extraction"]["evidence"],
        "citations": detail["extraction"]["citations"],
        "chunks": detail["extraction"]["chunks"],
    }


@router.get("/{document_id}/chunks")
def document_chunks(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "chunks": detail["extraction"]["chunks"],
    }


@router.get("/{document_id}/timeline")
def document_timeline(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "timeline": detail["timeline"],
        "jobs": detail["jobs"],
        "reviews": detail["reviews"],
    }


@router.get("/{document_id}/financial-matches")
def document_matches(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "matches": detail["extraction"]["matches"],
    }


@router.get("/{document_id}/assistant-context", dependencies=[Depends(ExportPermission)])
def document_assistant_context(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    return service(db).assistant_context(context.merchant_id, document_id)


@router.get("/{document_id}/audit")
def document_audit(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict:
    detail = service(db).detail(context.merchant_id, document_id)
    return {
        "synthetic_data_notice": detail["synthetic_data_notice"],
        "audit": detail["audit"],
        "reviews": detail["reviews"],
    }
