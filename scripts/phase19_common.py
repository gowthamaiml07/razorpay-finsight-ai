from __future__ import annotations

import json
from typing import Any

from phase17_common import (
    ROOT,
    API_URL,
    BACKEND_URL,
    FRONTEND_URL,
    Client,
    ResponseData,
    find_identifier,
    json_body,
    login,
)

APP_VERSION = "1.0.0-phase19"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute "
    "transactions or create official records, and must never replace authoritative financial calculations."
)
CALCULATION_VERSION = "phase19-ai-tools-v1"
PROMPT_VERSION = "ai-financial-v1"

AI_ENDPOINTS = (
    "/ai/status",
    "/ai/models",
    "/ai/capabilities",
    "/ai/config",
    "/ai/tools",
    "/ai/requests",
    "/ai/usage",
    "/ai/usage/trends",
    "/ai/diagnostics",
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
    if payload.get("synthetic_data_notice") != SYNTHETIC_NOTICE:
        raise AssertionError(f"{label} did not carry the exact Phase 19 notice")


def assert_integer_paise(payload: dict[str, Any], label: str) -> None:
    trace = payload.get("calculation_trace")
    if not isinstance(trace, dict):
        raise AssertionError(f"{label} did not return a calculation trace")
    if trace.get("authority") != "PostgreSQL":
        raise AssertionError(f"{label} calculation authority is not PostgreSQL")
    entries = trace.get("entries")
    if not isinstance(entries, list):
        raise AssertionError(f"{label} calculation entries are invalid")
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("value_paise"), int):
            raise AssertionError(f"{label} contains a non-integer monetary value")


def first_document_id(client: Client) -> str:
    payload = get_json(client, "/documents?page=1&page_size=10", "document library")
    identifier = find_identifier(payload, ("id", "document_id"))
    if not identifier:
        raise AssertionError("No persisted document identifier was available for AI document analysis")
    return identifier


def parse_sse(body: bytes) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    text = body.decode("utf-8", errors="replace")
    for frame in text.split("\n\n"):
        data_line = next((line for line in frame.splitlines() if line.startswith("data:")), None)
        if not data_line:
            continue
        try:
            parsed = json.loads(data_line[5:].strip())
        except ValueError:
            continue
        if isinstance(parsed, dict):
            events.append(parsed)
    return events
