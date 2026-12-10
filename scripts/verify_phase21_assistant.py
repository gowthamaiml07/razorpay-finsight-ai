from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from phase17_common import (
    API_URL,
    BACKEND_URL,
    FOREIGN_MERCHANT_SLUG,
    FRONTEND_URL,
    ROOT,
    ApiFailure,
    Client,
    json_body,
    login,
)
from phase21_common import (
    ASSISTANT_ENDPOINTS,
    APP_VERSION,
    REQUIRED_EVENTS,
    STAGES,
    SYNTHETIC_NOTICE,
    assert_integer_paise,
    assert_notice,
    collect_bodies,
    get_json,
    post_json,
    require_id,
    wait_for_events,
)

MANIFEST = ROOT / "data" / "manifests" / "phase21_assistant_verification.json"
ACCEPTED_STATUSES = {
    "supported",
    "partially_supported",
    "insufficient_evidence",
    "conflicting_evidence",
    "clarification_required",
}


def record(results: list[dict[str, Any]], name: str, **details: Any) -> None:
    entry = {"check": name, "status": "PASS", **details}
    results.append(entry)
    print(json.dumps(entry, ensure_ascii=False))


def retry_transient(operation: Callable[[], Any]) -> Any:
    markers = ("503 (timeout)", "504 (gateway timeout)", "503 (provider_unavailable)", "500 (timeout)")
    last_error: ApiFailure | None = None
    for attempt in range(3):
        try:
            return operation()
        except ApiFailure as exc:
            last_error = exc
            if attempt == 2 or not any(marker in str(exc) for marker in markers):
                raise
            time.sleep(1.5 * (attempt + 1))
    raise last_error


def send_until_terminal(client: Client, conversation_id: str, content: str, purpose: str) -> dict[str, Any]:
    last_status = ""
    for attempt in range(3):
        response = client.request(
            "POST",
            f"/assistant/conversations/{conversation_id}/messages",
            payload={
                "content": content,
                "strategy": "auto",
                "client_request_id": f"phase21-verify-{conversation_id}-{attempt}",
            },
            expected=(201,),
            purpose=purpose,
        )
        payload = json_body(response)
        status = str(payload.get("status") or "")
        if status in ACCEPTED_STATUSES:
            return payload
        last_status = status
        if status not in {"provider_unavailable", "validation_failed"}:
            break
        time.sleep(1.5 * (attempt + 1))
    raise AssertionError(f"Assistant response did not reach a reviewable status: {last_status}")


def main() -> int:
    results: list[dict[str, Any]] = []
    bodies: list[str] = []
    owner = login("phase21-owner", "owner", quiet=True)
    analyst = login("phase21-analyst", "analyst", quiet=True)
    viewer = login("phase21-viewer", "viewer", quiet=True)
    foreign_owner = login("phase21-foreign-owner", "owner", FOREIGN_MERCHANT_SLUG, quiet=True)

    for path in ASSISTANT_ENDPOINTS:
        payload = get_json(owner, path, f"authoritative {path}")
        assert_notice(payload, path)
        collect_bodies(bodies, payload)
    record(results, "authoritative_endpoints", endpoints=list(ASSISTANT_ENDPOINTS))

    summary = get_json(owner, "/assistant/summary", "assistant summary")
    capabilities = get_json(owner, "/assistant/capabilities", "assistant capabilities")
    diagnostics = get_json(owner, "/assistant/diagnostics", "assistant diagnostics")
    if summary.get("version") != APP_VERSION:
        raise AssertionError(f"Unexpected assistant summary version: {summary.get('version')}")
    if capabilities.get("version") != APP_VERSION:
        raise AssertionError(f"Unexpected assistant capabilities version: {capabilities.get('version')}")
    for key in (
        "conversation_persistence",
        "bounded_memory",
        "streaming",
        "cancellable",
        "regeneration",
        "saved_responses",
        "feedback",
    ):
        if capabilities.get(key) is not True:
            raise AssertionError(f"Assistant capability {key} must be enabled")
    if capabilities.get("mutation_tools") is not False or capabilities.get("hidden_reasoning_stored") is not False:
        raise AssertionError("Assistant must expose no mutation tools or hidden reasoning")
    if capabilities.get("export_formats") != ["markdown", "json"]:
        raise AssertionError("Assistant export formats are invalid")
    if diagnostics.get("notice") != SYNTHETIC_NOTICE:
        raise AssertionError("Assistant diagnostics did not carry the exact notice")
    record(
        results,
        "capabilities_and_diagnostics",
        version=APP_VERSION,
        tool_count=capabilities.get("tool_count"),
        calculation_version=diagnostics.get("calculation_version"),
    )

    before_events = get_json(owner, "/events/recent?limit=100", "outbox baseline")
    before_event_ids = {
        str(item.get("event_id"))
        for item in (before_events.get("items") or [])
        if isinstance(item, dict) and item.get("event_id")
    }

    conversation = json_body(
        post_json(
            owner,
            "/assistant/conversations",
            {"title": "Phase 21 authoritative verification", "context": {"references": ["SET-2026-09-01"]}},
            "conversation creation",
            expected=(201,),
        )
    )
    assert_notice(conversation, "conversation creation")
    conversation_id = require_id(conversation, "conversation creation")
    detail = get_json(owner, f"/assistant/conversations/{conversation_id}", "conversation detail")
    messages_before = get_json(owner, f"/assistant/conversations/{conversation_id}/messages?limit=50", "empty messages")
    assert_notice(detail, "conversation detail")
    assert_notice(messages_before, "message list")
    if messages_before.get("total") != 0:
        raise AssertionError("New assistant conversation was not empty")
    record(results, "persistent_conversation", conversation_id=conversation_id, initial_messages=0)

    message = retry_transient(
        lambda: send_until_terminal(
            owner,
            conversation_id,
            "Why did today's payout differ from expected? Use authoritative settlement evidence.",
            "authoritative assistant answer",
        )
    )
    assert_notice(message, "assistant message")
    structured = message.get("structured_response") if isinstance(message.get("structured_response"), dict) else {}
    if not structured:
        raise AssertionError("Assistant message did not persist a structured response")
    trace = structured.get("calculation_trace") if isinstance(structured.get("calculation_trace"), dict) else None
    if not trace or trace.get("authority") != "PostgreSQL":
        raise AssertionError("Assistant answer did not include a PostgreSQL-authoritative calculation trace")
    assert_integer_paise(trace, "calculation_trace")
    answer_status = str(structured.get("answer_status") or "")
    if answer_status == "supported":
        if not structured.get("citations"):
            raise AssertionError("Supported answer did not include citations")
        if isinstance(structured.get("validation"), dict) and structured["validation"].get("citation_valid") is False:
            raise AssertionError("Supported answer contained invalid citations")
    serialized_message = json.dumps(message, ensure_ascii=False, sort_keys=True)
    if "chain_of_thought" in serialized_message or "hidden_reasoning" in serialized_message:
        raise AssertionError("Assistant response exposed hidden reasoning fields")
    message_id = require_id(message, "assistant message")
    message_evidence = get_json(owner, f"/assistant/messages/{message_id}/evidence", "message evidence")
    assert_notice(message_evidence, "message evidence")
    collect_bodies(bodies, message)
    collect_bodies(bodies, message_evidence)
    record(
        results,
        "grounded_answer",
        message_id=message_id,
        answer_status=answer_status,
        evidence_count=len(message_evidence.get("items") or []),
        trace_entries=len(trace.get("entries") or []),
        provider_model=structured.get("provider_model"),
    )

    feedback = json_body(
        post_json(
            owner,
            f"/assistant/messages/{message_id}/feedback",
            {"helpful": True, "note": "Verified against authoritative trace."},
            "assistant feedback",
        )
    )
    saved = json_body(
        post_json(
            owner,
            f"/assistant/messages/{message_id}/save?saved=true",
            None,
            "assistant save",
        )
    )
    assert_notice(feedback, "assistant feedback")
    assert_notice(saved, "assistant save")
    saved_list = get_json(owner, "/assistant/saved?page=1&page_size=50", "saved assistant responses")
    activity = get_json(owner, "/assistant/activity?page=1&page_size=50", "assistant audit activity")
    assert_notice(saved_list, "saved responses")
    assert_notice(activity, "audit activity")
    if not any(isinstance(item, dict) and item.get("message_id") == message_id for item in saved_list.get("items") or []):
        raise AssertionError("Saved response was not listed by the authoritative endpoint")
    collect_bodies(bodies, feedback)
    collect_bodies(bodies, saved)
    collect_bodies(bodies, saved_list)
    collect_bodies(bodies, activity)
    record(results, "review_controls", feedback=True, saved=True, activity_items=activity.get("total"))

    for export_format in ("markdown", "json"):
        exported = get_json(
            owner,
            f"/assistant/conversations/{conversation_id}/export?export_format={export_format}",
            f"{export_format} export",
        )
        assert_notice(exported, f"{export_format} export")
        if exported.get("format") != export_format or not exported.get("content"):
            raise AssertionError(f"{export_format} export payload is invalid")
        collect_bodies(bodies, exported)
    record(results, "deterministic_export", formats=["markdown", "json"])

    regenerated = json_body(
        post_json(
            owner,
            f"/assistant/messages/{message_id}/regenerate",
            None,
            "assistant regeneration",
            expected=(201,),
        )
    )
    assert_notice(regenerated, "regenerated message")
    if int(regenerated.get("response_version") or 0) <= int(message.get("response_version") or 1):
        raise AssertionError("Regeneration did not create a new response version")
    collect_bodies(bodies, regenerated)
    record(results, "versioned_regeneration", response_version=regenerated.get("response_version"))

    observed_events = wait_for_events(owner, REQUIRED_EVENTS)
    new_events = {
        name: event
        for name, event in observed_events.items()
        if str(event.get("event_id")) not in before_event_ids
    }
    for name in REQUIRED_EVENTS:
        if name not in new_events:
            raise AssertionError(f"Committed-outbox event {name} was not newly published")
    for event in new_events.values():
        if event.get("merchant_id") in {"other-merchant", FOREIGN_MERCHANT_SLUG}:
            raise AssertionError("Assistant event leaked a forged merchant context")
    collect_bodies(bodies, observed_events)
    record(
        results,
        "committed_outbox_events",
        events={name: event.get("event_id") for name, event in new_events.items()},
    )

    viewer_read = viewer.request("GET", "/assistant/conversations", expected=(200,), purpose="viewer assistant read")
    viewer_summary_denied = viewer.request(
        "GET", "/assistant/summary", expected=(403,), purpose="viewer summary denial"
    )
    viewer_diagnostics_denied = viewer.request(
        "GET", "/assistant/diagnostics", expected=(403,), purpose="viewer diagnostics denial"
    )
    viewer_conversation_denied = viewer.request(
        "POST", "/assistant/conversations", payload={"title": "viewer denied"}, expected=(403,), purpose="viewer create denial"
    )
    analyst_create = json_body(
        post_json(analyst, "/assistant/conversations", {"title": "Phase 21 analyst access"}, "analyst create", expected=(201,))
    )
    assert_notice(analyst_create, "analyst create")
    foreign_detail = foreign_owner.request(
        "GET", f"/assistant/conversations/{conversation_id}", expected=(403, 404), purpose="foreign conversation denial"
    )
    anonymous = Client("phase21-anonymous", quiet=True)
    unauthorized = anonymous.request("GET", "/assistant/summary", expected=(401,), purpose="anonymous assistant denial")
    csrf_client = login("phase21-csrf-invalid", "owner", quiet=True)
    csrf_client.csrf_token = "invalid-token"
    csrf_denied = csrf_client.request(
        "POST", "/assistant/conversations", payload={"title": "csrf denied"}, expected=(403, 409), purpose="CSRF denial"
    )
    origin_denied = owner.request(
        "POST",
        "/assistant/conversations",
        payload={"title": "origin denied"},
        headers={"Origin": "https://evil.example"},
        expected=(403,),
        purpose="origin denial",
    )
    forged = json_body(
        post_json(
            owner,
            "/assistant/conversations",
            {"title": "tenant forgery", "context": {"references": ["other-merchant"]}},
            "tenant forgery attempt",
            expected=(201,),
        )
    )
    assert_notice(forged, "tenant forgery")
    if "other-merchant" in json.dumps(forged, ensure_ascii=False, sort_keys=True):
        raise AssertionError("Tenant forgery leaked a forged merchant reference")
    collect_bodies(bodies, forged)
    record(
        results,
        "security_controls",
        viewer_read_status=viewer_read.status,
        viewer_summary_status=viewer_summary_denied.status,
        viewer_diagnostics_status=viewer_diagnostics_denied.status,
        viewer_create_status=viewer_conversation_denied.status,
        analyst_status=analyst_create.get("id") is not None,
        foreign_status=foreign_detail.status,
        unauthenticated_status=unauthorized.status,
        csrf_status=csrf_denied.status,
        origin_status=origin_denied.status,
    )

    api_key = os.environ.get("GEMINI_API_KEY")
    serialized = "\n".join(bodies)
    if api_key and api_key in serialized:
        raise AssertionError("Gemini API key appeared in an API response")
    if SYNTHETIC_NOTICE not in serialized:
        raise AssertionError("Exact Phase 21 notice was absent from serialized responses")
    record(results, "secret_non_disclosure", exposed=False)

    health = json_body(Client("phase21-health", quiet=True).request("GET", f"{BACKEND_URL}/health", expected=(200,)))
    if health.get("version") != APP_VERSION:
        raise AssertionError(f"Unexpected backend version: {health.get('version')}")
    simulation = get_json(owner, "/simulation/status", "simulation status")
    if simulation.get("status") != "stopped":
        raise AssertionError(f"Simulator must be stopped at Phase 21 handoff: {simulation.get('status')}")
    record(results, "health_and_simulation", version=health.get("version"), simulation_status=simulation.get("status"))

    frontend_urls = [
        f"{FRONTEND_URL}/assistant",
        f"{FRONTEND_URL}/assistant?view=activity",
        f"{FRONTEND_URL}/assistant?view=saved",
        f"{FRONTEND_URL}/assistant?view=diagnostics",
        f"{FRONTEND_URL}/knowledge",
        f"{FRONTEND_URL}/dashboard",
        f"{FRONTEND_URL}/settings",
        f"{FRONTEND_URL}/login",
        f"{BACKEND_URL}/docs",
        f"{BACKEND_URL}/health",
    ]
    frontend_client = Client("phase21-urls", quiet=True)
    for url in frontend_urls:
        response = frontend_client.request("GET", url, expected=(200,), purpose="required local URL")
        if response.status != 200:
            raise AssertionError(f"Required local URL failed: {url}")
    record(results, "required_local_urls", urls=frontend_urls, api_url=API_URL)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "phase": 21,
        "verdict": "PASS",
        "app_version": APP_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "stages": list(STAGES),
        "backend_url": API_URL,
        "frontend_url": FRONTEND_URL,
        "checks": results,
        "issues": [],
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"verdict": "PHASE 21 LIVE VERIFICATION PASS", "checks": len(results), "manifest": str(MANIFEST)}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError) as exc:
        print(json.dumps({"verdict": "PHASE 21 LIVE VERIFICATION FAIL", "error": str(exc)}))
        raise SystemExit(1)
