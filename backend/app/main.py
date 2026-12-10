import asyncio
import logging
import threading
import time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.ai import stream_router as ai_stream_router
from app.api.v1.router import router as api_v1_router
from app.core.config import settings
from app.core.errors import (
    APIError,
    api_error_handler,
    http_error_handler,
    validation_error_handler,
)
from app.core.logging import configure_logging
from app.schemas.health import HealthResponse
from app.services.events import event_dispatcher
from app.core.version import APP_VERSION
from app.db.session import probe_database
from app.documents.worker import document_processing_worker
from app.knowledge.worker import knowledge_indexing_worker
from app.services.health import get_health_payload
from app.services.reporting import recover_interrupted_reports, scheduler_tick
from app.services.simulation import simulation_manager

configure_logging()
logger = logging.getLogger(__name__)


async def _report_scheduler_loop() -> None:
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(scheduler_tick)
            if settings.background_batch_size:
                await asyncio.to_thread(document_processing_worker.fill_queue)
                await asyncio.to_thread(knowledge_indexing_worker.fill_queue)
        except Exception:
            logger.exception("Report scheduler tick failed.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await simulation_manager.startup()
    scheduler_task: asyncio.Task[None] | None = None
    try:
        try:
            await asyncio.to_thread(recover_interrupted_reports)
        except Exception:
            logger.exception("Report recovery failed during startup.")
        scheduler_task = asyncio.create_task(_report_scheduler_loop())
        await event_dispatcher.startup()
        document_processing_worker.start()
        try:
            await asyncio.to_thread(knowledge_indexing_worker.bootstrap)
        except Exception:
            logger.exception("Knowledge index recovery failed during startup.")
        knowledge_indexing_worker.start()
        try:
            yield
        finally:
            if scheduler_task is not None:
                scheduler_task.cancel()
                with suppress(asyncio.CancelledError):
                    await scheduler_task
            await event_dispatcher.shutdown()
        document_processing_worker.shutdown()
        knowledge_indexing_worker.shutdown()
    finally:
        await simulation_manager.shutdown()


AUTH_RATE_LIMIT_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/accept-invitation",
    }
)


class BoundedAuthRateLimiter:
    def __init__(self, max_keys: int = 2048) -> None:
        self._max_keys = max_keys
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._events.clear()

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            if key not in self._events:
                if len(self._events) >= self._max_keys:
                    self._events.popitem(last=False)
                self._events[key] = deque()
            events = self._events[key]
            while events and now - events[0] >= window_seconds:
                events.popleft()
            if len(events) >= limit:
                return False
            events.append(now)
            self._events.move_to_end(key)
            return True


auth_rate_limiter = BoundedAuthRateLimiter()


class AuthRateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method", "").upper() not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path", "")).rstrip("/") or "/"
        if path not in AUTH_RATE_LIMIT_PATHS:
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        client_host = str(client[0]) if client else "unknown"
        key = f"{client_host}|{path}"
        if not auth_rate_limiter.allow(key, settings.auth_rate_limit_per_minute):
            response = JSONResponse(
                status_code=429,
                content={
                    "error": "rate_limited",
                    "message": "Too many authentication attempts. Try again shortly.",
                    "details": None,
                },
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        content_security_policy = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": content_security_policy,
        }
        if path.startswith("/api/v1/auth/"):
            headers["Cache-Control"] = "no-store"
        if settings.auth_cookie_secure:
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                mutable = MutableHeaders(scope=message)
                for name, value in headers.items():
                    mutable[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


app = FastAPI(
    title=settings.app_name,
    version=APP_VERSION,
    description="Merchant financial intelligence prototype backed by PostgreSQL and deterministic financial records.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Last-Event-ID", "Cache-Control", "X-CSRF-Token", "X-Requested-With"],
    expose_headers=["Content-Disposition", "X-Report-Checksum"],
)

app.add_middleware(AuthRateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.add_exception_handler(APIError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)


async def database_error_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("Database request failed", exc_info=exc)
    return JSONResponse(
        status_code=503,
        content={
            "error": "database_unavailable",
            "message": "The database is temporarily unavailable.",
            "details": None,
        },
    )


app.add_exception_handler(SQLAlchemyError, database_error_handler)


@app.get("/health", response_model=HealthResponse)
def root_health() -> HealthResponse:
    return get_health_payload()


app.include_router(api_v1_router)
app.include_router(ai_stream_router)


@app.get("/ready", include_in_schema=False)
def readiness() -> JSONResponse:
    try:
        probe_database()
    except (SQLAlchemyError, OSError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ready"})