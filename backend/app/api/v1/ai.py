import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from urllib.parse import urlparse

from app.api.v1.deps import DbSession
from app.auth import sessions
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext, build_context
from app.core.errors import APIError
from app.core.permissions import Permission
from app.db.session import SessionLocal
from app.models.merchant import Merchant, User
from app.schemas.ai import (
    AICapabilitiesOut,
    AICancelOut,
    AIConfigurationPatchIn,
    AIGenerateIn,
    AIRequestListOut,
    AIResponseOut,
    AIStatusOut,
    AIToolListOut,
    AIUsageOutReport,
)
from app.services.ai import AIService

router = APIRouter(prefix="/ai", tags=["ai"])
stream_router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


def service(db: Session) -> AIService:
    return AIService(db)


def _validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    host = (request.url.hostname or "").lower()
    for value in (origin, referer):
        if not value:
            continue
        try:
            candidate = (urlparse(value).hostname or "").lower()
        except ValueError:
            continue
        if candidate and candidate == host:
            return
    raise APIError(
        403,
        "origin_mismatch",
        "Unsafe requests require a matching Origin or Referer header.",
    )


def detached_ai_context(request: Request) -> RequestContext:
    db = SessionLocal()
    try:
        if request.method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
            _validate_origin(request)
        session = sessions.resolve_session(db, request.cookies.get(sessions.SESSION_COOKIE))
        if session is None:
            raise APIError(401, "authentication_required", "Sign in to continue.")
        user = db.get(User, session.user_id)
        merchant = db.get(Merchant, session.merchant_id)
        if (
            user is None
            or not user.is_active
            or user.merchant_id != session.merchant_id
            or merchant is None
            or merchant.status.value != "active"
        ):
            raise APIError(401, "authentication_required", "The active session is no longer valid.")
        if not sessions.csrf_token_matches(session, request.headers.get("X-CSRF-Token")):
            raise APIError(403, "csrf_invalid", "The CSRF token does not match the active session.")
        context = build_context(
            session_id=session.id,
            user_id=user.id,
            merchant_id=user.merchant_id,
            role=user.role,
            email=user.email,
        )
        if not context.has_permission(Permission.AI_GENERATE):
            raise APIError(
                403,
                "permission_denied",
                "Your role does not allow this operation.",
                {"permission": Permission.AI_GENERATE.value},
            )
        sessions.touch_session(db, session)
        db.commit()
        return context
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.get("/status", response_model=AIStatusOut)
def ai_status(db: DbSession) -> AIStatusOut:
    return service(db).status()


@router.get("/models")
def ai_models(db: DbSession) -> dict[str, Any]:
    return service(db).models()


@router.get("/capabilities", response_model=AICapabilitiesOut)
def ai_capabilities(db: DbSession) -> AICapabilitiesOut:
    return service(db).capabilities()


@router.get("/config")
def ai_configuration(db: DbSession, context: RequestContext = Depends(get_merchant_context)) -> dict[str, Any]:
    return service(db).configuration(context.merchant_id).model_dump()


@router.patch("/config")
def patch_ai_configuration(
    payload: AIConfigurationPatchIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    result = service(db).patch_configuration(context.merchant_id, context, payload)
    db.commit()
    return result.model_dump()


@router.post("/test-connection")
def test_connection(
    db: DbSession,
    model: Annotated[str | None, Query(max_length=80)] = None,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db).test_connection(context.merchant_id, model).model_dump()


@router.get("/tools", response_model=AIToolListOut)
def ai_tools(db: DbSession) -> AIToolListOut:
    return service(db).tools()


@router.post("/generate", response_model=AIResponseOut)
def generate(
    payload: AIGenerateIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AIResponseOut:
    result = service(db).generate(payload, context)
    db.commit()
    return result


@router.post("/requests/{request_id}/cancel", response_model=AICancelOut)
def cancel_request(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AICancelOut:
    result = service(db).cancel(request_id, context.merchant_id)
    db.commit()
    return AICancelOut.model_validate(result)


@router.get("/requests", response_model=AIRequestListOut)
def ai_requests(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    status: Annotated[str | None, Query(max_length=30)] = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    context: RequestContext = Depends(get_merchant_context),
) -> AIRequestListOut:
    return service(db).requests(context.merchant_id, page, page_size, status, category)


@router.get("/requests/{request_id}")
def ai_request_detail(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db).request_detail(context.merchant_id, request_id)


@router.get("/usage/trends")
def ai_usage_trends(
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    result = service(db).usage(context.merchant_id, days)
    return {
        "synthetic_data_notice": result.synthetic_data_notice,
        "trend": result.trend,
        "by_model": result.by_model,
        "by_category": result.by_category,
        "checked_at": result.checked_at,
    }


@router.get("/usage", response_model=AIUsageOutReport)
def ai_usage(
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
    context: RequestContext = Depends(get_merchant_context),
) -> AIUsageOutReport:
    return service(db).usage(context.merchant_id, days)


@router.get("/diagnostics")
def ai_diagnostics(db: DbSession, context: RequestContext = Depends(get_merchant_context)) -> dict[str, Any]:
    return service(db).diagnostics(context.merchant_id).model_dump()


@router.post("/documents/{document_id}/analyze")
def analyze_document(
    document_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    result = service(db).analyze_document(context.merchant_id, context, document_id)
    db.commit()
    return result.model_dump()


@stream_router.post("/stream", response_model=None)
async def stream_generation(
    payload: AIGenerateIn,
    context: RequestContext = Depends(detached_ai_context),
) -> StreamingResponse:
    db = SessionLocal()
    try:
        prepared = service(db).prepare_stream(payload, context)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    def frames() -> Any:
        for item in service(db).stream_events(prepared):
            yield f"event: {item['event']}\n"
            yield f"data: {json.dumps(item, default=str)}\n\n"

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
