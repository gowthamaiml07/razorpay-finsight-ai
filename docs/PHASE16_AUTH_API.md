# Phase 16 authentication API

> Scope: first-party session authentication, role-based authorization, merchant-scoped team/security administration and deny-by-default API access for the local prototype.

## Version and persistence

- `APP_VERSION` is `1.0.0-phase16`; backend health reports `status=ok` and `version=1.0.0-phase16`.
- Alembic current is `a16b1c2d3e4f (head)`, down revision `f15a1b2c3d4e`.
- The migration adds `auth_sessions`, `password_reset_tokens`, `invitations` and `security_events`. It is additive and does not reset or drop the development database.
- Passwords are hashed with Argon2 via `argon2-cffi`. No plaintext password is stored, logged, printed, or written to verification artifacts.

## Endpoint families

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/login` | public + CSRF + origin | Real credential login; sets first-party cookies and returns session context. |
| `GET` | `/api/v1/auth/csrf` | public | Issues a CSRF token and cookie for the initial unsafe request. |
| `GET` | `/api/v1/auth/session` | authenticated | Resolves the cookie session, rotates CSRF and returns permissions. |
| `GET` | `/api/v1/auth/me` | authenticated | Returns identity, active merchant, role, permissions and memberships. |
| `POST` | `/api/v1/auth/logout` | authenticated + CSRF + origin | Revokes the current session and clears cookies. |
| `POST` | `/api/v1/auth/switch-merchant` | authenticated + CSRF + origin | Moves the session only to an active membership already owned by the user. |
| `POST` | `/api/v1/auth/forgot-password` | public + CSRF + origin | Creates a one-time reset token; development-only delivery. |
| `POST` | `/api/v1/auth/reset-password` | public + CSRF + origin | Consumes an unexpired token, replaces the password hash and revokes sessions. |
| `POST` | `/api/v1/auth/accept-invitation` | public + CSRF + origin | Accepts a development-only invitation and creates a merchant-scoped user. |
| `GET` | `/api/v1/team` | `team:read` | Lists active and inactive memberships for the session merchant. |
| `POST` | `/api/v1/team/invite` | `team:manage` | Creates a scoped invitation and security audit event. |
| `PATCH` | `/api/v1/team/{user_id}/role` | `team:manage` | Changes a scoped member role with last-owner protection. |
| `POST` | `/api/v1/team/{user_id}/activate` | `team:manage` | Reactivates a scoped member. |
| `POST` | `/api/v1/team/{user_id}/deactivate` | `team:manage` | Deactivates a scoped member and revokes their sessions. |
| `DELETE` | `/api/v1/team/{user_id}` | `team:manage` | Removes a scoped member with last-owner protection. |
| `GET` | `/api/v1/security/events` | `security:read` | Returns paginated merchant-scoped security activity. |
| `GET` | `/api/v1/security/activity` | `security:read` | Alias of the security event activity view. |
| `GET` | `/api/v1/security/sessions` | `security:read` | Lists active and revoked sessions for the merchant. |
| `POST` | `/api/v1/security/sessions/current/revoke` | `security:read` | Revokes the current session with CSRF and clears cookies. |
| `POST` | `/api/v1/security/sessions/revoke-all` | `security:read` | Revokes all sessions for the current user in the merchant. |

## Access rules

The global `/api/v1` router installs `enforce_request_access` as a router-level dependency. A request is classified before the endpoint body is processed:

1. `OPTIONS` is allowed without authentication so CORS preflight works.
2. The public allowlist contains only `/auth/login`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/accept-invitation`, `/auth/csrf`, `/api/v1/health`, `/api/v1/config`, `/api/v1/settings-check`, `/health`, `/docs`, `/redoc` and `/openapi.json`.
3. All other `/auth/*` routes require a valid session but no additional permission.
4. Every other route requires a session plus the path/method permission from `app.core.permissions.required_permission`.
5. Unsafe methods require a matching `Origin` or `Referer` host and a valid CSRF header.

Failures use the existing envelope `{error,message,details}` raised through `app.core.errors.APIError`:

- `401 authentication_required`: missing, expired, idle, revoked or invalid session.
- `403 origin_mismatch`: unsafe request host did not match the API host.
- `403 csrf_invalid`: missing or mismatched CSRF cookie/header.
- `403 permission_denied`: role did not include the required permission.
- `401 invalid_credentials`: unknown user or wrong password.
- `429 account_temporarily_locked`: repeated failed sign-in attempts for one email.
- `429 rate_limited`: bounded per-client/per-path limiter on authentication endpoints.

## CSRF contract

Unsafe requests require all three of the following:

- the `finsight_csrf` cookie;
- an `X-CSRF-Token` header whose SHA-256 hash matches the active session's stored CSRF hash;
- an `Origin` or `Referer` whose hostname equals the request hostname.

`GET /api/v1/auth/csrf` bootstraps the cookie/header pair before login. `GET /api/v1/auth/session` rotates the CSRF value and returns the new value once in JSON. EventSource requests are `GET`s and use cookies only; tokens never appear in URLs or SSE query strings.

## Development-only delivery

`forgot-password` and `team/invite` create high-entropy opaque tokens whose SHA-256 hashes are persisted. The raw token is returned only when the environment is not `production` and `AUTH_DEV_DELIVERY_ENABLED` is true. In production configuration the response omits the raw token. No email, SMS, webhook or external notification is sent by this prototype.

## Verification evidence

`scripts/verify_phase16_auth.py` performs real logins from the local credentials file and writes `data/manifests/phase16_auth_verification.json`. The latest executed run recorded `126` URL checks, `126` passed, `0` failed, plus four passing security checks: unauthenticated `401`, viewer/analyst `403`, forged merchant identifier ignored, and simulator stopped.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
