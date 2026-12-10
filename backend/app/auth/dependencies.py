import secrets
from collections.abc import AsyncGenerator
from urllib.parse import urlparse

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.auth_context import RequestContext, activate, build_context, deactivate
from app.core.config import settings
from app.core.errors import APIError
from app.core.permissions import Permission, is_public_path, required_permission
from app.db.session import get_db
from app.models.merchant import Merchant, User

from app.auth import sessions

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if settings.environment == "production":
        origin_value = origin
        if not origin_value and referer:
            parsed = urlparse(referer)
            origin_value = f"{parsed.scheme}://{parsed.netloc}"
        if origin_value in settings.cors_origins:
            return
        raise APIError(403, "origin_mismatch", "Unsafe requests require an authorized frontend origin.")
    candidates = [value for value in (origin, referer) if value]
    expected = (request.url.hostname or "").lower()
    for candidate in candidates:
        try:
            host = (urlparse(candidate).hostname or "").lower()
        except ValueError:
            continue
        if host and host == expected:
            return
    raise APIError(
        status_code=403,
        code="origin_mismatch",
        message="Unsafe requests require a matching Origin or Referer header.",
    )


def _validate_public_csrf(request: Request) -> None:
    cookie = request.cookies.get(sessions.CSRF_COOKIE)
    header = request.headers.get("X-CSRF-Token")
    if not cookie or not header or not secrets.compare_digest(cookie, header):
        raise APIError(
            status_code=403,
            code="csrf_invalid",
            message="A matching CSRF cookie and header are required.",
        )


async def enforce_request_access(
    request: Request,
    db: Session = Depends(get_db),
) -> AsyncGenerator[RequestContext | None, None]:
    path = request.url.path.rstrip("/") or "/"
    method = request.method.upper()
    token = None
    try:
        if method == "OPTIONS":
            yield None
            return

        if is_public_path(path):
            if method in UNSAFE_METHODS:
                _validate_origin(request)
                _validate_public_csrf(request)
            yield None
            return

        session = sessions.resolve_session(db, request.cookies.get(sessions.SESSION_COOKIE))
        if session is None:
            raise APIError(
                status_code=401,
                code="authentication_required",
                message="Sign in to continue.",
            )

        user = db.get(User, session.user_id)
        merchant = db.get(Merchant, session.merchant_id)
        if (
            user is None
            or not user.is_active
            or user.merchant_id != session.merchant_id
            or merchant is None
            or merchant.status.value != "active"
        ):
            raise APIError(
                status_code=401,
                code="authentication_required",
                message="The active session is no longer valid.",
            )

        if method in UNSAFE_METHODS:
            _validate_origin(request)
            if not sessions.csrf_token_matches(session, request.headers.get("X-CSRF-Token")):
                raise APIError(
                    status_code=403,
                    code="csrf_invalid",
                    message="The CSRF token does not match the active session.",
                )

        sessions.touch_session(db, session)
        context = build_context(
            session_id=session.id,
            user_id=user.id,
            merchant_id=user.merchant_id,
            role=user.role,
            email=user.email,
        )
        permission = required_permission(method, path)
        if not context.has_permission(permission):
            raise APIError(
                status_code=403,
                code="permission_denied",
                message="Your role does not allow this operation.",
                details={"permission": permission.value if permission else None},
            )
        request.state.auth_context = context
        token = activate(context)
        yield context
    finally:
        if token is not None:
            deactivate(token)


def get_merchant_context(request: Request) -> RequestContext:
    context = getattr(request.state, "auth_context", None)
    if context is None:
        raise APIError(
            status_code=401,
            code="authentication_required",
            message="Merchant context is available only for authenticated sessions.",
        )
    return context


def require_permission(permission: Permission | None):
    def dependency(context: RequestContext = Depends(get_merchant_context)) -> RequestContext:
        if permission is not None and not context.has_permission(permission):
            raise APIError(
                status_code=403,
                code="permission_denied",
                message="Your role does not allow this operation.",
            )
        return context

    return dependency


def public_config() -> "ConfigResponse":
    from app.schemas.health import ConfigResponse
    from app.services.health import get_config_payload

    return get_config_payload()
