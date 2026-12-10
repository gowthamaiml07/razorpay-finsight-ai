from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_URL = "http://localhost:8010"
FRONTEND_URL = "http://localhost:3000"
API_URL = f"{BACKEND_URL}/api/v1"
CREDENTIALS_PATH = ROOT / "storage" / "local" / "phase16_demo_credentials.json"
DEFAULT_MERCHANT_SLUG = "finsight-demo-merchant"
FOREIGN_MERCHANT_SLUG = "harbor-foods"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and "
    "do not represent confirmed financial loss, fraud, official filings or real financial corrections."
)
APP_VERSION = "1.0.0-phase17"
CALCULATION_VERSION = "phase17-reconciliation-v1"
MATCHING_RULE_VERSION = "phase17-matching-v1"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class ApiFailure(RuntimeError):
    pass


@dataclass
class ResponseData:
    status: int
    body: bytes
    headers: dict[str, str]
    elapsed_ms: float
    url: str
    method: str


def idempotency_key(prefix: str) -> str:
    return f"phase17-{prefix}-{uuid.uuid4().hex}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Client:
    def __init__(self, label: str, *, quiet: bool = False) -> None:
        self.label = label
        self.quiet = quiet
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
        accept: str = "application/json",
        quiet: bool | None = None,
    ) -> ResponseData:
        url = path if path.startswith("http") else f"{API_URL}{path}"
        origin = FRONTEND_URL if url.startswith(FRONTEND_URL) else BACKEND_URL
        request_headers = {
            "Accept": accept,
            "Origin": origin,
            "X-Requested-With": "Phase17Verifier",
            "User-Agent": "finsight-phase17-verifier",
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
        started = datetime.now(timezone.utc)
        try:
            response = self.opener.open(request, timeout=180)
        except urllib.error.HTTPError as exc:
            response = exc
        except urllib.error.URLError as exc:
            raise ApiFailure(f"{self.label} {method} {path} could not reach the service") from exc
        status = int(getattr(response, "status", None) or response.code)
        body = b""
        if not stream or status not in expected:
            try:
                body = response.read(4_000_000)
            except (OSError, TimeoutError):
                body = b""
        response_headers = {str(key).lower(): str(value) for key, value in response.headers.items()}
        elapsed_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000
        response.close()
        if body and status == 200:
            try:
                parsed = json.loads(body.decode("utf-8"))
                rotated = parsed.get("csrf_token") if isinstance(parsed, dict) else None
                if isinstance(rotated, str) and rotated:
                    self.csrf_token = rotated
            except (UnicodeDecodeError, ValueError):
                pass
        should_log = self.quiet if quiet is None else quiet
        if not should_log:
            outcome = "PASS" if status in expected else "FAIL"
            print(f"{outcome} {self.label} {method.upper()} {path} -> {status}")
        if status not in expected:
            code = None
            try:
                parsed = json.loads(body.decode("utf-8")) if body else None
                if isinstance(parsed, dict):
                    code = parsed.get("error")
            except (UnicodeDecodeError, ValueError):
                code = None
            suffix = f" ({code})" if isinstance(code, str) and code else ""
            raise ApiFailure(
                f"{self.label} {method.upper()} {path} returned {status}{suffix}; expected {list(expected)}"
            )
        return ResponseData(
            status=status,
            body=body,
            headers=response_headers,
            elapsed_ms=round(elapsed_ms, 2),
            url=url,
            method=method.upper(),
        )

    def open_stream(self, path: str, headers: dict[str, str] | None = None):
        url = path if path.startswith("http") else f"{API_URL}{path}"
        request_headers = {
            "Accept": "text/event-stream",
            "Cache-Control": "no-cache",
            "Origin": BACKEND_URL,
            "User-Agent": "finsight-phase17-verifier",
        }
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(url, headers=request_headers, method="GET")
        try:
            return self.opener.open(request, timeout=3)
        except urllib.error.HTTPError as exc:
            raise ApiFailure(f"{self.label} SSE {path} returned {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ApiFailure(f"{self.label} SSE {path} could not reach the backend") from exc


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


def login(label: str, role: str, slug: str = DEFAULT_MERCHANT_SLUG, *, quiet: bool = False) -> Client:
    credentials = load_credentials()
    key = f"{slug}|{role}"
    if key not in credentials:
        raise ApiFailure(f"No local demo credential is provisioned for role {role}.")
    email = f"{role}.demo@{slug}.finsight.local"
    client = Client(label, quiet=quiet)
    csrf_response = client.request("GET", "/auth/csrf", purpose="CSRF bootstrap")
    csrf_payload = json_body(csrf_response)
    token = csrf_payload.get("csrf_token")
    if not isinstance(token, str) or not token:
        raise ApiFailure("CSRF bootstrap returned an invalid token.")
    client.csrf_token = token
    login_response = client.request(
        "POST",
        "/auth/login",
        payload={"email": email, "password": credentials[key]},
        purpose="real credential login",
    )
    login_payload = json_body(login_response)
    client.csrf_token = str(login_payload.get("csrf_token") or "")
    session_response = client.request("GET", "/auth/session", purpose="authenticated session")
    session_payload = json_body(session_response)
    client.csrf_token = str(session_payload.get("csrf_token") or "")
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
        raise ApiFailure(f"No identifier was available for {label}.")
    return urllib.parse.quote(identifier, safe="")


def error_code(response: ResponseData) -> str | None:
    if not response.body:
        return None
    try:
        payload = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    return payload.get("error") if isinstance(payload, dict) else None
