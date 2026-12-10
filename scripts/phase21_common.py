from __future__ import annotations

import json
import time
from typing import Any

from phase17_common import Client, ResponseData, find_identifier, json_body

APP_VERSION = "1.0.0-phase21"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, "
    "do not execute transactions or create official records, and must never replace authoritative financial calculations."
)

ASSISTANT_ENDPOINTS = (
    "/assistant/summary",
    "/assistant/capabilities",
    "/assistant/diagnostics",
    "/assistant/activity",
    "/assistant/saved",
    "/assistant/conversations",
)

STAGES = (
    "understanding_question",
    "retrieving_financial_records",
    "searching_supporting_documents",
    "calculating_financial_results",
    "validating_evidence",
    "preparing_response",
)

REQUIRED_EVENTS = (
    "assistant.conversation.created",
    "assistant.message.completed",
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
        raise AssertionError(f"{label} did not carry the exact Phase 21 notice")


def require_id(payload: Any, label: str) -> str:
    identifier = find_identifier(payload, ("id", "conversation_id", "message_id"))
    if not identifier:
        raise AssertionError(f"No identifier was available for {label}")
    return identifier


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


def assert_integer_paise(value: Any, label: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key.endswith("_paise") and item is not None and not isinstance(item, int):
                raise AssertionError(f"{label}.{key} is not an integer paise amount")
            assert_integer_paise(item, f"{label}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            assert_integer_paise(item, f"{label}[{index}]")
