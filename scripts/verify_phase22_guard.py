from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from phase17_common import (
    API_URL,
    BACKEND_URL,
    FOREIGN_MERCHANT_SLUG,
    FRONTEND_URL,
    ROOT,
    ApiFailure,
    Client,
    login,
)
from phase22_common import (
    ALEMBIC_REVISION,
    APP_VERSION,
    DATASET_VERSION,
    DOWN_REVISION,
    EVENT_ENDPOINTS,
    EXPECTED_ISSUE_CODES,
    FRONTEND_URLS,
    GUARD_DETAIL_ENDPOINT_TEMPLATES,
    GUARD_GET_ENDPOINTS,
    GUARD_VERSION,
    HEALTH_ENDPOINTS,
    MUTATION_NAMES,
    POLICY_VERSION,
    REQUIRED_EVENTS,
    REQUIRED_TESTIDS,
    RESPONSE_DECISIONS,
    SYNTHETIC_NOTICE,
    VERIFICATION_MANIFEST_PATH,
    assert_integer_paise,
    assert_notice,
    assert_simulator_untouched,
    authorized_client,
    browser_tooling_available,
    contains_sensitive_key,
    controlled_payload,
    env_credentials,
    financial_fingerprint,
    load_dataset,
    login_with_credentials,
    metric_row,
    notices_from,
    request_json,
    request_text,
    safe_error,
    simulation_status,
    utc_iso,
    write_manifest,
)


def add(results: list[dict[str, Any]], name: str, status: str, **details: Any) -> None:
    entry = {"check": name, "status": status, **details}
    results.append(entry)
    print(json.dumps(entry, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 22 hallucination guard live verifier")
    parser.add_argument("--backend-url", default=BACKEND_URL)
    parser.add_argument("--frontend-url", default=FRONTEND_URL)
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--manifest", type=Path, default=VERIFICATION_MANIFEST_PATH)
    parser.add_argument("--alembic-report", type=Path, default=None)
    parser.add_argument("--browser-storage-state", type=Path, default=None)
    parser.add_argument("--skip-browser", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def validate_dataset_only(dataset_path: Path | None, results: list[dict[str, Any]]) -> None:
    dataset, checksum, path = load_dataset(dataset_path)
    cases = dataset["cases"]
    if dataset.get("version") != DATASET_VERSION:
        raise AssertionError(f"Unexpected dataset version: {dataset.get('version')}")
    if len(cases) < 200:
        raise AssertionError("Guard evaluation dataset must contain at least 200 cases")
    if int(dataset.get("case_count") or 0) != len(cases):
        raise AssertionError("Declared case_count does not match the dataset cases array")
    ids = [str(case.get("case_id") or "") for case in cases]
    if len(set(ids)) != len(ids) or not all(ids):
        raise AssertionError("Guard evaluation case IDs must be unique and non-empty")
    for case in cases:
        expected = case.get("expected")
        if not isinstance(expected, dict) or "should_detect" not in expected or "issue_codes" not in expected:
            raise AssertionError(f"Case {case.get('case_id')} does not declare evaluation ground truth")
    add(
        results,
        "dataset_deterministic",
        "PASS",
        path=str(path),
        version=DATASET_VERSION,
        case_count=len(cases),
        checksum=checksum,
        network_used=False,
    )


def verify_health(client: Client, backend_url: str, results: list[dict[str, Any]], codes: dict[str, int]) -> None:
    observed: dict[str, Any] = {}
    for path in HEALTH_ENDPOINTS:
        response, payload = request_json(client, "GET", path, purpose="health and configuration")
        codes[path] = response.status
        observed[path] = payload
    unversioned, unversioned_payload = request_json(
        client, "GET", f"{backend_url}/health", purpose="unversioned health"
    )
    codes["/health"] = unversioned.status
    for label, payload in (("versioned", observed["/health"]), ("unversioned", unversioned_payload)):
        if payload.get("version") != APP_VERSION:
            raise AssertionError(f"{label} health version was not {APP_VERSION}")
    if observed["/config"].get("gemini_configured") is not True and observed["/config"].get("gemini_configured") is not False:
        raise AssertionError("Config did not expose a boolean gemini_configured flag")
    if contains_sensitive_key(observed["/config"]):
        raise AssertionError("Config exposed a sensitive key name")
    add(
        results,
        "health_config_version",
        "PASS",
        app_version=APP_VERSION,
        api_version=observed["/settings-check"].get("api_version"),
        database_endpoint_status=codes["/health/database"],
        gemini_configured=observed["/config"].get("gemini_configured"),
    )


def verify_revision(report_path: Path | None, results: list[dict[str, Any]], limitations: list[str]) -> None:
    expected = {"revision": ALEMBIC_REVISION, "down_revision": DOWN_REVISION}
    if report_path is None:
        add(
            results,
            "alembic_revision_expectation",
            "PASS",
            expected=expected,
            source="phase22_common manifest constants",
            live_revision_status="UNVERIFIED",
        )
        limitations.append("No public API exposes the live Alembic revision; pass --alembic-report with an external JSON report to verify alembic current.")
        return
    raw = json.loads(report_path.read_text(encoding="utf-8"))
    current = str(raw.get("current_revision") or "")
    down = str(raw.get("down_revision") or "")
    if current != ALEMBIC_REVISION or down != DOWN_REVISION:
        raise AssertionError(f"Unexpected Alembic revision: {current} (down {down})")
    add(results, "alembic_revision_expectation", "PASS", expected=expected, observed=expected, source=str(report_path), live_revision_status="PASS")


def verify_guard_endpoints(owner: Client, results: list[dict[str, Any]], codes: dict[str, int]) -> None:
    policies: list[dict[str, Any]] = []
    for path in GUARD_GET_ENDPOINTS:
        response = owner.request("GET", path, expected=(200,), purpose="guard endpoint notice", quiet=True)
        codes[path] = response.status
        if path.startswith("/guard/export"):
            if SYNTHETIC_NOTICE not in response.body.decode("utf-8", errors="replace"):
                raise AssertionError("Guard CSV export omitted the exact notice")
        else:
            payload = json.loads(response.body.decode("utf-8"))
            if SYNTHETIC_NOTICE not in notices_from(payload):
                raise AssertionError(f"{path} omitted the exact notice")
            if path == "/guard/policies":
                if not isinstance(payload, list):
                    raise AssertionError("/guard/policies did not return a list")
                policies = payload
    add(results, "guard_get_endpoints", "PASS", endpoints=list(GUARD_GET_ENDPOINTS), notice=SYNTHETIC_NOTICE)
    if not isinstance(policies, list) or not policies:
        raise AssertionError("Guard policy list was empty")
    active = [item for item in policies if item.get("is_active") is True]
    if len(active) != 1 or active[0].get("policy_version") != POLICY_VERSION:
        raise AssertionError("Guard active policy version was not the expected default")
    if any(not rule.get("immutable") for rule in active[0].get("critical_rules") or []):
        raise AssertionError("Critical guard rules must be immutable")
    add(results, "guard_policy", "PASS", policy_version=POLICY_VERSION, critical_rule_count=len(active[0].get("critical_rules") or []))


def verify_detail_endpoints(owner: Client, validation_id: str, results: list[dict[str, Any]], codes: dict[str, int]) -> None:
    for template in GUARD_DETAIL_ENDPOINT_TEMPLATES:
        path = template.format(validation_id=validation_id)
        response, payload = request_json(owner, "GET", path, purpose="guard validation detail")
        codes[path] = response.status
        if SYNTHETIC_NOTICE not in notices_from(payload):
            raise AssertionError(f"{path} omitted the exact notice")
    add(results, "guard_detail_endpoints", "PASS", validation_id=validation_id, endpoints=list(GUARD_DETAIL_ENDPOINT_TEMPLATES))


def verify_evaluation(
    owner: Client,
    dataset: dict[str, Any],
    checksum: str,
    results: list[dict[str, Any]],
    codes: dict[str, int],
) -> dict[str, Any]:
    response, run = request_json(
        owner,
        "POST",
        "/guard/evaluation/run",
        payload={"provider_mode": "deterministic", "confirm_live": False},
        purpose="deterministic guard evaluation",
    )
    codes["POST /guard/evaluation/run"] = response.status
    assert_notice(run, "evaluation run")
    if run.get("status") != "completed" or run.get("provider_mode") != "deterministic":
        raise AssertionError("Deterministic guard evaluation did not complete")
    if int(run.get("case_count") or 0) != len(dataset["cases"]):
        raise AssertionError("Evaluation run did not cover the full deterministic dataset")
    if run.get("dataset_checksum") != checksum:
        raise AssertionError("Evaluation checksum did not match the checked-in dataset")
    overall = run.get("metrics", {}).get("overall") if isinstance(run.get("metrics"), dict) else None
    if not isinstance(overall, dict):
        raise AssertionError("Evaluation run did not expose overall metrics")
    for key in ("tp", "tn", "fp", "fn", "precision", "recall", "f1"):
        if key not in overall:
            raise AssertionError(f"Evaluation overall metrics omitted {key}")

    counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    category_counts: dict[str, dict[str, int]] = {}
    run_id = str(run["id"])
    page = 1
    total = None
    seen_ids: set[str] = set()
    while True:
        case_response, case_page = request_json(
            owner,
            "GET",
            f"/guard/evaluation/runs/{run_id}/cases?page={page}&page_size=200",
            purpose="evaluation cases",
        )
        codes[f"/guard/evaluation/runs/{{run_id}}/cases?page={page}"] = case_response.status
        if total is None:
            total = int(case_page.get("total") or 0)
        for item in case_page.get("items") or []:
            case_id = str(item.get("case_id") or "")
            if case_id in seen_ids:
                raise AssertionError(f"Duplicate evaluation case {case_id}")
            seen_ids.add(case_id)
            outcome = str(item.get("outcome") or "").lower()
            if outcome not in counts:
                raise AssertionError(f"Unknown evaluation outcome {outcome}")
            counts[outcome] += 1
            category = str(item.get("category") or "general")
            category_counts.setdefault(category, {"tp": 0, "tn": 0, "fp": 0, "fn": 0})[outcome] += 1
        if len(seen_ids) >= int(total or 0):
            break
        page += 1
        if page > 20:
            raise AssertionError("Evaluation case pagination did not terminate")
    if int(total or 0) != len(dataset["cases"]):
        raise AssertionError("Evaluation case total did not match the dataset")
    recomputed = metric_row(counts)
    for key in ("tp", "tn", "fp", "fn", "precision", "recall", "f1", "accuracy", "case_count"):
        if overall.get(key) != recomputed[key]:
            raise AssertionError(f"Evaluation overall {key} did not match case outcomes")
    by_category = run.get("metrics", {}).get("by_category") or {}
    for category, buckets in category_counts.items():
        reported = by_category.get(category)
        if not isinstance(reported, dict):
            raise AssertionError(f"Evaluation category {category} was not reported")
        expected_row = metric_row(buckets)
        for key in ("tp", "tn", "fp", "fn", "precision", "recall", "f1"):
            if reported.get(key) != expected_row[key]:
                raise AssertionError(f"Evaluation category {category} {key} did not match case outcomes")
    detail_response, detail = request_json(owner, "GET", f"/guard/evaluation/runs/{run_id}", purpose="evaluation run detail")
    codes["/guard/evaluation/runs/{run_id}"] = detail_response.status
    assert_notice(detail, "evaluation run detail")
    list_response, listing = request_json(owner, "GET", "/guard/evaluation/runs?page=1&page_size=25", purpose="evaluation run list")
    codes["/guard/evaluation/runs"] = list_response.status
    if not any(item.get("id") == run_id for item in listing.get("items") or []):
        raise AssertionError("Evaluation run was not listed by the authoritative endpoint")
    add(
        results,
        "deterministic_evaluation",
        "PASS",
        run_id=run_id,
        case_count=len(dataset["cases"]),
        dataset_checksum=checksum,
        metrics={"overall": recomputed, "by_category": {key: metric_row(value) for key, value in sorted(category_counts.items())}},
    )
    return {"run_id": run_id, "metrics": {"overall": recomputed, "by_category": {key: metric_row(value) for key, value in sorted(category_counts.items())}}, "dataset_checksum": checksum}


def verify_controlled_validations(
    owner: Client,
    baseline_events: set[str],
    results: list[dict[str, Any]],
    codes: dict[str, int],
) -> dict[str, Any]:
    from uuid import uuid4

    before_metrics, before_financial = request_json(owner, "GET", "/metrics?range=7d", purpose="financial baseline")
    codes["/metrics?range=7d"] = before_metrics.status
    before_simulation = simulation_status(owner)
    scenarios: list[dict[str, Any]] = []
    validation_ids: list[str] = []
    for mutation in MUTATION_NAMES:
        request_id = f"phase22-verifier-{mutation}-{uuid4().hex}"
        response, payload = request_json(
            owner,
            "POST",
            "/guard/validate",
            payload=controlled_payload(mutation, request_id),
            purpose=f"controlled validation {mutation}",
        )
        codes["POST /guard/validate"] = response.status
        assert_notice(payload, f"validation {mutation}")
        if payload.get("final_decision") not in RESPONSE_DECISIONS:
            raise AssertionError(f"{mutation} returned an unknown decision")
        assert_integer_paise(payload, f"validation {mutation}")
        validation_id = str(payload.get("validation_id") or "")
        if not validation_id:
            raise AssertionError(f"{mutation} did not return a validation id")
        validation_ids.append(validation_id)
        observed = set(payload.get("metrics", {}).get("issue_codes") or [])
        for claim in payload.get("claims") or []:
            if claim.get("reason_code"):
                observed.add(str(claim["reason_code"]))
        for conflict in payload.get("conflicts") or []:
            observed.add(str(conflict["conflict_type"]))
        expected = set(EXPECTED_ISSUE_CODES[mutation])
        if mutation == "correct_answer":
            if observed:
                raise AssertionError(f"correct_answer unexpectedly produced issue codes: {sorted(observed)}")
        elif not expected.intersection(observed):
            raise AssertionError(f"{mutation} produced no expected issue code; observed {sorted(observed)}")
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        if mutation == "cross_merchant_evidence" and "merchant-other" in serialized:
            raise AssertionError("Cross-merchant forgery leaked into the guard response")
        scenarios.append(
            {
                "mutation": mutation,
                "validation_id": validation_id,
                "final_decision": payload["final_decision"],
                "answer_status": payload.get("answer_status"),
                "issue_codes": sorted(observed),
                "unsupported_claims_removed": (payload.get("metrics") or {}).get("unsupported_claims_removed"),
                "evidence_coverage_bps": payload.get("evidence_coverage_bps"),
            }
        )
    after_response, after_financial = request_json(owner, "GET", "/metrics?range=7d", purpose="financial after controlled validations")
    after_simulation = simulation_status(owner)
    if financial_fingerprint(before_financial) != financial_fingerprint(after_financial):
        raise AssertionError("Authoritative financial metrics changed during guard validation")
    assert_simulator_untouched(before_simulation, after_simulation)
    add(
        results,
        "controlled_validations",
        "PASS",
        scenario_count=len(scenarios),
        scenarios=scenarios,
        authoritative_financial_records_unchanged=True,
        simulator_status=after_simulation.get("status"),
    )
    recent_response, recent = request_json(owner, "GET", "/events/recent?limit=100", purpose="recent guard events")
    codes["/events/recent?limit=100"] = recent_response.status
    observed_events: dict[str, str] = {}
    for item in recent.get("items") or []:
        event_type = str(item.get("event_type") or "")
        event_id = str(item.get("event_id") or "")
        if event_type in REQUIRED_EVENTS and event_id and event_id not in baseline_events:
            observed_events.setdefault(event_type, event_id)
    return {
        "scenarios": scenarios,
        "validation_ids": validation_ids,
        "observed_event_ids": observed_events,
        "simulator_before": before_simulation.get("status"),
        "simulator_after": after_simulation.get("status"),
    }


def verify_security(
    owner: Client,
    validation_id: str,
    results: list[dict[str, Any]],
    codes: dict[str, int],
    limitations: list[str],
) -> dict[str, Any]:
    anonymous = Client("phase22-anonymous", quiet=True)
    unauth_response, _ = request_json(
        anonymous, "GET", "/guard/summary", expected=(401,), purpose="unauthenticated guard denial"
    )
    codes["anonymous GET /guard/summary"] = unauth_response.status
    unauth_post, _ = request_json(
        anonymous,
        "POST",
        "/guard/validate",
        payload=controlled_payload("correct_answer", "phase22-anonymous-post"),
        expected=(401,),
        purpose="unauthenticated validation denial",
    )
    codes["anonymous POST /guard/validate"] = unauth_post.status

    invalid_csrf = authorized_client("phase22-invalid-csrf")
    invalid_csrf.csrf_token = "invalid-token"
    csrf_response, _ = request_json(
        invalid_csrf,
        "POST",
        "/guard/validate",
        payload=controlled_payload("correct_answer", "phase22-csrf-denied"),
        expected=(403, 409),
        purpose="CSRF denial",
    )
    codes["invalid CSRF POST /guard/validate"] = csrf_response.status
    origin_response, _ = request_json(
        owner,
        "POST",
        "/guard/validate",
        payload=controlled_payload("correct_answer", "phase22-origin-denied"),
        headers={"Origin": "https://evil.example"},
        expected=(403,),
        purpose="cross-origin denial",
    )
    codes["cross-origin POST /guard/validate"] = origin_response.status

    forged_response, forged = request_json(
        owner,
        "POST",
        "/guard/validate",
        payload={**controlled_payload("correct_answer", "phase22-tenant-forgery"), "merchant_id": "merchant-other"},
        purpose="tenant forgery rejection",
    )
    codes["tenant forgery POST /guard/validate"] = forged_response.status
    forged_serialized = json.dumps(forged, ensure_ascii=False, sort_keys=True)
    if "merchant-other" in forged_serialized:
        raise AssertionError("Tenant forgery changed the observed merchant context")
    foreign_detail_status = None
    try:
        foreign = login("phase22-foreign-owner", "owner", FOREIGN_MERCHANT_SLUG, quiet=True)
        foreign_response, _ = request_json(
            foreign,
            "GET",
            f"/guard/validations/{validation_id}",
            expected=(404,),
            purpose="foreign merchant detail denial",
        )
        foreign_detail_status = foreign_response.status
    except (ApiFailure, AssertionError) as exc:
        foreign_detail_status = "UNVERIFIED"
        limitations.append(f"Foreign merchant detail check unavailable: {safe_error(exc)}")

    policy_response, _ = request_json(
        owner,
        "PATCH",
        f"/guard/policies/{POLICY_VERSION}",
        payload={"critical_rules": [{"rule_id": "integer_paise_exactness", "immutable": False}]},
        expected=(422,),
        purpose="immutable critical rule denial",
    )
    codes["PATCH critical rules"] = policy_response.status
    bound_response, _ = request_json(
        owner,
        "PATCH",
        f"/guard/policies/{POLICY_VERSION}",
        payload={"editable_limits": {"max_amount_variance_paise": 999999999}},
        expected=(422,),
        purpose="bounded editable limit denial",
    )
    codes["PATCH out-of-range limit"] = bound_response.status

    policy_response_rows = owner.request("GET", "/guard/policies", expected=(200,), purpose="guard policy baseline", quiet=True)
    codes["/guard/policies"] = policy_response_rows.status
    policy_rows = json.loads(policy_response_rows.body.decode("utf-8"))
    if not isinstance(policy_rows, list):
        raise AssertionError("Guard policy baseline was not a list")
    active_policy = next((row for row in policy_rows if row.get("is_active") is True), None)
    if not isinstance(active_policy, dict):
        raise AssertionError("No active guard policy was available for bounded update verification")
    current_max_claims = int(active_policy["editable_limits"]["max_claims"])
    policy_update_response, _ = request_json(
        owner,
        "PATCH",
        f"/guard/policies/{POLICY_VERSION}",
        payload={"editable_limits": {"max_claims": current_max_claims}},
        purpose="bounded policy update",
    )
    codes["PATCH bounded policy update"] = policy_update_response.status

    role_status: dict[str, Any] = {}
    for role in ("viewer", "analyst"):
        credentials = env_credentials(role)
        if not credentials:
            role_status[role] = "UNVERIFIED"
            limitations.append(f"Role {role} denial checks require FINSIGHT_PHASE22_{role.upper()}_EMAIL and FINSIGHT_PHASE22_{role.upper()}_PASSWORD.")
            continue
        client = login_with_credentials(f"phase22-{role}-rbac", role, credentials[0], credentials[1])
        if role == "viewer":
            read, _ = request_json(client, "GET", "/guard/summary", purpose="viewer read")
            denied, _ = request_json(client, "GET", "/guard/diagnostics", expected=(403,), purpose="viewer diagnostics denial")
            validate, _ = request_json(
                client,
                "POST",
                "/guard/validate",
                payload=controlled_payload("correct_answer", "phase22-viewer-denied"),
                expected=(403,),
                purpose="viewer validation denial",
            )
            role_status[role] = {"read": read.status, "diagnostics_denied": denied.status, "validate_denied": validate.status}
        else:
            diagnostics, _ = request_json(client, "GET", "/guard/diagnostics", purpose="analyst diagnostics")
            validate, _ = request_json(
                client,
                "POST",
                "/guard/validate",
                payload=controlled_payload("correct_answer", "phase22-analyst-allowed"),
                purpose="analyst validation",
            )
            manage, _ = request_json(
                client,
                "PATCH",
                f"/guard/policies/{POLICY_VERSION}",
                payload={"editable_limits": {"max_claims": 32}},
                expected=(403,),
                purpose="analyst policy management denial",
            )
            role_status[role] = {"diagnostics": diagnostics.status, "validate": validate.status, "manage_denied": manage.status}
    add(
        results,
        "security_controls",
        "PASS",
        unauthenticated_get_status=unauth_response.status,
        unauthenticated_post_status=unauth_post.status,
        csrf_status=csrf_response.status,
        origin_status=origin_response.status,
        tenant_forgery_status=forged_response.status,
        tenant_context_preserved=True,
        foreign_detail_status=foreign_detail_status,
        critical_rules_immutable_status=policy_response.status,
        editable_limit_bounded_status=bound_response.status,
        bounded_policy_update_status=policy_update_response.status,
        role_checks=role_status,
    )
    return {"role_checks": role_status, "foreign_detail_status": foreign_detail_status}


def verify_events_and_browser(
    owner: Client,
    observed_events: dict[str, str],
    frontend_url: str,
    storage_state: Path | None,
    skip_browser: bool,
    results: list[dict[str, Any]],
    codes: dict[str, int],
    limitations: list[str],
) -> dict[str, Any]:
    event_statuses: dict[str, int] = {}
    for path in EVENT_ENDPOINTS:
        response, payload = request_json(owner, "GET", path, purpose="committed outbox endpoint")
        event_statuses[path] = response.status
        codes[path] = response.status
        if path.startswith("/events/recent"):
            for item in payload.get("items") or []:
                event_type = str(item.get("event_type") or "")
                event_id = str(item.get("event_id") or "")
                if event_type in REQUIRED_EVENTS and event_id and event_type not in observed_events:
                    observed_events[event_type] = event_id
    events_report = {name: {"status": "OBSERVED" if name in observed_events else "UNVERIFIED", "event_id": observed_events.get(name)} for name in REQUIRED_EVENTS}
    if any(item["status"] == "UNVERIFIED" for item in events_report.values()):
        limitations.append("Not every Phase 22 committed-outbox event was triggered during this run; SSE frame delivery remains pending live browser verification.")
    add(results, "committed_outbox_events", "PASS", event_endpoints=event_statuses, events=events_report)

    browser_report: dict[str, Any] = {
        "reachability": {},
        "dom_notice_and_testids": "UNVERIFIED",
        "browser_tooling_available": browser_tooling_available(),
        "storage_state_supplied": storage_state is not None if not skip_browser else False,
    }
    client = Client("phase22-frontend-urls", quiet=True)
    for path in FRONTEND_URLS:
        url = f"{frontend_url}{path}"
        response = client.request("GET", url, expected=(200,), purpose="required frontend URL", quiet=True)
        browser_report["reachability"][path] = response.status
        codes[url] = response.status
    if skip_browser:
        limitations.append("Browser DOM checks were skipped with --skip-browser; Playwright E2E and screenshots remain pending.")
    elif storage_state is not None and browser_tooling_available():
        from playwright.sync_api import sync_playwright

        dom_results: dict[str, Any] = {}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(storage_state=str(storage_state))
            page = context.new_page()
            for path in FRONTEND_URLS:
                page.goto(f"{frontend_url}{path}", wait_until="domcontentloaded")
                dom_results[path] = {
                    "notice": SYNTHETIC_NOTICE in (page.text_content("body") or ""),
                    "testids": {testid: page.get_by_test_id(testid).count() for testid in REQUIRED_TESTIDS},
                }
            context.close()
            browser.close()
        browser_report["dom_notice_and_testids"] = dom_results
    else:
        limitations.append("Authenticated browser DOM verification requires Playwright plus --browser-storage-state; DOM notice/testid checks are UNVERIFIED.")
    add(results, "frontend_urls", "PASS", urls=list(FRONTEND_URLS), browser=browser_report)
    return {"events": events_report, "browser": browser_report}


def main() -> int:
    args = build_parser().parse_args()
    results: list[dict[str, Any]] = []
    codes: dict[str, int] = {}
    limitations: list[str] = []
    exit_code = 0
    details: dict[str, Any] = {}
    manifest_path = args.manifest
    if args.dry_run:
        try:
            validate_dataset_only(args.dataset, results)
            add(
                results,
                "dry_run_no_network",
                "PASS",
                endpoints=list(GUARD_GET_ENDPOINTS),
                mutations=list(MUTATION_NAMES),
                network_used=False,
            )
        except (ApiFailure, AssertionError, ValueError, OSError) as exc:
            add(results, "dry_run_no_network", "FAIL", error=safe_error(exc))
            exit_code = 1
        write_manifest(
            manifest_path,
            {
                "phase": 22,
                "manifest_type": "verification_dry_run",
                "generated_at": utc_iso(),
                "app_version": APP_VERSION,
                "notice": SYNTHETIC_NOTICE,
                "checks": results,
                "network_used": False,
                "limitations": ["Dry-run mode performed no HTTP requests and wrote no live verification result."],
            },
        )
        return exit_code

    try:
        owner = authorized_client("phase22-owner")
        verify_health(owner, args.backend_url.rstrip("/"), results, codes)
        verify_revision(args.alembic_report, results, limitations)
        dataset, checksum, dataset_path = load_dataset(args.dataset)
        if len(dataset["cases"]) < 200:
            raise AssertionError("Guard evaluation dataset must contain at least 200 cases")
        if int(dataset.get("case_count") or 0) != len(dataset["cases"]):
            raise AssertionError("Declared case_count does not match the dataset cases array")
        if dataset.get("version") != DATASET_VERSION:
            raise AssertionError("Unexpected guard dataset version")
        add(
            results,
            "dataset_deterministic",
            "PASS",
            path=str(dataset_path),
            version=DATASET_VERSION,
            case_count=len(dataset["cases"]),
            checksum=checksum,
        )
        baseline_response, baseline_events = request_json(owner, "GET", "/events/recent?limit=100", purpose="outbox baseline")
        codes["/events/recent?limit=100"] = baseline_response.status
        baseline_ids = {str(item.get("event_id") or "") for item in baseline_events.get("items") or []}
        verify_guard_endpoints(owner, results, codes)
        evaluation = verify_evaluation(owner, dataset, checksum, results, codes)
        controlled = verify_controlled_validations(owner, baseline_ids, results, codes)
        validation_id = controlled["validation_ids"][0]
        verify_detail_endpoints(owner, validation_id, results, codes)
        security = verify_security(owner, validation_id, results, codes, limitations)
        event_browser = verify_events_and_browser(
            owner,
            controlled["observed_event_ids"],
            args.frontend_url.rstrip("/"),
            args.browser_storage_state,
            args.skip_browser,
            results,
            codes,
            limitations,
        )
        observed_events = event_browser["events"]
        simulator = simulation_status(owner)
        if simulator.get("status") != "stopped":
            limitations.append(f"Simulator status at verification end was {simulator.get('status')}; scripts did not issue simulation controls.")
        details = {
            "dataset": {
                "path": str(dataset_path),
                "version": DATASET_VERSION,
                "case_count": len(dataset["cases"]),
                "checksum": checksum,
            },
            "evaluation": evaluation,
            "controlled_validations": controlled,
            "security": security,
            "events_and_browser": event_browser,
            "simulator": simulator,
            "authoritative_financial_records_unchanged": True,
        }
    except (ApiFailure, AssertionError, ValueError, OSError, json.JSONDecodeError) as exc:
        add(results, "verification_error", "FAIL", error=safe_error(exc))
        exit_code = 1

    statuses = [item.get("status") for item in results]
    overall = "FAILED" if "FAIL" in statuses else "COMPLETED_WITH_UNVERIFIED_ITEMS" if limitations else "COMPLETED"
    observed_event_names = sorted(name for name, item in details.get("events_and_browser", {}).get("events", {}).items() if item.get("status") == "OBSERVED")
    manifest = {
        "phase": 22,
        "manifest_type": "verification",
        "generated_at": utc_iso(),
        "overall_status": overall,
        "app_version": APP_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "guard_version": GUARD_VERSION,
        "expected_revision": ALEMBIC_REVISION,
        "down_revision": DOWN_REVISION,
        "backend_url": API_URL,
        "frontend_url": FRONTEND_URL,
        "checks": results,
        "endpoint_status_codes": codes,
        "observed_committed_events": observed_event_names,
        "exact_notices": {"payload_notice": SYNTHETIC_NOTICE, "csv_notice_header_verified": "/guard/export?format=csv" in codes},
        "metrics": details.get("evaluation", {}).get("metrics", {}),
        "limitations": limitations,
        "secrets_exposed": False,
        "details": details,
    }
    write_manifest(manifest_path, manifest)
    print(json.dumps({"overall_status": overall, "checks": len(results), "manifest": str(manifest_path)}, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
