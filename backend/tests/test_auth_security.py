from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from httpx import URL
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm import Session as OrmSession

from app.auth import sessions as session_service
from app.auth.password import hash_password
from app.core.config import settings
from app.core.enums import UserRole
from app.models.auth import AuthSession, SecurityEvent
from app.models.merchant import Merchant, User

PASSWORD = "DemoPass123!"


@pytest.fixture(autouse=True)
def _relaxed_auth_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 1000)


def _create_user(
    factory: sessionmaker[OrmSession],
    *,
    role: UserRole = UserRole.OWNER,
    merchant_id: str | None = None,
    password: str = PASSWORD,
) -> tuple[str, str]:
    email = f"auth-{role.value}-{uuid4().hex[:10]}@finsight.local"
    user_id = f"auth-user-{uuid4().hex[:12]}"
    with factory() as db:
        db.add(
            User(
                id=user_id,
                merchant_id=merchant_id or settings.demo_merchant_id,
                email=email,
                full_name=f"Auth Test {role.value.title()}",
                password_hash=hash_password(password),
                role=role.value,
                is_active=True,
            )
        )
        db.commit()
    return user_id, email


def _create_merchant(factory: sessionmaker[OrmSession]) -> str:
    merchant_id = f"merchant-auth-{uuid4().hex[:10]}"
    with factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Auth Test Merchant",
                slug=f"auth-test-{uuid4().hex[:8]}",
                merchant_code=f"AUTH-{uuid4().hex[:8]}",
                business_name="Auth Test Merchant",
                business_category="testing",
                email=f"merchant-{uuid4().hex[:8]}@finsight.local",
            )
        )
        db.commit()
    return merchant_id


def _csrf(client: TestClient) -> str:
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def _login(client: TestClient, email: str, password: str = PASSWORD, *, origin: str | None = "http://testserver"):
    token = _csrf(client)
    headers = {"X-CSRF-Token": token}
    if origin is not None:
        headers["Origin"] = origin
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        headers=headers,
    )


def _unsafe(
    client: TestClient,
    method: str,
    path: str,
    *,
    json: dict[str, object] | None = None,
    origin: str | None = "http://testserver",
    csrf: str | None = None,
):
    headers: dict[str, str] = {}
    if csrf is None:
        csrf = _csrf(client)
    if csrf:
        headers["X-CSRF-Token"] = csrf
    if origin is not None:
        headers["Origin"] = origin
    return client.request(method, path, json=json, headers=headers)


def test_public_routes_are_open_and_api_is_denied_without_session(
    unauthenticated_client: TestClient,
) -> None:
    assert unauthenticated_client.get("/health").status_code == 200
    assert unauthenticated_client.get("/api/v1/health").status_code == 200
    assert unauthenticated_client.get("/api/v1/config").status_code == 200
    assert unauthenticated_client.get("/docs").status_code == 200

    denied = unauthenticated_client.get("/api/v1/dashboard/overview")
    assert denied.status_code == 401
    assert denied.json()["error"] == "authentication_required"
    assert denied.headers["X-Content-Type-Options"] == "nosniff"
    assert "strict-origin-when-cross-origin" in denied.headers["Referrer-Policy"]


def test_wrong_password_and_opaque_session_storage(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
) -> None:
    user_id, email = _create_user(test_session_factory)
    wrong = _login(unauthenticated_client, email, "WrongPassword123!")
    assert wrong.status_code == 401
    assert wrong.json()["error"] == "invalid_credentials"

    success = _login(unauthenticated_client, email)
    assert success.status_code == 200, success.text
    payload = success.json()
    assert payload["role"] == "owner"
    assert payload["user"]["id"] == user_id
    assert payload["csrf_token"]

    with test_session_factory() as db:
        session_row = db.scalar(
            select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        )
        assert session_row is not None
        assert len(session_row.session_token_hash) == 64
        assert session_row.session_token_hash != payload["session_id"]
        assert db.scalar(
            select(func.count(AuthSession.id)).where(AuthSession.session_token_hash == payload["csrf_token"])
        ) == 0

    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 200


def test_same_origin_https_login_csrf_and_logout(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    origin = "https://finsight-test.onrender.com"
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "auth_cookie_secure", True)
    monkeypatch.setattr(settings, "backend_cors_origins", origin)
    unauthenticated_client.base_url = URL(origin)
    _, email = _create_user(test_session_factory)

    denied = _login(unauthenticated_client, email, origin="https://other.onrender.com")
    assert denied.status_code == 403
    signed_in = _login(unauthenticated_client, email, origin=origin)
    assert signed_in.status_code == 200
    session_cookie = next(
        val.lower() for val in signed_in.headers.get_list("set-cookie")
        if val.startswith(f"{session_service.SESSION_COOKIE}=")
    )
    assert "; secure" in session_cookie and "; httponly" in session_cookie
    assert "; samesite=lax" in session_cookie and "; domain=" not in session_cookie
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 200

    logout_path = "/api/v1/auth/logout"
    assert unauthenticated_client.post(logout_path, headers={"Origin": origin}).status_code == 403
    logout = _unsafe(unauthenticated_client, "POST", logout_path, origin=origin)
    assert logout.status_code == 200
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 401


def test_csrf_and_origin_are_required_for_unsafe_requests(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
) -> None:
    _, email = _create_user(test_session_factory)
    assert _login(unauthenticated_client, email).status_code == 200

    missing = unauthenticated_client.post("/api/v1/security/sessions/current/revoke")
    assert missing.status_code == 403
    assert missing.json()["error"] in {"csrf_invalid", "origin_mismatch"}

    invalid = _unsafe(unauthenticated_client, "POST", "/api/v1/security/sessions/current/revoke", csrf="mismatch")
    assert invalid.status_code == 403
    assert invalid.json()["error"] == "csrf_invalid"

    no_origin = _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/security/sessions/current/revoke",
        origin=None,
    )
    assert no_origin.status_code == 403
    assert no_origin.json()["error"] == "origin_mismatch"

    valid = _unsafe(unauthenticated_client, "POST", "/api/v1/security/sessions/current/revoke")
    assert valid.status_code == 200, valid.text


def test_merchant_id_forgery_is_denied(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, email = _create_user(test_session_factory)
    other_merchant = _create_merchant(test_session_factory)
    assert _login(unauthenticated_client, email).status_code == 200

    forged = unauthenticated_client.get(
        "/api/v1/dashboard/overview",
        params={"merchant_id": other_merchant},
        headers={"X-Merchant-ID": other_merchant},
    )
    assert forged.status_code == 200
    assert settings.demo_merchant_id in forged.text
    assert other_merchant not in forged.text

    from app.core import tenant_context

    real_get_merchant_id = tenant_context.get_merchant_id
    observed: list[str] = []

    def tracked_merchant_id() -> str:
        merchant_id = real_get_merchant_id()
        observed.append(merchant_id)
        return merchant_id

    monkeypatch.setattr(tenant_context, "get_merchant_id", tracked_merchant_id)
    exported = unauthenticated_client.get(
        "/api/v1/invoices/export",
        params={"merchant_id": other_merchant},
        headers={"X-Merchant-ID": other_merchant},
    )
    assert exported.status_code == 200, exported.text
    assert observed
    assert all(merchant_id == settings.demo_merchant_id for merchant_id in observed)

    switch = _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/auth/switch-merchant",
        json={"merchant_id": other_merchant},
    )
    assert switch.status_code == 403
    assert switch.json()["error"] == "merchant_membership_required"


def test_role_permissions_are_enforced(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
) -> None:
    _, owner_email = _create_user(test_session_factory, role=UserRole.OWNER)
    _, viewer_email = _create_user(test_session_factory, role=UserRole.VIEWER)
    _, analyst_email = _create_user(test_session_factory, role=UserRole.ANALYST)

    assert _login(unauthenticated_client, owner_email).status_code == 200
    assert unauthenticated_client.get("/api/v1/team").status_code == 200

    assert _login(unauthenticated_client, viewer_email).status_code == 200
    assert unauthenticated_client.get("/api/v1/team").status_code == 403
    assert unauthenticated_client.get("/api/v1/settings").status_code == 200
    assert _unsafe(unauthenticated_client, "POST", "/api/v1/simulation/stop").status_code == 403
    assert unauthenticated_client.get("/api/v1/reports/any-report/download").status_code == 403

    assert _login(unauthenticated_client, analyst_email).status_code == 200
    assert unauthenticated_client.get("/api/v1/alerts/summary").status_code == 200
    assert unauthenticated_client.get("/api/v1/team").status_code == 403
    assert _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/settings/export",
        json={"categories": ["general"]},
    ).status_code == 403
    assert _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/simulation/start",
        json={"speed": 1},
    ).status_code == 403


def test_password_reset_and_session_revocation(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
) -> None:
    user_id, email = _create_user(test_session_factory)
    assert _login(unauthenticated_client, email).status_code == 200

    forgot = _unsafe(unauthenticated_client, "POST", "/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200, forgot.text
    reset_token = forgot.json()["dev_delivery_token"]
    assert reset_token

    reset = _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "ChangedPass123!"},
    )
    assert reset.status_code == 200, reset.text
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 401

    assert _login(unauthenticated_client, email, "ChangedPass123!").status_code == 200
    with test_session_factory() as db:
        active = db.scalar(
            select(func.count(AuthSession.id)).where(
                AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)
            )
        )
        assert active == 1

    revoke = _unsafe(unauthenticated_client, "POST", "/api/v1/security/sessions/revoke-all")
    assert revoke.status_code == 200, revoke.text
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 401


def test_expired_and_idle_sessions_are_rejected(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
) -> None:
    user_id, _ = _create_user(test_session_factory)
    with test_session_factory() as db:
        user = db.get(User, user_id)
        assert user is not None
        expired, expired_token, _ = session_service.new_session(db, user)
        expired.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

        idle, idle_token, _ = session_service.new_session(db, user)
        idle.last_seen_at = datetime.now(timezone.utc) - timedelta(
            minutes=settings.auth_idle_timeout_minutes + 2
        )
        db.commit()

    unauthenticated_client.cookies.set(session_service.SESSION_COOKIE, expired_token)
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 401

    unauthenticated_client.cookies.set(session_service.SESSION_COOKIE, idle_token)
    assert unauthenticated_client.get("/api/v1/auth/me").status_code == 401


def test_rate_limiting_and_login_lockout(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, email = _create_user(test_session_factory)
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 2)
    for _ in range(2):
        assert _login(unauthenticated_client, email, "WrongPassword123!").status_code == 401
    limited = _login(unauthenticated_client, email)
    assert limited.status_code == 429
    assert limited.json()["error"] == "rate_limited"

    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 1000)
    _, second_email = _create_user(test_session_factory)
    for _ in range(5):
        assert _login(unauthenticated_client, second_email, "WrongPassword123!").status_code == 401
    locked = _login(unauthenticated_client, second_email)
    assert locked.status_code == 429
    assert locked.json()["error"] == "account_temporarily_locked"

    with test_session_factory() as db:
        assert db.scalar(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.user_id.is_not(None), SecurityEvent.event_type == "login_locked"
            )
        ) >= 1


def test_sse_requires_session_and_is_merchant_scoped(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[OrmSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api.v1 import events as events_endpoint

    denied = unauthenticated_client.get("/api/v1/events/stream")
    assert denied.status_code == 401

    _, email = _create_user(test_session_factory)
    assert _login(unauthenticated_client, email).status_code == 200

    captured: dict[str, str | None] = {}

    async def fake_stream(request, cursor, event_type, last_event_id, merchant_id=None):
        captured["merchant_id"] = merchant_id
        yield "retry: 1\n\n"

    monkeypatch.setattr(events_endpoint, "event_stream", fake_stream)
    response = unauthenticated_client.get(
        "/api/v1/events/stream",
        params={"merchant_id": "merchant-forged"},
        headers={"X-Merchant-ID": "merchant-forged"},
    )
    assert response.status_code == 200, response.text
    assert captured["merchant_id"] == settings.demo_merchant_id
