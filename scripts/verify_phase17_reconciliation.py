from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from phase17_common import (
    APP_VERSION,
    API_URL,
    BACKEND_URL,
    CALCULATION_VERSION,
    DEFAULT_MERCHANT_SLUG,
    FOREIGN_MERCHANT_SLUG,
    FRONTEND_URL,
    MATCHING_RULE_VERSION,
    SYNTHETIC_NOTICE,
    ApiFailure,
    error_code,
    find_identifier,
    idempotency_key,
    json_body,
    login,
    require_identifier,
    utc_now,
)

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "manifests" / "phase17_reconciliation_verification.json"

FINANCIAL_URL_GROUPS = {
    "dashboard": [
        "/",
        "/dashboard",
        "/dashboard?range=30d",
    ],
    "transactions": [
        "/transactions",
        "/transactions?view=overview",
        "/transactions/explorer",
        "/transactions/explorer?range=30d&page=1&page_size=25",
        "/transactions/analytics",
        "/transactions/analytics?range=30d",
        "/transactions/failures",
        "/transactions/methods",
        "/transactions/{transaction_id}",
    ],
    "settlements": [
        "/settlements",
        "/settlements?view=overview",
        "/settlements/explorer",
        "/settlements/explorer?range=30d&page=1&page_size=25",
        "/settlements/analytics",
        "/settlements/analytics?range=30d",
        "/settlements/reconciliation",
        "/settlements/discrepancies",
        "/settlements/{settlement_id}",
    ],
    "invoices": [
        "/invoices",
        "/invoices?view=overview",
        "/invoices/explorer",
        "/invoices/explorer?range=30d&page=1&page_size=25",
        "/invoices/analytics",
        "/invoices/analytics?range=30d",
        "/invoices/aging",
        "/invoices/{invoice_id}",
    ],
    "refunds": [
        "/refunds",
        "/refunds?view=overview",
        "/refunds/explorer",
        "/refunds/explorer?range=30d&page=1&page_size=25",
        "/refunds/analytics",
        "/refunds/analytics?range=30d",
        "/refunds/reasons",
        "/refunds/failures",
        "/refunds/{refund_id}",
    ],
    "tax": [
        "/tax",
        "/tax/overview",
        "/tax/overview?range=30d",
        "/tax/processing-fees",
        "/tax/invoice-gst",
        "/tax/adjustments",
        "/tax/reconciliation",
        "/tax/compliance",
        "/tax/reports",
        "/tax/evidence",
    ],
    "reports": [
        "/reports",
        "/reports/history",
        "/reports/{report_id}",
    ],
}

ADDITIONAL_PRESERVED_API_URLS = [
    "/merchant",
    "/metrics",
    "/events/status",
    "/events/metrics",
    "/events/recent?limit=5",
    "/settings-check",
    "/reports/templates",
    "/reports/summary",
    "/reports/configurations",
    "/reports/schedules",
    "/alerts/summary",
    "/alerts/trends",
    "/alerts/rules",
    "/alerts/notifications",
    "/anomalies/summary",
    "/anomalies/model/status",
    "/alerts/export",
    "/tax/intelligence/reconciliation",
    "/tax/intelligence/data-quality",
    "/tax/intelligence/insights",
]


class Verification:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.issues: list[str] = []
        self.notice_checks: list[dict[str, Any]] = []
        self.started_at = utc_now()

    def record(
        self,
        name: str,
        outcome: str,
        status: int | None,
        expected: list[int],
        purpose: str,
        *,
        layer: str = "api",
        role: str = "owner",
        detail: str = "",
    ) -> None:
        self.checks.append(
            {
                "name": name,
                "layer": layer,
                "role": role,
                "method": purpose.split(" ")[0] if " " in purpose else "GET",
                "status": status,
                "expected": expected,
                "outcome": outcome,
                "detail": detail,
                "checked_at": utc_now(),
            }
        )
        if outcome == "fail":
            self.issues.append(f"{name}: {detail or f'status {status}'}")

    def request(
        self,
        client: Any,
        method: str,
        path: str,
        purpose: str,
        *,
        expected: tuple[int, ...] = (200,),
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        accept: str = "application/json",
        notice: bool = False,
        layer: str = "api",
        role: str = "owner",
        name: str | None = None,
    ) -> Any:
        label = name or f"{method.upper()} {path}"
        try:
            response = client.request(
                method,
                path,
                payload=payload,
                headers=headers,
                expected=expected,
                purpose=purpose,
                accept=accept,
            )
        except ApiFailure as exc:
            self.record(label, "fail", 0, list(expected), f"{method.upper()} {path}", layer=layer, role=role, detail=str(exc))
            return None
        self.record(
            label,
            "pass",
            response.status,
            list(expected),
            f"{method.upper()} {path}",
            layer=layer,
            role=role,
        )
        if notice:
            self.check_notice(label, response.body)
        return response

    def check_notice(self, name: str, body: bytes) -> None:
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self.notice_checks.append({"endpoint": name, "outcome": "fail", "detail": "invalid JSON"})
            self.issues.append(f"{name}: notice check received invalid JSON")
            return
        actual = payload.get("synthetic_data_notice") if isinstance(payload, dict) else None
        outcome = "pass" if actual == SYNTHETIC_NOTICE else "fail"
        self.notice_checks.append({"endpoint": name, "outcome": outcome})
        if outcome == "fail":
            self.issues.append(f"{name}: synthetic notice mismatch")

    def summary(self) -> dict[str, Any]:
        passed = sum(1 for item in self.checks if item["outcome"] == "pass")
        failed = len(self.checks) - passed
        return {
            "started_at": self.started_at,
            "finished_at": utc_now(),
            "total_checks": len(self.checks),
            "passed_checks": passed,
            "failed_checks": failed,
            "notice_checks": len(self.notice_checks),
            "notice_failures": sum(1 for item in self.notice_checks if item["outcome"] == "fail"),
            "verdict": "PASS" if not self.issues else "FAIL",
        }


def payload_of(verification: Verification, response: Any, name: str) -> dict[str, Any] | None:
    if response is None:
        return None
    try:
        return json_body(response)
    except ApiFailure as exc:
        verification.record(name, "fail", response.status, [200], name, detail=str(exc))
        return None


def build_financial_urls(ids: dict[str, str | None], verification: Verification) -> list[dict[str, str]]:
    urls: list[dict[str, str]] = []
    for group, paths in FINANCIAL_URL_GROUPS.items():
        for path in paths:
            resolved = path
            for key, value in ids.items():
                resolved = resolved.replace("{" + key + "}", value or "")
            if "{" in resolved:
                verification.issues.append(f"Unresolved financial URL placeholder in {resolved}")
                continue
            urls.append({"group": group, "path": resolved})
    return urls


def main() -> int:
    verification = Verification()
    owners: dict[str, Any] = {}
    result_id: str | None = None
    merchant_id = ""
    try:
        owners["owner"] = login("verify-phase17-owner", "owner", quiet=True)
        owners["viewer"] = login("verify-phase17-viewer", "viewer", quiet=True)
        owners["analyst"] = login("verify-phase17-analyst", "analyst", quiet=True)
        owners["foreign"] = login("verify-phase17-foreign", "owner", FOREIGN_MERCHANT_SLUG, quiet=True)
        session = json_body(owners["owner"].request("GET", "/auth/session", quiet=True))
        merchant_id = str(session.get("merchant_id") or "")
        if not merchant_id:
            verification.issues.append("Authenticated session did not disclose a merchant context")
    except ApiFailure as exc:
        verification.issues.append(str(exc))
        write_manifest(verification, {}, None, "", [])
        return 1

    owner = owners["owner"]
    viewer = owners["viewer"]
    analyst = owners["analyst"]
    foreign = owners["foreign"]

    health = verification.request(owner, "GET", "/health", "GET /health", name="backend health")
    health_payload = payload_of(verification, health, "backend health payload")
    version = str(health_payload.get("version") or "") if health_payload else ""
    if version != APP_VERSION:
        verification.issues.append(f"Backend version mismatch: {version or 'missing'}")
    verification.request(owner, "GET", "/config", "GET /config", name="backend config")
    verification.request(owner, "GET", "/auth/session", "GET /auth/session", name="authenticated session")
    verification.request(owner, "GET", "/auth/me", "GET /auth/me", name="authenticated user")

    run_key = idempotency_key("verify-bootstrap")
    run_response = verification.request(
        owner,
        "POST",
        "/reconciliation/run",
        "POST /reconciliation/run",
        payload={
            "trigger_type": "manual",
            "range_key": "30d",
            "idempotency_key": run_key,
        },
        headers={"Idempotency-Key": run_key},
        notice=True,
        name="phase17 bootstrap run",
    )
    run_payload = payload_of(verification, run_response, "phase17 bootstrap run payload")
    execution_id = find_identifier(run_payload or {}, ("execution_id", "id"))
    if not execution_id:
        verification.issues.append("Reconciliation run response did not include an execution identifier")
    if execution_id:
        verification.request(
            owner,
            "GET",
            f"/reconciliation/executions/{execution_id}",
            f"GET /reconciliation/executions/{execution_id}",
            notice=True,
            name="reconciliation execution detail",
        )

    discrepancy_response = verification.request(
        owner,
        "GET",
        "/reconciliation/discrepancies?range_key=30d&page=1&page_size=200",
        "GET /reconciliation/discrepancies",
        notice=True,
        name="reconciliation discrepancies",
    )
    discrepancy_payload = payload_of(verification, discrepancy_response, "reconciliation discrepancies payload")
    discrepancies = discrepancy_payload.get("items", []) if discrepancy_payload else []
    if isinstance(discrepancies, list) and discrepancies:
        first_item = discrepancies[0]
        if isinstance(first_item, dict):
            result_id = str(first_item.get("id") or "") or None
    if not result_id:
        verification.issues.append("No persisted reconciliation result was available for detail checks")

    phase17_endpoints = [
        "/reconciliation/summary?range_key=30d",
        "/reconciliation/trends?range_key=30d",
        "/reconciliation/settlements?range_key=30d&page=1&page_size=25",
        "/reconciliation/transactions?range_key=30d&page=1&page_size=25",
        "/reconciliation/refunds?range_key=30d&page=1&page_size=25",
        "/reconciliation/invoices?range_key=30d&page=1&page_size=25",
        "/reconciliation/fees?range_key=30d&page=1&page_size=25",
        "/reconciliation/tax?range_key=30d&page=1&page_size=25",
        "/reconciliation/discrepancies?range_key=30d&page=1&page_size=25",
        "/reconciliation/payout-analysis?range_key=30d",
        "/reconciliation/payout-explanation?range_key=30d",
        "/reconciliation/executions?page=1&page_size=25",
    ]
    if result_id:
        phase17_endpoints.extend(
            [
                f"/reconciliation/results/{result_id}",
                f"/reconciliation/results/{result_id}/evidence",
                f"/reconciliation/results/{result_id}/calculation",
                f"/reconciliation/results/{result_id}/relationships",
                f"/reconciliation/results/{result_id}/assistant-context",
            ]
        )
    else:
        verification.issues.append("Assistant-context endpoint was not checked because no result ID was available")
    for path in phase17_endpoints:
        verification.request(
            owner,
            "GET",
            path,
            f"GET {path}",
            notice=True,
            name=f"authoritative {path}",
        )
    for report_format in ("csv", "xlsx", "pdf"):
        for scope in ("summary", "discrepancies", "evidence"):
            export_path = f"/reconciliation/export?format={report_format}&scope={scope}&range_key=30d"
            verification.request(
                owner,
                "GET",
                export_path,
                f"GET {export_path}",
                accept="application/octet-stream",
                name=f"reconciliation export {report_format}/{scope}",
            )
    verification.request(
        owner,
        "GET",
        f"{FRONTEND_URL}/reconciliation",
        "GET /reconciliation",
        accept="text/html",
        layer="frontend",
        name="reconciliation page",
    )
    if result_id:
        verification.request(
            owner,
            "GET",
            f"{FRONTEND_URL}/reconciliation/{result_id}",
            f"GET /reconciliation/{result_id}",
            accept="text/html",
            layer="frontend",
            name="reconciliation detail page",
        )

    if result_id:
        review_key = idempotency_key("verify-review")
        verification.request(
            owner,
            "POST",
            f"/reconciliation/results/{result_id}/review",
            f"POST /reconciliation/results/{result_id}/review",
            payload={
                "review_status": "in_review",
                "note": "Phase 17 verification review.",
                "actor_label": "phase17-verification",
            },
            headers={"Idempotency-Key": review_key},
            notice=True,
            name="reconciliation review write",
        )
        note_key = idempotency_key("verify-note")
        verification.request(
            owner,
            "POST",
            f"/reconciliation/results/{result_id}/notes",
            f"POST /reconciliation/results/{result_id}/notes",
            payload={"note": "Phase 17 verification note.", "actor_label": "phase17-verification"},
            headers={"Idempotency-Key": note_key},
            notice=True,
            name="reconciliation note write",
        )

    source_ids: dict[str, str | None] = {}
    source_specs = [
        ("transaction_id", "/transactions/explorer?range=30d&page=1&page_size=1", ("payment_id", "id")),
        ("settlement_id", "/settlements/explorer?range=30d&page=1&page_size=1", ("payout_id", "settlement_id", "id")),
        ("invoice_id", "/invoices/explorer?range=30d&page=1&page_size=1", ("invoice_id", "id")),
        ("refund_id", "/refunds/explorer?range=30d&page=1&page_size=1", ("refund_id", "id")),
        ("report_id", "/reports/history?page=1&page_size=1", ("report_id", "id")),
    ]
    source_specs.extend(
        [
            ("alert_id", "/alerts?page=1&page_size=1", ("id", "alert_id")),
            ("tax_record_id", "/tax/intelligence/explorer?range=30d&page=1&page_size=1", ("id", "record_id")),
        ]
    )
    for key, path, identifiers in source_specs:
        response = verification.request(owner, "GET", path, f"GET {path}", name=f"source id {key}")
        payload = payload_of(verification, response, f"source id payload {key}")
        source_ids[key] = find_identifier(payload or {}, identifiers) if payload else None
        if not source_ids[key]:
            verification.issues.append(f"No {key} was available for preserved URL checks")

    financial_urls = build_financial_urls(source_ids, verification)
    if len(financial_urls) != 51:
        verification.issues.append(f"Financial URL count was {len(financial_urls)} instead of 51")
    for entry in financial_urls:
        verification.request(
            owner,
            "GET",
            f"{FRONTEND_URL}{entry['path']}",
            f"GET {entry['path']}",
            accept="text/html",
            layer="frontend",
            role="owner",
            name=f"preserved {entry['group']} {entry['path']}",
        )
    for path in ADDITIONAL_PRESERVED_API_URLS:
        verification.request(owner, "GET", path, f"GET {path}", name=f"preserved API {path}")
    dynamic_preserved_paths = []
    if source_ids.get("report_id"):
        report_id = source_ids["report_id"]
        dynamic_preserved_paths.extend(
            [
                f"/reports/{report_id}",
                f"/reports/{report_id}/snapshot",
                f"/reports/{report_id}/evidence",
                f"/reports/{report_id}/audit",
                f"/reports/{report_id}/assistant-context",
            ]
        )
    if source_ids.get("alert_id"):
        alert_id = source_ids["alert_id"]
        dynamic_preserved_paths.extend(
            [f"/alerts/{alert_id}", f"/alerts/{alert_id}/evidence", f"/alerts/{alert_id}/timeline"]
        )
    if source_ids.get("tax_record_id"):
        tax_record_id = source_ids["tax_record_id"]
        dynamic_preserved_paths.extend(
            [
                f"/tax/intelligence/records/{tax_record_id}/detail",
                f"/tax/intelligence/records/{tax_record_id}/evidence",
                f"/tax/intelligence/records/{tax_record_id}/timeline",
            ]
        )
    for path in dynamic_preserved_paths:
        verification.request(owner, "GET", path, f"GET {path}", name=f"preserved API {path}")

    security: dict[str, Any] = {}
    from phase17_common import Client as HttpClient

    public = HttpClient("verify-phase17-unauthenticated", quiet=True)
    for path in ("/reconciliation/summary?range_key=30d", "/reconciliation/discrepancies?range_key=30d", "/reconciliation/executions"):
        response = verification.request(
            public,
            "GET",
            path,
            f"GET {path}",
            expected=(401,),
            role="unauthenticated",
            name=f"unauthenticated denial {path}",
        )
        security[f"unauthenticated_{path}"] = {
            "status": response.status if response else 0,
            "error_code": error_code(response) if response else None,
        }

    viewer_expected = (403,)
    viewer_key = idempotency_key("verify-viewer-run")
    viewer_run = verification.request(
        viewer,
        "POST",
        "/reconciliation/run",
        "POST /reconciliation/run",
        payload={"trigger_type": "manual", "range_key": "today", "idempotency_key": viewer_key},
        headers={"Idempotency-Key": viewer_key},
        expected=viewer_expected,
        role="viewer",
        name="viewer run denial",
    )
    security["viewer_run_denial"] = {
        "status": viewer_run.status if viewer_run else 0,
        "error_code": error_code(viewer_run) if viewer_run else None,
    }
    viewer_export = verification.request(
        viewer,
        "GET",
        "/reconciliation/export?format=csv&scope=summary&range_key=30d",
        "GET /reconciliation/export?format=csv&scope=summary",
        expected=viewer_expected,
        accept="application/octet-stream",
        role="viewer",
        name="viewer export denial",
    )
    security["viewer_export_denial"] = {
        "status": viewer_export.status if viewer_export else 0,
        "error_code": error_code(viewer_export) if viewer_export else None,
    }
    if result_id:
        viewer_review_key = idempotency_key("verify-viewer-review")
        viewer_review = verification.request(
            viewer,
            "POST",
            f"/reconciliation/results/{result_id}/review",
            f"POST /reconciliation/results/{result_id}/review",
            payload={"review_status": "in_review", "actor_label": "phase17-verification"},
            headers={"Idempotency-Key": viewer_review_key},
            expected=viewer_expected,
            role="viewer",
            name="viewer review denial",
        )
        security["viewer_review_denial"] = {
            "status": viewer_review.status if viewer_review else 0,
            "error_code": error_code(viewer_review) if viewer_review else None,
        }
    analyst_key = idempotency_key("verify-analyst-run")
    verification.request(
        analyst,
        "POST",
        "/reconciliation/run",
        "POST /reconciliation/run",
        payload={"trigger_type": "manual", "range_key": "today", "idempotency_key": analyst_key},
        headers={"Idempotency-Key": analyst_key},
        role="analyst",
        name="analyst run allowed",
    )

    baseline = payload_of(
        verification,
        verification.request(owner, "GET", "/reconciliation/summary?range_key=30d", "GET /reconciliation/summary", name="tenant baseline summary"),
        "tenant baseline summary payload",
    )
    forged = payload_of(
        verification,
        verification.request(
            owner,
            "GET",
            "/reconciliation/summary?range_key=30d",
            "GET /reconciliation/summary",
            headers={"X-Merchant-ID": "merchant_harbor_foods", "X-Tenant-ID": "harbor-foods"},
            name="tenant forged summary",
        ),
        "tenant forged summary payload",
    )
    baseline_kpis = baseline.get("kpis") if baseline else None
    forged_kpis = forged.get("kpis") if forged else None
    security["tenant_forgery_summary_equal"] = baseline_kpis == forged_kpis
    if baseline_kpis != forged_kpis:
        verification.issues.append("Merchant forgery changed reconciliation summary KPIs")
    if result_id:
        foreign_result = verification.request(
            foreign,
            "GET",
            f"/reconciliation/results/{result_id}",
            f"GET /reconciliation/results/{result_id}",
            expected=(403, 404),
            role="foreign-owner",
            name="cross-tenant result denial",
        )
        security["cross_tenant_result_denied"] = bool(foreign_result and foreign_result.status in (403, 404))
        if not security["cross_tenant_result_denied"]:
            verification.issues.append("Foreign merchant could read another merchant's reconciliation result")

    simulation = payload_of(
        verification,
        verification.request(owner, "GET", "/simulation/status", "GET /simulation/status", name="simulation final status"),
        "simulation final status payload",
    )
    security["simulator_stopped"] = bool(simulation and simulation.get("status") == "stopped")
    if not security["simulator_stopped"]:
        verification.issues.append("Simulator was not stopped at verification completion")

    manifest = {
        "manifest_version": "phase17-reconciliation-verification-v1",
        "generated_at": utc_now(),
        "credential_source": "storage/local/phase16_demo_credentials.json",
        "application_version": version,
        "expected_application_version": APP_VERSION,
        "calculation_version": CALCULATION_VERSION,
        "matching_rule_version": MATCHING_RULE_VERSION,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "merchant_context": merchant_id,
        "verification_summary": verification.summary(),
        "phase17_endpoints": phase17_endpoints,
        "phase17_endpoint_count": len(phase17_endpoints),
        "export_combinations": 9,
        "financial_url_count": len(financial_urls),
        "financial_url_groups": {group: sum(1 for item in financial_urls if item["group"] == group) for group in FINANCIAL_URL_GROUPS},
        "security_checks": security,
        "notice_checks": verification.notice_checks,
        "issues": verification.issues,
        "checks": verification.checks,
    }
    write_manifest_direct(manifest)
    print(f"PHASE 17 VERIFICATION: {manifest['verification_summary']['verdict']}")
    print(f"checks={manifest['verification_summary']['total_checks']} failures={manifest['verification_summary']['failed_checks']} financial_urls={len(financial_urls)}")
    return 0 if not verification.issues else 1


def write_manifest(verification: Verification, security: dict[str, Any], version: str | None, merchant_id: str, urls: list[dict[str, str]]) -> None:
    manifest = {
        "manifest_version": "phase17-reconciliation-verification-v1",
        "generated_at": utc_now(),
        "credential_source": "storage/local/phase16_demo_credentials.json",
        "application_version": version,
        "verification_summary": verification.summary(),
        "financial_url_count": len(urls),
        "security_checks": security,
        "issues": verification.issues,
        "checks": verification.checks,
    }
    write_manifest_direct(manifest)


def write_manifest_direct(manifest: dict[str, Any]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
