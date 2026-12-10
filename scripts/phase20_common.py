from __future__ import annotations

import json
import time
from typing import Any

from phase17_common import Client, ResponseData, find_identifier, json_body

APP_VERSION = "1.0.0-phase20"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create "
    "official records or execute transactions, and must never replace authoritative financial calculations."
)
DATASET_CHECKSUM = "c29a61d673423a892aca89ec645b4a3c54ec6d2fc6d1016673405e832fe3e4db"
VECTOR_BACKEND = "python_cosine_fallback"

KNOWLEDGE_ENDPOINTS = (
    "/knowledge/summary",
    "/knowledge/sources",
    "/knowledge/jobs",
    "/knowledge/embeddings/status",
    "/knowledge/diagnostics",
    "/knowledge/worker/status",
)
RAG_ENDPOINTS = (
    "/rag/capabilities",
    "/rag/diagnostics",
    "/rag/dataset",
    "/rag/requests",
    "/rag/evaluation/runs",
)
ALL_ENDPOINTS = KNOWLEDGE_ENDPOINTS + RAG_ENDPOINTS

REQUIRED_EVENTS = (
    "knowledge.source.indexed",
    "rag.answer.generated",
    "rag.evaluation.completed",
)


def get_json(client: Client, path: str, purpose: str = "") -> dict[str, Any]:
    response = client.request("GET", path, purpose=purpose)
    return json_body(response)


def post_json(
    client: Client,
    path: str,
    payload: dict[str, Any] | None = None,
    purpose: str = "",
    expected: tuple[int, ...] = (200,),
) -> ResponseData:
    return client.request("POST", path, payload=payload, purpose=purpose, expected=expected)


def assert_notice(payload: dict[str, Any], label: str) -> None:
    if payload.get("notice") != SYNTHETIC_NOTICE:
        raise AssertionError(f"{label} did not carry the exact Phase 20 notice")


def require_id(payload: Any, label: str) -> str:
    identifier = find_identifier(payload, ("id", "source_id", "request_id", "run_id"))
    if not identifier:
        raise AssertionError(f"No identifier was available for {label}")
    return identifier


def wait_for_job(client: Client, job_id: str, timeout_seconds: int = 240) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        payload = get_json(client, "/knowledge/jobs?page=1&page_size=100", "indexing job status")
        items = payload.get("items") if isinstance(payload.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict) or item.get("id") != job_id:
                continue
            status = str(item.get("status") or "")
            if status in {"completed", "failed", "cancelled"}:
                return item
        time.sleep(1)
    raise AssertionError(f"Indexing job {job_id} did not reach a terminal state")


def wait_for_events(client: Client, expected: tuple[str, ...], timeout_seconds: int = 45) -> dict[str, Any]:
    remaining = set(expected)
    observed: dict[str, dict[str, Any]] = {}
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        payload = get_json(client, "/events/recent?limit=100", "committed outbox events")
        items = payload.get("items") if isinstance(payload.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            event_type = str(item.get("event_type") or "")
            if event_type in remaining:
                observed[event_type] = item
                remaining.remove(event_type)
        if not remaining:
            return observed
        time.sleep(1)
    raise AssertionError(f"Missing committed-outbox events: {sorted(remaining)}")


def collect_bodies(bodies: list[str], payload: dict[str, Any]) -> None:
    bodies.append(json.dumps(payload, ensure_ascii=False, sort_keys=True))
