from __future__ import annotations

import hashlib
import math
import threading
import time
from collections import OrderedDict
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.gemini import (
    GeminiError,
    _bounded_call,
    classify_provider_error,
    sanitize_provider_error,
)
from app.core.config import settings

EMBEDDING_VERSION = "phase20-embed-v1"
EMBEDDING_MODEL = settings.gemini_embedding_model or "gemini-embedding-001"
VECTOR_DIMENSION = 768
VECTOR_BACKEND = "python_cosine_fallback"
MAX_INPUT_CHARS = 12000
MAX_BATCH_SIZE = 16
MAX_CACHE_ENTRIES = 2048


def content_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def pgvector_available(db: Session) -> bool:
    row = db.execute(
        text("select installed_version from pg_available_extensions where name = 'vector'")
    ).fetchone()
    if row is None:
        return False
    return bool(row[0])


class EmbeddingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._client: Any | None = None
        self._client_lock = threading.Lock()
        self._cache: OrderedDict[tuple[str, str, str, str], list[float]] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def _get_client(self) -> Any:
        from google import genai
        from google.genai import types

        if not settings.gemini_configured:
            raise GeminiError("api_key_missing", "Gemini embeddings are not configured on this backend.")
        with self._client_lock:
            if self._client is None:
                self._client = genai.Client(
                    api_key=settings.gemini_api_key,
                    http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds * 1000)),
                )
            return self._client

    def _cache_get(self, key: tuple[str, str, str, str]) -> list[float] | None:
        with self._cache_lock:
            if key not in self._cache:
                self._misses += 1
                return None
            self._hits += 1
            value = self._cache.pop(key)
            self._cache[key] = value
            return list(value)

    def _cache_put(self, key: tuple[str, str, str, str], vector: list[float]) -> None:
        with self._cache_lock:
            self._cache[key] = list(vector)
            while len(self._cache) > MAX_CACHE_ENTRIES:
                self._cache.popitem(last=False)

    def embed_texts(self, texts: list[str], purpose: str = "document") -> list[dict[str, Any]]:
        if not texts:
            return []
        normalized = [str(value or "").strip()[:MAX_INPUT_CHARS] for value in texts]
        if any(not value for value in normalized):
            raise GeminiError("invalid_request", "Embedding inputs must not be empty.")
        results: list[dict[str, Any] | None] = [None] * len(normalized)
        for start in range(0, len(normalized), MAX_BATCH_SIZE):
            batch = normalized[start : start + MAX_BATCH_SIZE]
            uncached: list[tuple[int, str, str, tuple[str, str, str, str]]] = []
            for offset, value in enumerate(batch):
                checksum = content_checksum(value)
                key = (purpose, EMBEDDING_MODEL, EMBEDDING_VERSION, checksum)
                cached = self._cache_get(key)
                if cached is None:
                    uncached.append((start + offset, value, checksum, key))
                else:
                    results[start + offset] = {
                        "vector": cached,
                        "model": EMBEDDING_MODEL,
                        "version": EMBEDDING_VERSION,
                        "dimension": len(cached),
                        "checksum": checksum,
                        "input_chars": len(value),
                        "estimated_tokens": estimate_tokens(value),
                        "provider_usage_metadata": {},
                        "latency_ms": 0,
                        "cached": True,
                    }
            if uncached:
                generated = self._embed_batch([item[1] for item in uncached], purpose)
                for item, generated_item in zip(uncached, generated):
                    vector = [float(value) for value in generated_item["vector"]]
                    if not vector or len(vector) != VECTOR_DIMENSION:
                        raise GeminiError(
                            "invalid_response",
                            f"Embedding model returned an unexpected dimension: {len(vector)}.",
                        )
                    if not all(math.isfinite(value) for value in vector):
                        raise GeminiError("invalid_response", "Embedding model returned non-finite values.")
                    self._cache_put(item[3], vector)
                    generated_item["vector"] = vector
                    generated_item["cached"] = False
                    generated_item["checksum"] = item[2]
                    generated_item["input_chars"] = len(item[1])
                    generated_item["estimated_tokens"] = estimate_tokens(item[1])
                    results[item[0]] = generated_item
        return [item for item in results if item is not None]

    def _embed_batch(self, batch: list[str], purpose: str) -> list[dict[str, Any]]:
        client = self._get_client()
        started = time.monotonic()
        task_type = "RETRIEVAL_QUERY" if purpose == "query" else "RETRIEVAL_DOCUMENT"
        from google.genai import types

        config = types.EmbedContentConfig(task_type=task_type, output_dimensionality=VECTOR_DIMENSION)
        retryable = {"rate_limited", "timeout", "provider_unavailable"}
        for attempt in range(settings.gemini_max_retries + 1):
            try:
                response = _bounded_call(
                    lambda: client.models.embed_content(
                        model=EMBEDDING_MODEL,
                        contents=batch,
                        config=config,
                    ),
                    settings.gemini_timeout_seconds,
                    "Gemini embedding batch",
                )
                break
            except GeminiError as exc:
                if exc.category not in retryable or attempt >= settings.gemini_max_retries:
                    raise
                time.sleep(1.5 * (attempt + 1))
            except Exception as exc:
                category = classify_provider_error(exc)
                if category not in retryable or attempt >= settings.gemini_max_retries:
                    raise GeminiError(category, sanitize_provider_error(exc)) from exc
                time.sleep(1.5 * (attempt + 1))
        latency_ms = int((time.monotonic() - started) * 1000)
        embeddings = list(getattr(response, "embeddings", []) or [])
        if len(embeddings) != len(batch):
            raise GeminiError("invalid_response", "Embedding provider returned an unexpected batch size.")
        usage = getattr(response, "usage_metadata", None) or getattr(response, "usage", None)
        usage_payload: dict[str, Any] = {}
        if usage is not None:
            for name in ("prompt_token_count", "total_token_count", "input_tokens", "total_tokens"):
                value = getattr(usage, name, None)
                if value is not None:
                    usage_payload[name] = int(value)
        return [
            {
                "vector": [float(value) for value in getattr(item, "values", []) or []],
                "model": EMBEDDING_MODEL,
                "version": EMBEDDING_VERSION,
                "dimension": VECTOR_DIMENSION,
                "provider_usage_metadata": usage_payload,
                "latency_ms": latency_ms,
                "cached": False,
            }
            for item in embeddings
        ]

    def status(self, merchant_id: str) -> dict[str, Any]:
        completed, pending, failed, last = self.db.execute(
            text(
                "select count(*) filter (where status = 'completed'), "
                "count(*) filter (where status != 'completed'), "
                "count(*) filter (where status = 'failed'), max(created_at) "
                "from knowledge_embeddings where merchant_id = :merchant_id"
            ),
            {"merchant_id": merchant_id},
        ).one()
        return {
            "model": EMBEDDING_MODEL,
            "version": EMBEDDING_VERSION,
            "dimension": VECTOR_DIMENSION,
            "vector_backend": VECTOR_BACKEND,
            "pgvector_available": pgvector_available(self.db),
            "completed": completed,
            "pending": pending,
            "failed": failed,
            "cache_entries": len(self._cache),
            "cache_hits": self._hits,
            "cache_misses": self._misses,
            "last_embedding_at": last,
            "provider_mode": "live" if settings.gemini_configured else "not_configured",
        }


def get_embedding_service(db: Session) -> EmbeddingService:
    service = db.info.get("finsight_embedding_service")
    if service is None:
        service = EmbeddingService(db)
        db.info["finsight_embedding_service"] = service
    return service
