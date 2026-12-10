# Phase 16 permission enforcement

> Scope: where authorization is enforced, how tests bypass it safely, and what production-like behavior is explicitly not claimed.

## Enforcement point

`app.api.v1.router.router` is declared with `dependencies=[Depends(enforce_request_access)]`. Because the dependency is attached to the router, every included `/api/v1` route is covered unless it matches the explicit public allowlist. There is no per-route opt-out added in Phase 16 and no frontend-only security decision.

The dependency runs before endpoint execution:

- resolves the cookie session and active user/merchant;
- validates CSRF and origin for unsafe methods;
- updates `last_seen_at`;
- derives `RequestContext` permissions from the database role;
- calls `required_permission(method, path)`;
- activates tenant context only if all checks pass;
- resets tenant context in `finally`.

A failed permission check raises `APIError(403, "permission_denied", ...)` with `details.permission`; no handler body runs and no financial mutation occurs.

## Public and auth-only boundaries

Public paths are exactly the login, forgot-password, reset-password, accept-invitation, CSRF, health, config, settings-check, docs, redoc and OpenAPI routes. Public unsafe methods still require CSRF and origin matching. All other authentication routes require a valid session but no extra permission. Every other API path requires a permission; unknown paths still resolve to a deny-by-default `finance:read` or `finance:write` requirement.

## Test-only override

`backend/tests/conftest.py` installs `app.dependency_overrides[enforce_request_access] = _authenticated_owner` for legacy tests that were written before Phase 16. The `unauthenticated_client` fixture explicitly removes that override so real login, denial, CSRF and SSE tests exercise production dependency code. Overrides are restored or cleared after each test.

This override exists only in the test fixture. No runtime configuration, environment variable or API route can enable it in the running application. `setup_phase16_auth.py` provisions deterministic demo users; it does not alter authorization dependencies.

## Frontend role gating

`AuthProvider.can(permission)` controls whether settings tabs, invitation controls and simulation actions render. The shell still calls the same APIs, and API `403` responses are surfaced honestly. The E2E suite asserts both sides: the UI hides restricted controls and the API returns `403 permission_denied`.

## Verified denials

| Caller | Operation | Result |
| --- | --- | --- |
| unauthenticated | `GET /auth/session`, dashboard, SSE status/stream | `401 authentication_required` |
| viewer | `PATCH /simulation/config` | `403 permission_denied` |
| viewer | `POST /refunds` | `403 permission_denied` |
| analyst | `GET /security/events`, `GET /team` | `403 permission_denied` |
| analyst | `PATCH /settings/general`, `PATCH /simulation/config` | `403 permission_denied` |
| analyst | `POST /refunds` | `403 permission_denied` |

The manifest `data/manifests/phase16_auth_verification.json` records each call with method, URL, expected status, actual status and error code. No credentials or tokens are written to it.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
