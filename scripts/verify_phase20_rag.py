from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from phase17_common import (
    ROOT,
    API_URL,
    BACKEND_URL,
    FOREIGN_MERCHANT_SLUG,
    FRONTEND_URL,
    ApiFailure,
    Client,
    json_body,
    login,
)
from phase20_common import (
    ALL_ENDPOINTS,
    APP_VERSION,
    DATASET_CHECKSUM,
    REQUIRED_EVENTS,
    SYNTHETIC_NOTICE,
    VECTOR_BACKEND,
    assert_notice,
    collect_bodies,
    get_json,
    post_json,
    require_id,
    wait_for_events,
    wait_for_job,
)

MANIFEST = ROOT / "data" / "manifests" / "phase20_rag_verification.json"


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


def main() -> int:
    results: list[dict[str, Any]] = []
    bodies: list[str] = []
    owner = login("phase20-owner", "owner", quiet=True)
    analyst = login("phase20-analyst", "analyst", quiet=True)
    viewer = login("phase20-viewer", "viewer", quiet=True)
    foreign_owner = login("phase20-foreign-owner", "owner", FOREIGN_MERCHANT_SLUG, quiet=True)

    for path in ALL_ENDPOINTS:
        payload = get_json(owner, path, f"authoritative {path}")
        assert_notice(payload, path)
        collect_bodies(bodies, payload)
    record(results, "authoritative_endpoints", endpoints=list(ALL_ENDPOINTS), version=APP_VERSION)

    summary = get_json(owner, "/knowledge/summary", "knowledge summary")
    capabilities = get_json(owner, "/rag/capabilities", "RAG capabilities")
    dataset = get_json(owner, "/rag/dataset", "evaluation dataset")
    embedding = get_json(owner, "/knowledge/embeddings/status", "embedding status")
    if summary.get("app_version") != APP_VERSION:
        raise AssertionError(f"Unexpected summary app version: {summary.get('app_version')}")
    if capabilities.get("read_only") is not True or capabilities.get("mutations_enabled") is not False:
        raise AssertionError("RAG capabilities must be read-only")
    if capabilities.get("vector_backend") != VECTOR_BACKEND:
        raise AssertionError(f"Unexpected vector backend: {capabilities.get('vector_backend')}")
    if dataset.get("checksum") != DATASET_CHECKSUM or dataset.get("case_count") != 24:
        raise AssertionError("Evaluation dataset checksum or case count is invalid")
    if embedding.get("vector_backend") != VECTOR_BACKEND:
        raise AssertionError("Embedding status does not report the verified fallback backend")
    record(
        results,
        "capabilities_and_dataset",
        vector_backend=VECTOR_BACKEND,
        checksum=dataset.get("checksum"),
        case_count=dataset.get("case_count"),
    )

    before_events = get_json(owner, "/events/recent?limit=100", "outbox baseline")
    before_event_ids = {
        str(item.get("event_id"))
        for item in (before_events.get("items") or [])
        if isinstance(item, dict) and item.get("event_id")
    }

    discovery = json_body(post_json(owner, "/knowledge/index/run", {"limit": 50, "force": False}, "source discovery"))
    assert_notice(discovery, "source discovery")
    sources = get_json(
        owner, "/knowledge/sources?source_type=settlement_summary&page=1&page_size=50", "settlement knowledge sources"
    )
    source_id = require_id(sources, "knowledge source")
    job = json_body(post_json(owner, f"/knowledge/sources/{source_id}/reindex", None, "source reindex"))
    assert_notice(job, "source reindex")
    terminal_job = wait_for_job(owner, str(job.get("job_id")))
    if terminal_job.get("status") != "completed":
        raise AssertionError(f"Indexing job ended as {terminal_job.get('status')}: {terminal_job.get('failure_message')}")
    source_detail = get_json(owner, f"/knowledge/sources/{source_id}", "source detail")
    chunks = get_json(owner, f"/knowledge/sources/{source_id}/chunks?page=1&page_size=25", "source chunks")
    assert_notice(source_detail, "source detail")
    assert_notice(chunks, "chunk list")
    chunk_items = chunks.get("items") if isinstance(chunks.get("items"), list) else []
    if not chunk_items:
        raise AssertionError("Indexed source did not produce evidence chunks")
    refs = [str(ref) for item in chunk_items if isinstance(item, dict) for ref in (item.get("financial_refs") or [])]
    settlement_ref = next((ref for ref in refs if ref.startswith(("SET-", "SIMSET-"))), None)
    if not settlement_ref:
        raise AssertionError("Indexed chunks did not carry deterministic settlement references")
    for item in chunk_items:
        if not isinstance(item, dict) or item.get("untrusted") is True:
            raise AssertionError("Indexed chunk was marked untrusted")
    collect_bodies(bodies, discovery)
    collect_bodies(bodies, job)
    collect_bodies(bodies, source_detail)
    collect_bodies(bodies, chunks)
    record(
        results,
        "indexing_and_evidence",
        source_id=source_id,
        job_id=job.get("job_id"),
        chunks=len(chunk_items),
        settlement_refs=len([ref for ref in refs if ref.startswith(("SET-", "SIMSET-"))]),
    )

    retrieval_payload = {
        "question": f"Explain the settlement payout for {settlement_ref}.",
        "strategy": "exact",
        "top_k": 8,
        "filters": {"verification_status": "verified", "currency": "INR", "financial_ref": settlement_ref},
    }
    retrieval = json_body(post_json(owner, "/rag/retrieve", retrieval_payload, "exact RAG retrieval"))
    assert_notice(retrieval, "retrieval")
    evidence = retrieval.get("evidence") if isinstance(retrieval.get("evidence"), list) else []
    if not evidence:
        raise AssertionError("Exact retrieval returned no evidence")
    for item in evidence:
        if not isinstance(item, dict) or item.get("verification_status") != "verified" or item.get("untrusted") is True:
            raise AssertionError("Retrieval returned unverified or untrusted evidence")
        citation = item.get("citation")
        if not isinstance(citation, dict) or not citation.get("source_ref"):
            raise AssertionError("Evidence is missing citation architecture")
    retrieval_refs = [str(ref) for item in evidence if isinstance(item, dict) for ref in (item.get("financial_refs") or [])]
    if settlement_ref not in retrieval_refs:
        raise AssertionError("Exact retrieval did not return the requested settlement reference")
    collect_bodies(bodies, retrieval)
    record(
        results,
        "exact_retrieval",
        request_id=retrieval.get("request_id"),
        intent=retrieval.get("intent"),
        strategy=retrieval.get("strategy"),
        evidence_count=len(evidence),
        exact_count=retrieval.get("exact_count"),
    )

    answer = json_body(
        retry_transient(
            lambda: post_json(owner, "/rag/query", retrieval_payload, "grounded RAG answer")
        )
    )
    assert_notice(answer, "answer")
    request_id = str(answer.get("request_id") or "")
    if not request_id:
        raise AssertionError("RAG answer did not persist a request identifier")
    validation = answer.get("validation") if isinstance(answer.get("validation"), dict) else {}
    if validation.get("citation_valid") is False:
        raise AssertionError("RAG answer contained invalid citations")
    if len(validation.get("unsupported_claims") or []) != 0:
        raise AssertionError("RAG answer contained unsupported claims")
    for finding in answer.get("findings") or []:
        if isinstance(finding, dict) and finding.get("amount_paise") is not None:
            if not isinstance(finding["amount_paise"], int):
                raise AssertionError("RAG finding contains a non-integer monetary amount")
    request_detail = get_json(owner, f"/rag/requests/{request_id}", "request detail")
    request_evidence = get_json(owner, f"/rag/requests/{request_id}/evidence", "request evidence")
    request_answer = get_json(owner, f"/rag/requests/{request_id}/answer", "request answer")
    for payload, label in ((request_detail, "request detail"), (request_evidence, "request evidence"), (request_answer, "stored answer")):
        assert_notice(payload, label)
    collect_bodies(bodies, answer)
    collect_bodies(bodies, request_evidence)
    collect_bodies(bodies, request_answer)
    record(
        results,
        "grounded_answer",
        request_id=request_id,
        answer_status=answer.get("answer_status"),
        citations=len(answer.get("citations") or []),
        provider_model=answer.get("provider_model"),
        citation_valid=validation.get("citation_valid"),
    )

    evaluation = json_body(
        post_json(owner, "/rag/evaluation/run", {"provider_mode": "mock", "limit": 24}, "mock evaluation")
    )
    assert_notice(evaluation, "evaluation run")
    run_id = str(evaluation.get("id") or "")
    if not run_id:
        raise AssertionError("Evaluation run did not persist an identifier")
    run_detail = get_json(owner, f"/rag/evaluation/runs/{run_id}", "evaluation detail")
    run_cases = get_json(owner, f"/rag/evaluation/runs/{run_id}/cases?page=1&page_size=50", "evaluation cases")
    assert_notice(run_detail, "evaluation detail")
    assert_notice(run_cases, "evaluation cases")
    if evaluation.get("dataset_checksum") != DATASET_CHECKSUM:
        raise AssertionError("Evaluation run did not record the verified dataset checksum")
    metrics = evaluation.get("metrics") if isinstance(evaluation.get("metrics"), dict) else {}
    if metrics.get("pass_rate") != 1:
        raise AssertionError(f"Evaluation pass rate was {metrics.get('pass_rate')}")
    collect_bodies(bodies, evaluation)
    collect_bodies(bodies, run_detail)
    collect_bodies(bodies, run_cases)
    record(
        results,
        "evaluation",
        run_id=run_id,
        question_count=evaluation.get("question_count"),
        pass_rate=metrics.get("pass_rate"),
        checksum=evaluation.get("dataset_checksum"),
    )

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
            raise AssertionError("RAG event leaked a forged merchant context")
    collect_bodies(bodies, observed_events)
    record(
        results,
        "committed_outbox_events",
        events={name: event.get("event_id") for name, event in new_events.items()},
    )

    viewer_read = viewer.request("GET", "/knowledge/summary", expected=(200,), purpose="viewer knowledge read")
    viewer_retrieve = viewer.request(
        "POST",
        "/rag/retrieve",
        payload=retrieval_payload,
        expected=(200,),
        purpose="viewer retrieval",
    )
    viewer_index_denied = viewer.request(
        "POST", "/knowledge/index/run", payload={"limit": 1}, expected=(403,), purpose="viewer index denial"
    )
    viewer_evaluation_denied = viewer.request(
        "POST",
        "/rag/evaluation/run",
        payload={"provider_mode": "mock", "limit": 1},
        expected=(403,),
        purpose="viewer evaluation denial",
    )
    viewer_diagnostics_denied = viewer.request(
        "GET", "/rag/diagnostics", expected=(403,), purpose="viewer RAG diagnostics denial"
    )
    anonymous = Client("phase20-anonymous", quiet=True)
    unauthorized = anonymous.request("GET", "/knowledge/summary", expected=(401,), purpose="anonymous knowledge denial")
    csrf_client = login("phase20-csrf-invalid", "owner", quiet=True)
    csrf_client.csrf_token = "invalid-token"
    csrf_denied = csrf_client.request(
        "POST",
        "/rag/retrieve",
        payload=retrieval_payload,
        expected=(403, 409),
        purpose="CSRF denial",
    )
    origin_denied = owner.request(
        "POST",
        "/rag/retrieve",
        payload=retrieval_payload,
        headers={"Origin": "https://evil.example"},
        expected=(403,),
        purpose="origin denial",
    )
    foreign_source = foreign_owner.request(
        "GET",
        f"/knowledge/sources/{source_id}",
        expected=(403, 404),
        purpose="foreign source denial",
    )
    forged_payload = dict(retrieval_payload)
    forged_payload["merchant_id"] = "other-merchant"
    forged = json_body(post_json(owner, "/rag/retrieve", forged_payload, "tenant forgery attempt"))
    assert_notice(forged, "tenant forgery")
    for item in forged.get("exact_matches") or []:
        if isinstance(item, dict) and item.get("merchant_id") == "other-merchant":
            raise AssertionError("Tenant forgery changed the authoritative merchant context")
    collect_bodies(bodies, forged)
    analyst_answer = json_body(post_json(analyst, "/rag/retrieve", retrieval_payload, "analyst retrieval"))
    assert_notice(analyst_answer, "analyst retrieval")
    record(
        results,
        "security_controls",
        viewer_read_status=viewer_read.status,
        viewer_retrieve_status=viewer_retrieve.status,
        viewer_index_denial_status=viewer_index_denied.status,
        viewer_evaluation_denial_status=viewer_evaluation_denied.status,
        viewer_diagnostics_denial_status=viewer_diagnostics_denied.status,
        unauthenticated_status=unauthorized.status,
        csrf_status=csrf_denied.status,
        origin_status=origin_denied.status,
        tenant_status=foreign_source.status,
        forged_merchant_ignored=True,
        analyst_status=200,
    )

    api_key = os.environ.get("GEMINI_API_KEY")
    serialized = "\n".join(bodies)
    if api_key and api_key in serialized:
        raise AssertionError("Gemini API key appeared in an API response")
    if SYNTHETIC_NOTICE not in serialized:
        raise AssertionError("Exact Phase 20 notice was absent from serialized responses")
    record(results, "secret_non_disclosure", exposed=False)

    health = json_body(Client("phase20-health", quiet=True).request("GET", f"{BACKEND_URL}/health", expected=(200,)))
    if health.get("version") != APP_VERSION:
        raise AssertionError(f"Unexpected backend version: {health.get('version')}")
    simulation = get_json(owner, "/simulation/status", "simulation status")
    if simulation.get("status") != "stopped":
        raise AssertionError(f"Simulator must be stopped at Phase 20 handoff: {simulation.get('status')}")
    record(results, "health_and_simulation", version=health.get("version"), simulation_status=simulation.get("status"))

    frontend_urls = [
        f"{FRONTEND_URL}/knowledge?view=overview",
        f"{FRONTEND_URL}/assistant",
        f"{FRONTEND_URL}/documents",
        f"{FRONTEND_URL}/reconciliation",
        f"{FRONTEND_URL}/dashboard",
        f"{FRONTEND_URL}/settings",
        f"{FRONTEND_URL}/login",
        f"{BACKEND_URL}/docs",
        f"{BACKEND_URL}/health",
    ]
    frontend_client = Client("phase20-urls", quiet=True)
    for url in frontend_urls:
        response = frontend_client.request("GET", url, expected=(200,), purpose="required local URL")
        if response.status != 200:
            raise AssertionError(f"Required local URL failed: {url}")
    record(results, "required_local_urls", urls=frontend_urls)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "phase": 20,
        "verdict": "PASS",
        "app_version": APP_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "backend_url": API_URL,
        "frontend_url": FRONTEND_URL,
        "checks": results,
        "issues": [],
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"verdict": "PHASE 20 LIVE VERIFICATION PASS", "checks": len(results), "manifest": str(MANIFEST)}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError) as exc:
        print(json.dumps({"verdict": "PHASE 20 LIVE VERIFICATION FAIL", "error": str(exc)}))
        raise SystemExit(1)
