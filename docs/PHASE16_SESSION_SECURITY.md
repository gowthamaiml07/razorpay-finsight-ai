# Phase 16 session security

> Scope: opaque first-party sessions, CSRF, origin checks, bounded authentication abuse controls and revocation semantics.

## Cookies and storage

| Cookie | HTTPOnly | SameSite | Path | Secure | Purpose |
| --- | --- | --- | --- | --- | --- |
| `finsight_session` | Yes | `Lax` | `/` | Only when `AUTH_COOKIE_SECURE` is true | Opaque session token. |
| `finsight_csrf` | No | `Lax` | `/` | Only when `AUTH_COOKIE_SECURE` is true | Readable CSRF token for unsafe requests. |

Only the SHA-256 hash of the opaque session token is stored in `auth_sessions.session_token_hash`; the same applies to CSRF, reset and invitation tokens. Tokens are never placed in `localStorage`, URLs, SSE query strings, logs, screenshots or manifests.

## Lifecycle

1. `POST /auth/login` validates email and Argon2 password hash, then creates a session with absolute expiry and `last_seen_at`.
2. `resolve_session` rejects missing, revoked, expired or idle sessions. Idle timeout is controlled by `AUTH_IDLE_TIMEOUT_MINUTES` and absolute TTL by `AUTH_SESSION_TTL_MINUTES`.
3. Every authenticated request touches `last_seen_at`, activates a request-scoped merchant context and resets it after the request.
4. `GET /auth/session` rotates the CSRF token and returns it once; `GET /auth/csrf` may bootstrap or refresh the token.
5. `POST /auth/logout`, current-session revoke, deactivate/remove member, password reset and revoke-all mark sessions revoked and stop further access.
6. `POST /auth/switch-merchant` rebinds the same session only to another active membership for the same email, rotates CSRF and records a security event.

Default local settings are `AUTH_COOKIE_SECURE=false`, `AUTH_SESSION_TTL_MINUTES=720`, `AUTH_IDLE_TIMEOUT_MINUTES=30`, `AUTH_DEV_DELIVERY_ENABLED=true` and `AUTH_RATE_LIMIT_PER_MINUTE=30`. Production configuration is not hardened beyond this prototype; these settings are not a substitute for production identity infrastructure.

## CSRF and origin enforcement

Unsafe methods are `POST`, `PUT`, `PATCH` and `DELETE`. The dependency requires:

- `X-CSRF-Token` to equal the readable `finsight_csrf` cookie for public unsafe routes;
- `X-CSRF-Token` to hash-match the active session's `csrf_token_hash` for protected unsafe routes;
- an `Origin` or `Referer` header whose hostname matches the API request hostname.

Mismatches return the standard `{error,message,details}` envelope with `csrf_invalid` or `origin_mismatch` and status `403`. `EventSource` uses cookie-only `GET`s; the browser client clears local event caches on logout and merchant switch.

## Abuse controls

- Login failure count is bounded to a 15-minute window per email; five failures produce `429 account_temporarily_locked` and a `login_locked` security event.
- A bounded in-memory middleware limits authentication POST routes per client host and path to `AUTH_RATE_LIMIT_PER_MINUTE`.
- Security headers are applied to every HTTP response: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and a restrictive `Content-Security-Policy`. Auth paths add `Cache-Control: no-store`; HSTS is emitted only when secure cookies are enabled.

## Verification evidence

`data/manifests/phase16_auth_verification.json` records unauthenticated `401` for session, dashboard, SSE status and SSE stream; viewer/analyst `403` for restricted mutations and reads; an authenticated SSE stream returning `200` with no token in the URL; tenant forgery ignored; and `simulator_stopped=true`. Backend Pytest recorded `230 passed`.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
