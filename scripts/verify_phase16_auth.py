from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_URL = "http://localhost:8010"
API_URL = f"{BACKEND_URL}/api/v1"
CREDENTIALS_PATH = ROOT / "storage" / "local" / "phase16_demo_credentials.json"
MANIFEST_PATH = ROOT / "data" / "manifests" / "phase16_auth_verification.json"
DEFAULT_MERCHANT_SLUG = "finsight-demo-merchant"
FOREIGN_MERCHANT_SLUG = "harbor-foods"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

CHECKS: list[dict[str, Any]] = []
SECURITY_CHECKS: dict[str, Any] = {}
FATAL_ERROR: str | None = None


@dataclass
class ResponseData:
    record: dict[str, Any]
    body: bytes


class ApiFailure(RuntimeError):
    pass


class Client:
    def __init__(self, label: str) -> None:
        self.label = label
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf_token: str | None = None
        self.session: dict[str, Any] = {}

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        expected: tuple[int, ...] = (200,),
        purpose: str = "",
        stream: bool = False,
    ) -> ResponseData:
        url = path if path.startswith("http") else f"{API_URL}{path}"
        request_headers = {
            "Accept": "application/json",
            "Origin": BACKEND_URL,
            "X-Requested-With": "Phase16Verifier",
            "User-Agent": "finsight-phase16-verifier",
        }
        if headers:
            request_headers.update(headers)
        if method.upper() in UNSAFE_METHODS and self.csrf_token:
            request_headers["X-CSRF-Token"] = self.csrf_token
        data = None
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=request_headers, method=method.upper())
        try:
            response = self.opener.open(request, timeout=45)
        except urllib.error.HTTPError as exc:
            response = exc
        except urllib.error.URLError as exc:
            raise ApiFailure(f"{self.label} {method} {path} could not reach the backend") from exc

        status = int(getattr(response, "status", None) or response.code)
        body = b""
        try:
            if stream:
                if status in expected:
                    response.read(128)
            else:
                body = response.read(2_000_000)
        finally:
            response.close()

        error_code = None
        if status >= 400 and body:
            try:
                parsed_error = json.loads(body.decode("utf-8"))
                if isinstance(parsed_error, dict):
                    error_code = parsed_error.get("error")
            except (UnicodeDecodeError, ValueError):
                error_code = None

        passed = status in expected
        record = {
            "role": self.label,
            "method": method.upper(),
            "url": path,
            "purpose": purpose,
            "status": status,
            "expected_statuses": list(expected),
            "passed": passed,
            "error_code": error_code,
            "response_bytes": len(body),
        }
        CHECKS.append(record)
        outcome = "PASS" if passed else "FAIL"
        print(f"{outcome} {self.label} {method.upper()} {path} -> {status}")
        return ResponseData(record=record, body=body)


def load_credentials() -> dict[str, str]:
    if not CREDENTIALS_PATH.exists():
        raise ApiFailure("Local Phase 16 credentials file is missing.")
    try:
        raw = json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ApiFailure("Local Phase 16 credentials file is unreadable.") from exc
    if not isinstance(raw, dict):
        raise ApiFailure("Local Phase 16 credentials file has an invalid shape.")
    return {str(key): str(value) for key, value in raw.items() if isinstance(value, str)}


def login(label: str, role: str, slug: str = DEFAULT_MERCHANT_SLUG) -> Client:
    credentials = load_credentials()
    key = f"{slug}|{role}"
    if key not in credentials:
        raise ApiFailure(f"No local demo credential is provisioned for role {role}.")
    email = f"{role}.demo@{slug}.finsight.local"
    client = Client(label)
    csrf_response = client.request("GET", "/auth/csrf", purpose="CSRF bootstrap")
    csrf_payload = json.loads(csrf_response.body.decode("utf-8"))
    client.csrf_token = csrf_payload["csrf_token"]
    login_response = client.request(
        "POST",
        "/auth/login",
        payload={"email": email, "password": credentials[key]},
        purpose="real credential login",
    )
    login_payload = json.loads(login_response.body.decode("utf-8"))
    client.csrf_token = login_payload["csrf_token"]
    client.session = login_payload
    session_response = client.request("GET", "/auth/session", purpose="authenticated session")
    session_payload = json.loads(session_response.body.decode("utf-8"))
    client.csrf_token = session_payload["csrf_token"]
    client.session = session_payload
    if session_payload.get("role") != role:
        raise ApiFailure(f"Unexpected role returned for {role} login.")
    return client


def json_body(response: ResponseData) -> dict[str, Any]:
    try:
        payload = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ApiFailure("An authoritative endpoint returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise ApiFailure("An authoritative endpoint returned an unexpected JSON shape.")
    return payload


def find_identifier(payload: Any, keys: tuple[str, ...]) -> str | None:
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, str) and value:
                return value
        for value in payload.values():
            found = find_identifier(value, keys)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = find_identifier(item, keys)
            if found:
                return found
    return None


def require_identifier(payload: Any, keys: tuple[str, ...], label: str) -> str:
    identifier = find_identifier(payload, keys)
    if not identifier:
        raise ApiFailure(f"No identifier was available for {label} detail checks.")
    return urllib.parse.quote(identifier, safe="")


def exercise_owner_urls(client: Client) -> dict[str, Any]:
    client.request("GET", "/health", purpose="backend health", expected=(200,))
    client.request("GET", "/config", purpose="public config")
    client.request("GET", "/auth/me", purpose="identity and memberships")
    client.request("GET", "/team", purpose="team membership list")
    client.request("GET", "/security/events", purpose="security event activity")
    client.request("GET", "/security/activity", purpose="security activity alias")
    client.request("GET", "/security/sessions", purpose="security session inventory")

    client.request("GET", "/settings-check", purpose="public settings check")
    client.request("GET", "/settings", purpose="settings aggregate view")
    client.request("GET", "/settings/general", purpose="settings general view")
    client.request("GET", "/settings/activity", purpose="configuration activity view")
    client.request("GET", "/settings/data-summary", purpose="data summary view")
    client.request("GET", "/settings/diagnostics", purpose="diagnostics view")
    client.request("GET", "/settings/system-health", purpose="system health view")
    client.request("GET", "/settings/export", purpose="safe settings export")
    client.request("GET", "/settings/model-management", purpose="model management view")

    client.request("GET", "/simulation/status", purpose="simulation state")
    client.request("GET", "/simulation/config", purpose="simulation configuration")
    client.request("GET", "/simulation/scenarios", purpose="bounded scenario definitions")
    client.request("GET", "/simulation/sessions", purpose="simulation session history")
    client.request("GET", "/simulation/events", purpose="simulation event history")
    client.request("GET", "/simulation/runs", purpose="simulation run history")
    client.request("GET", "/simulation/metrics", purpose="simulation metrics")
    client.request("GET", "/simulation/live-monitor", purpose="simulation live monitor")

    client.request("GET", "/merchant", purpose="authoritative merchant context")
    client.request("GET", "/metrics", purpose="financial metrics")
    client.request("GET", "/dashboard/overview?range=30d", purpose="authoritative dashboard overview")
    client.request("GET", "/dashboard/summary?range=30d", purpose="dashboard summary")
    client.request("GET", "/dashboard/activity?range=30d", purpose="dashboard activity")
    client.request("GET", "/events/status", purpose="SSE status")
    client.request("GET", "/events/metrics", purpose="SSE metrics")
    recent = client.request("GET", "/events/recent?limit=5", purpose="recent tenant-scoped events")
    client.request("GET", "/events/stream?cursor=0", purpose="authenticated SSE cookie stream", stream=True)

    transaction_explorer = json_body(
        client.request(
            "GET",
            "/transactions/explorer?range=30d&page=1&page_size=1",
            purpose="transaction explorer",
        )
    )
    transaction_id = require_identifier(transaction_explorer, ("payment_id", "id"), "transaction")
    client.request("GET", "/transactions/summary?range=30d", purpose="transaction KPIs")
    client.request("GET", "/transactions/trends?range=30d", purpose="transaction trend")
    client.request("GET", "/transactions/payment-methods?range=30d", purpose="payment method analytics")
    client.request("GET", "/transactions/failures?range=30d", purpose="payment failure analytics")
    client.request("GET", "/transactions/export?range=30d", purpose="scoped transaction export")
    client.request("GET", f"/transactions/{transaction_id}/detail", purpose="transaction detail")
    client.request("GET", f"/transactions/{transaction_id}/timeline", purpose="transaction timeline")
    client.request("GET", f"/transactions/{transaction_id}/evidence", purpose="transaction evidence")

    settlement_explorer = json_body(
        client.request(
            "GET",
            "/settlements/explorer?range=30d&page=1&page_size=1",
            purpose="settlement explorer",
        )
    )
    settlement_id = require_identifier(settlement_explorer, ("id", "settlement_id"), "settlement")
    client.request("GET", "/settlements/summary?range=30d", purpose="settlement KPIs")
    client.request("GET", "/settlements/trends?range=30d", purpose="settlement trend")
    client.request("GET", "/settlements/export?range=30d", purpose="scoped settlement export")
    client.request("GET", f"/settlements/{settlement_id}/detail", purpose="payout detail")
    client.request("GET", f"/settlements/{settlement_id}/breakdown", purpose="payout breakdown")
    client.request("GET", f"/settlements/{settlement_id}/items", purpose="settlement items")
    client.request("GET", f"/settlements/{settlement_id}/timeline", purpose="settlement timeline")
    client.request("GET", f"/settlements/{settlement_id}/evidence", purpose="settlement evidence")

    invoice_explorer = json_body(
        client.request(
            "GET",
            "/invoices/explorer?range=30d&page=1&page_size=1",
            purpose="invoice explorer",
        )
    )
    invoice_id = require_identifier(invoice_explorer, ("id", "invoice_id"), "invoice")
    client.request("GET", "/invoices/summary?range=30d", purpose="invoice KPIs")
    client.request("GET", "/invoices/aging?range=30d", purpose="receivables aging")
    client.request("GET", "/invoices/customers?range=30d", purpose="invoice customers")
    client.request("GET", "/invoices/export?range=30d", purpose="scoped invoice export")
    client.request("GET", f"/invoices/{invoice_id}/detail", purpose="invoice detail")
    client.request("GET", f"/invoices/{invoice_id}/line-items", purpose="invoice line items")
    client.request("GET", f"/invoices/{invoice_id}/payments", purpose="invoice payments")

    refund_explorer = json_body(
        client.request(
            "GET",
            "/refunds/explorer?range=30d&page=1&page_size=1",
            purpose="refund explorer",
        )
    )
    refund_id = require_identifier(refund_explorer, ("id", "refund_id"), "refund")
    client.request("GET", "/refunds/summary?range=30d", purpose="refund KPIs")
    client.request("GET", "/refunds/trends?range=30d", purpose="refund trend")
    client.request("GET", "/refunds/reasons?range=30d", purpose="refund reason analytics")
    client.request("GET", "/refunds/failures?range=30d", purpose="refund failure analytics")
    client.request("GET", "/refunds/export?range=30d", purpose="scoped refund export")
    client.request("GET", f"/refunds/{refund_id}/detail", purpose="refund detail")
    client.request("GET", f"/refunds/{refund_id}/financial-impact", purpose="refund financial impact")
    client.request("GET", f"/refunds/{refund_id}/timeline", purpose="refund timeline")

    tax_explorer = json_body(
        client.request(
            "GET",
            "/tax/intelligence/explorer?range=30d&page=1&page_size=1",
            purpose="tax explorer",
        )
    )
    tax_record_id = require_identifier(tax_explorer, ("id", "record_id", "tax_record_id"), "tax record")
    client.request("GET", "/tax/intelligence/summary?range=30d", purpose="tax KPIs")
    client.request("GET", "/tax/intelligence/trends?range=30d", purpose="tax trend")
    client.request("GET", "/tax/intelligence/gst-components?range=30d", purpose="GST component analysis")
    client.request("GET", "/tax/intelligence/reconciliation-v2?range=30d", purpose="tax reconciliation v2")
    client.request("GET", "/tax/intelligence/data-quality?range=30d", purpose="tax data quality")
    client.request("GET", "/tax/intelligence/export?range=30d", purpose="scoped tax export")
    client.request("GET", f"/tax/intelligence/records/{tax_record_id}/detail", purpose="tax record detail")
    client.request("GET", f"/tax/intelligence/records/{tax_record_id}/evidence", purpose="tax record evidence")
    client.request("GET", f"/tax/intelligence/records/{tax_record_id}/timeline", purpose="tax record timeline")

    report_history = json_body(
        client.request("GET", "/reports/history?page=1&page_size=1", purpose="report history")
    )
    report_id = require_identifier(report_history, ("id", "report_id"), "report")
    client.request("GET", "/reports/templates", purpose="report templates")
    client.request("GET", "/reports/summary", purpose="report KPIs")
    client.request("GET", "/reports/configurations", purpose="saved report configurations")
    client.request("GET", "/reports/schedules", purpose="report schedules")
    client.request("GET", f"/reports/{report_id}", purpose="generated report detail")
    client.request("GET", f"/reports/{report_id}/snapshot", purpose="immutable report snapshot")
    client.request("GET", f"/reports/{report_id}/evidence", purpose="report evidence")
    client.request("GET", f"/reports/{report_id}/audit", purpose="report audit trail")
    client.request("GET", f"/reports/{report_id}/assistant-context", purpose="assistant-ready evidence context")

    alerts = json_body(client.request("GET", "/alerts?page=1&page_size=1", purpose="alert explorer"))
    alert_id = require_identifier(alerts, ("id", "alert_id"), "alert")
    client.request("GET", "/alerts/summary", purpose="alert KPIs")
    client.request("GET", "/alerts/trends", purpose="alert trends")
    client.request("GET", "/alerts/rules", purpose="versioned alert rules")
    client.request("GET", "/alerts/notifications", purpose="alert notifications")
    client.request("GET", "/anomalies/summary", purpose="anomaly summary")
    client.request("GET", "/anomalies/model/status", purpose="anomaly model status")
    client.request("GET", "/alerts/export", purpose="scoped alert export")
    client.request("GET", f"/alerts/{alert_id}", purpose="alert detail")
    client.request("GET", f"/alerts/{alert_id}/evidence", purpose="alert financial evidence")
    client.request("GET", f"/alerts/{alert_id}/timeline", purpose="alert timeline")

    return {
        "active_merchant_id": str(client.session.get("merchant_id", "")),
        "recent_event_count": len(json_body(recent).get("items", [])),
        "transaction_id_present": bool(transaction_id),
        "settlement_id_present": bool(settlement_id),
        "invoice_id_present": bool(invoice_id),
        "refund_id_present": bool(refund_id),
        "tax_record_id_present": bool(tax_record_id),
        "report_id_present": bool(report_id),
        "alert_id_present": bool(alert_id),
    }


def verify_unauthenticated_denials() -> None:
    client = Client("unauthenticated")
    client.request("GET", "/auth/session", expected=(401,), purpose="unauthenticated session denial")
    client.request("GET", "/dashboard/overview?range=30d", expected=(401,), purpose="unauthenticated dashboard denial")
    client.request("GET", "/events/status", expected=(401,), purpose="unauthenticated SSE status denial")
    client.request(
        "GET",
        "/events/stream?cursor=0",
        expected=(401,),
        purpose="unauthenticated SSE stream denial",
        stream=True,
    )
    SECURITY_CHECKS["unauthenticated_401"] = all(
        check["passed"]
        for check in CHECKS
        if check["role"] == "unauthenticated" and check["expected_statuses"] == [401]
    )


def verify_role_restrictions() -> None:
    viewer = login("viewer", "viewer")
    viewer.request(
        "PATCH",
        "/simulation/config",
        payload={"speed": 2},
        expected=(403,),
        purpose="viewer simulation control denied",
    )
    viewer.request(
        "POST",
        "/refunds",
        payload={},
        expected=(403,),
        purpose="viewer refund initiation denied",
    )

    analyst = login("analyst", "analyst")
    analyst.request("GET", "/security/events", expected=(403,), purpose="analyst security read denied")
    analyst.request("GET", "/team", expected=(403,), purpose="analyst team read denied")
    analyst.request(
        "PATCH",
        "/settings/general",
        payload={"landing_page": "/dashboard"},
        expected=(403,),
        purpose="analyst settings write denied",
    )
    analyst.request(
        "PATCH",
        "/simulation/config",
        payload={"speed": 1},
        expected=(403,),
        purpose="analyst simulation control denied",
    )
    analyst.request(
        "POST",
        "/refunds",
        payload={},
        expected=(403,),
        purpose="analyst refund initiation denied",
    )
    SECURITY_CHECKS["role_403"] = all(
        check["passed"]
        for check in CHECKS
        if check["role"] in {"viewer", "analyst"} and check["expected_statuses"] == [403]
    )


def verify_tenant_isolation(owner: Client, active_merchant_id: str) -> None:
    foreign = login("foreign-owner", "owner", FOREIGN_MERCHANT_SLUG)
    foreign_merchant_id = str(foreign.session.get("merchant_id", ""))
    if not foreign_merchant_id or foreign_merchant_id == active_merchant_id:
        raise ApiFailure("Cross-tenant baseline was not distinct.")

    baseline = json_body(
        owner.request(
            "GET",
            "/dashboard/overview?range=30d",
            purpose="tenant isolation baseline",
        )
    )
    forged_path = "/dashboard/overview?range=30d&merchant_id=" + urllib.parse.quote(foreign_merchant_id, safe="")
    forged = json_body(
        owner.request(
            "GET",
            forged_path,
            headers={"X-Merchant-ID": foreign_merchant_id},
            purpose="forged merchant identifier ignored",
        )
    )
    baseline_recent = [item.get("id") for item in baseline.get("recent_transactions", [])]
    forged_recent = [item.get("id") for item in forged.get("recent_transactions", [])]
    dashboard_ignored = baseline.get("deductions") == forged.get("deductions") and baseline_recent == forged_recent

    recent_path = "/events/recent?limit=5&merchant_id=" + urllib.parse.quote(foreign_merchant_id, safe="")
    scoped_events = json_body(
        owner.request(
            "GET",
            recent_path,
            purpose="forged event merchant identifier ignored",
        )
    )
    events_scoped = all(
        item.get("merchant_id") == active_merchant_id for item in scoped_events.get("items", [])
    )
    SECURITY_CHECKS["tenant_forgery_ignored"] = bool(dashboard_ignored and events_scoped)


def verify_simulator_untouched(client: Client) -> None:
    status = json_body(client.request("GET", "/simulation/status", purpose="final simulator status"))
    SECURITY_CHECKS["simulator_stopped"] = str(status.get("status", "")).lower() == "stopped"


def build_manifest() -> dict[str, Any]:
    failed = [check for check in CHECKS if not check["passed"]]
    security_failed = [name for name, passed in SECURITY_CHECKS.items() if not passed]
    verdict = "passed" if not FATAL_ERROR and not failed and not security_failed else "failed"
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "backend_url": BACKEND_URL,
        "credentials_source": "storage/local/phase16_demo_credentials.json",
        "sensitive_values_written": False,
        "summary": {
            "url_checks": len(CHECKS),
            "url_checks_passed": len(CHECKS) - len(failed),
            "url_checks_failed": len(failed),
            "security_checks": len(SECURITY_CHECKS),
            "security_checks_passed": len(SECURITY_CHECKS) - len(security_failed),
        },
        "security_checks": SECURITY_CHECKS,
        "checks": CHECKS,
        "fatal_error": FATAL_ERROR,
        "verdict": verdict,
    }


def main() -> int:
    global FATAL_ERROR
    try:
        owner = login("owner", "owner")
        owner_details = exercise_owner_urls(owner)
        verify_unauthenticated_denials()
        verify_role_restrictions()
        verify_tenant_isolation(owner, str(owner_details["active_merchant_id"]))
        verify_simulator_untouched(owner)
    except Exception as exc:
        FATAL_ERROR = str(exc)

    manifest = build_manifest()
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"Phase 16 auth verification: {manifest['verdict']}; "
        f"URL checks {manifest['summary']['url_checks_passed']}/"
        f"{manifest['summary']['url_checks']}; manifest {MANIFEST_PATH.relative_to(ROOT)}"
    )
    if manifest["verdict"] != "passed":
        for check in CHECKS:
            if not check["passed"]:
                print(f"FAILED {check['role']} {check['method']} {check['url']} -> {check['status']}")
        if FATAL_ERROR:
            print(f"FAILED setup: {FATAL_ERROR}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
