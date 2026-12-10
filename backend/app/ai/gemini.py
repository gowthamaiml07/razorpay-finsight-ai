from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from pydantic import BaseModel

from app.core.config import settings

class GeminiStatus(BaseModel):
    configured: bool
    model: str
    embedding_model: str
    state: str


@dataclass(frozen=True)
class GeminiModel:
    id: str
    display_name: str
    input_token_limit: int
    output_token_limit: int
    capabilities: tuple[str, ...]


@dataclass(frozen=True)
class GeminiUsage:
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None

    @property
    def estimated(self) -> bool:
        return self.input_tokens is None or self.output_tokens is None


@dataclass(frozen=True)
class GeminiResult:
    output_text: str
    model: str
    usage: GeminiUsage
    latency_ms: int
    provider_request_id: str | None


class GeminiError(Exception):
    def __init__(self, category: str, message: str) -> None:
        super().__init__(message)
        self.category = category
        self.message = message


_client_lock = threading.Lock()
_client: Any = None
_models_cache: tuple[datetime, list[GeminiModel]] | None = None
_MODELS_CACHE_SECONDS = 300
_PROVIDER_WORKERS = 8
_provider_slots = threading.BoundedSemaphore(_PROVIDER_WORKERS)
_provider_executor = ThreadPoolExecutor(max_workers=_PROVIDER_WORKERS, thread_name_prefix="gemini")


_quota_lock = threading.Lock()
_provider_requests: deque[float] = deque()
_QUOTA_OPERATIONS = {"Gemini structured generation", "Gemini stream startup", "Gemini embedding batch"}


def _consume_provider_quota() -> None:
    minute, day = settings.gemini_requests_per_minute, settings.gemini_requests_per_day
    if not minute and not day:
        return
    now = time.monotonic()
    with _quota_lock:
        lifetime = 86400 if day else 60
        while _provider_requests and _provider_requests[0] <= now - lifetime:
            _provider_requests.popleft()
        if (day and len(_provider_requests) >= day) or (
            minute and sum(stamp > now - 60 for stamp in _provider_requests) >= minute
        ):
            raise GeminiError("rate_limited", "The configured shared Gemini request budget is exhausted.")
        _provider_requests.append(now)


def _bounded_call(operation: Callable[[], Any], timeout: float, label: str) -> Any:
    if timeout <= 0:
        raise GeminiError("timeout", f"{label} timed out before the provider responded.")
    if not _provider_slots.acquire(blocking=False):
        raise GeminiError("provider_unavailable", "The Gemini gateway is busy. Try again shortly.")
    try:
        if label in _QUOTA_OPERATIONS:
            _consume_provider_quota()
        future = _provider_executor.submit(operation)
    except BaseException:
        _provider_slots.release()
        raise
    future.add_done_callback(lambda _: _provider_slots.release())
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError as exc:
        future.cancel()
        raise GeminiError("timeout", f"{label} exceeded the configured provider timeout.") from exc


def get_gemini_status() -> GeminiStatus:
    configured = settings.gemini_configured
    return GeminiStatus(
        configured=configured,
        model=settings.gemini_model,
        embedding_model=settings.gemini_embedding_model,
        state="configured" if configured else "development_not_configured",
    )


def sdk_version() -> str:
    try:
        return version("google-genai")
    except PackageNotFoundError:
        return "unavailable"


def sanitize_provider_error(exc: BaseException) -> str:
    return {
        "rate_limited": "Gemini capacity is temporarily limited.",
        "auth_failed": "Gemini rejected the configured credentials.",
        "model_unavailable": "The Gemini model is unavailable.",
        "timeout": "Gemini exceeded the configured provider timeout.",
        "provider_unavailable": "Gemini is temporarily unavailable.",
        "invalid_request": "Gemini rejected the request.",
    }.get(classify_provider_error(exc), "The Gemini provider request failed.")


def classify_provider_error(exc: BaseException) -> str:
    name = type(exc).__name__.lower()
    message = str(exc).lower()
    status = getattr(exc, "code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    if status == 429 or "rate limit" in message or "quota" in message:
        return "rate_limited"
    if status == 401 or status == 403 or "api key" in message or "authentication" in message or "permission" in message:
        return "auth_failed"
    if status == 404 or "not found" in message or "model" in message and "unsupported" in message:
        return "model_unavailable"
    if "timeout" in name or "timeout" in message or "timed out" in message:
        return "timeout"
    if status in (500, 502, 503, 504) or "connection" in name or "network" in message or "unavailable" in message:
        return "provider_unavailable"
    if "validation" in name or "invalid" in message:
        return "invalid_request"
    return "provider_error"


def _client_or_raise() -> Any:
    if not settings.gemini_configured:
        raise GeminiError("api_key_missing", "Gemini is not configured on this backend.")
    from google import genai
    from google.genai import types

    global _client
    with _client_lock:
        if _client is None:
            _client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds * 1000)),
            )
        return _client


def _normalize_model_id(model_id: str) -> str:
    return model_id.removeprefix("models/")


def _capabilities_for(model_id: str) -> tuple[str, ...]:
    normalized = _normalize_model_id(model_id).lower()
    if "embedding" in normalized:
        return ("embeddings",)
    if "image" in normalized or "banana" in normalized:
        return ("image_generation", "multimodal")
    if not normalized.startswith("gemini-") or "omni" in normalized or "gemma" in normalized:
        return ()
    capabilities = ["text", "structured_output", "streaming", "function_calling", "multimodal_documents"]
    if "gemini-4" in normalized or "3.8-flash" in normalized:
        capabilities.append("structured_output_with_tools")
    return tuple(capabilities)


def discover_models(force: bool = False) -> list[GeminiModel]:
    global _models_cache
    now = datetime.now(timezone.utc)
    if not force and _models_cache is not None:
        cached_at, cached = _models_cache
        if now - cached_at < timedelta(seconds=_MODELS_CACHE_SECONDS):
            return cached
    client = _client_or_raise()
    try:
        models = list(client.models.list())
    except Exception as exc:
        raise GeminiError(classify_provider_error(exc), sanitize_provider_error(exc)) from exc
    discovered: list[GeminiModel] = []
    for model in models:
        name = str(getattr(model, "name", "") or "")
        if not name:
            continue
        discovered.append(
            GeminiModel(
                id=name,
                display_name=str(getattr(model, "display_name", None) or name),
                input_token_limit=int(getattr(model, "input_token_limit", 0) or 0),
                output_token_limit=int(getattr(model, "output_token_limit", 0) or 0),
                capabilities=_capabilities_for(name),
            )
        )
    discovered.sort(key=lambda item: item.id)
    _models_cache = (now, discovered)
    return discovered


def select_model(preferred: str | None = None) -> str:
    if settings.gemini_free_tier_only:
        return validate_model(preferred)
    candidate = _normalize_model_id(preferred or settings.gemini_model)
    available = {
        _normalize_model_id(item.id)
        for item in discover_models()
        if "structured_output" in item.capabilities
    }
    if candidate in available:
        return candidate
    fallback = _normalize_model_id(settings.gemini_model)
    if fallback in available:
        return fallback
    for item in sorted(available):
        if item.startswith("gemini-3.8-flash") or item.startswith("gemini-4-"):
            return item
    if available:
        return sorted(available)[0]
    raise GeminiError("model_unavailable", "No compatible Gemini model is available.")


def validate_model(preferred: str | None = None) -> str:
    candidate = _normalize_model_id(preferred or settings.gemini_model)
    if settings.gemini_free_tier_only and candidate != "gemini-3.1-flash-lite":
        raise GeminiError("model_unavailable", "The requested model is outside the deployment allowlist.")
    available = {
        _normalize_model_id(item.id)
        for item in discover_models()
        if "structured_output" in item.capabilities
    }
    if candidate in available:
        return candidate
    raise GeminiError("model_unavailable", "The selected Gemini model is not available.")


def model_capabilities(model_id: str) -> list[str]:
    normalized = _normalize_model_id(model_id)
    for model in discover_models():
        if _normalize_model_id(model.id) == normalized:
            return list(model.capabilities)
    return list(_capabilities_for(normalized))


def extract_usage(interaction: Any) -> GeminiUsage:
    usage = getattr(interaction, "usage", None)
    if usage is None:
        return GeminiUsage(None, None, None)

    def first(*names: str) -> int | None:
        for name in names:
            value = getattr(usage, name, None)
            if value is not None:
                try:
                    return int(value)
                except (TypeError, ValueError):
                    continue
        return None

    return GeminiUsage(
        input_tokens=first("input_tokens", "prompt_token_count", "prompt_tokens"),
        output_tokens=first("output_tokens", "candidates_token_count", "candidates_tokens"),
        total_tokens=first("total_tokens", "total_token_count"),
    )


def generate_json(
    *,
    model: str,
    input_text: str,
    schema: dict[str, Any],
    timeout: float | None = None,
    max_retries: int | None = None,
    store: bool = False,
    strict_model: bool = False,
) -> GeminiResult:
    client = _client_or_raise()
    attempts = settings.gemini_max_retries if max_retries is None else max_retries
    started = time.monotonic()
    deadline = started + (timeout or settings.gemini_timeout_seconds)
    choose_model = validate_model if strict_model else select_model
    selected = _bounded_call(lambda: choose_model(model), deadline - started, "Gemini model selection")
    last_error: GeminiError | None = None
    for attempt in range(attempts + 1):
        try:
            interaction = _bounded_call(
                lambda: client.interactions.create(
                    model=selected,
                    input=input_text,
                    generation_config={"max_output_tokens": settings.gemini_max_output_tokens},
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": schema,
                    },
                    store=store,
                    timeout=max(0.0, deadline - time.monotonic()),
                ),
                max(0.0, deadline - time.monotonic()),
                "Gemini structured generation",
            )
            output_text = str(getattr(interaction, "output_text", "") or "")
            if not output_text:
                raise GeminiError("invalid_response", "Gemini returned an empty structured response.")
            provider_id = getattr(interaction, "id", None) or getattr(interaction, "interaction_id", None)
            return GeminiResult(
                output_text=output_text,
                model=selected,
                usage=extract_usage(interaction),
                latency_ms=int((time.monotonic() - started) * 1000),
                provider_request_id=str(provider_id) if provider_id else None,
            )
        except GeminiError as exc:
            last_error = exc
            if exc.category not in {"timeout", "provider_unavailable", "rate_limited"}:
                raise
        except Exception as exc:
            category = classify_provider_error(exc)
            last_error = GeminiError(category, sanitize_provider_error(exc))
            if category not in {"timeout", "provider_unavailable", "rate_limited"}:
                raise last_error from exc
        if attempt < attempts:
            backoff = min(0.25 * (2**attempt), 2.0)
            if time.monotonic() + backoff >= deadline:
                break
            time.sleep(backoff)
    raise last_error or GeminiError("provider_error", "Gemini request failed.")


def stream_text(
    *,
    model: str,
    input_text: str,
    timeout: float | None = None,
) -> Iterator[str]:
    client = _client_or_raise()
    budget = timeout or settings.gemini_timeout_seconds
    deadline = time.monotonic() + budget
    selected = _bounded_call(lambda: select_model(model), budget, "Gemini model selection")
    stream = None
    try:
        stream = _bounded_call(
            lambda: client.interactions.create(
                model=selected,
                input=input_text,
                generation_config={"max_output_tokens": settings.gemini_max_output_tokens},
                stream=True,
                automatic_continuation=False,
                timeout=max(0.0, deadline - time.monotonic()),
            ),
            deadline - time.monotonic(),
            "Gemini stream startup",
        )
        iterator = iter(stream)
        while True:
            event = _bounded_call(
                lambda: next(iterator),
                max(0.0, deadline - time.monotonic()),
                "Gemini stream response",
            )
            if getattr(event, "event_type", None) != "step.delta":
                continue
            delta = getattr(event, "delta", None)
            if getattr(delta, "text", None):
                yield str(delta.text)
    except StopIteration:
        pass
    except GeminiError:
        raise
    except Exception as exc:
        raise GeminiError(classify_provider_error(exc), sanitize_provider_error(exc)) from exc
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            close()


def test_connection(model: str | None = None) -> dict[str, Any]:
    class ConnectionProbe(BaseModel):
        answer: str
        ok: bool

    result = generate_json(
        model=model or settings.gemini_model,
        input_text="Return a JSON object with answer set to pong and ok set to true.",
        schema=ConnectionProbe.model_json_schema(),
        timeout=min(settings.gemini_timeout_seconds, 30.0),
        max_retries=0,
    )
    payload = ConnectionProbe.model_validate_json(result.output_text)
    return {
        "success": payload.ok and payload.answer.lower() == "pong",
        "model": result.model,
        "latency_ms": result.latency_ms,
        "structured_output_valid": True,
        "usage": result.usage,
    }
