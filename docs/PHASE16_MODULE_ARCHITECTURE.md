# Phase 16 module architecture

> Scope: request flow, module boundaries and preservation of the Phase 05–15 backend, SSE, React Query and design-system behavior.

## Backend modules

| Layer | Files | Responsibility |
| --- | --- | --- |
| Migration | `backend/alembic/versions/a16b1c2d3e4f_phase16_auth.py` | Adds four auth tables at revision `a16b1c2d3e4f`, down revision `f15a1b2c3d4e`. |
| Models | `backend/app/models/auth.py`, `backend/app/models/__init__.py` | `AuthSession`, `PasswordResetToken`, `Invitation`, `SecurityEvent`. |
| Schemas | `backend/app/schemas/auth.py` | Strict Pydantic v2 request and response models; `extra="forbid"` on input models. |
| Configuration | `backend/app/core/config.py`, `backend/.env.example` | Cookie, TTL, idle, dev-delivery and rate-limit settings; no secret values in code. |
| Permissions | `backend/app/core/permissions.py` | Permission enum, role matrix, public allowlist and path/method resolver. |
| Context | `backend/app/core/auth_context.py` | Immutable `RequestContext` plus `tenant_context` activation/reset. |
| Auth services | `backend/app/auth/password.py`, `sessions.py`, `security_events.py`, `dependencies.py` | Argon2 hashing, opaque token hashing, session lifecycle, CSRF, origin checks and audit recording. |
| APIs | `backend/app/auth/router.py`, `backend/app/api/v1/router.py` | Auth, team and security routes plus the global deny-by-default router dependency. |
| Middleware | `backend/app/main.py` | Security headers and bounded authentication rate limiting. |
| Provisioning | `scripts/setup_phase16_auth.py` | Idempotent, non-destructive demo users for every merchant; passwords read from env vars or generated locally. |
| Verification | `scripts/verify_phase16_auth.py` | Real login URL and permission verification with a redacted manifest. |

## Frontend modules

| Layer | Files | Responsibility |
| --- | --- | --- |
| Login | `frontend/app/login/page.tsx` | Real email/password sign-in with explicit development and MFA notices. |
| Provider | `frontend/components/auth/auth-provider.tsx` | Exposes session, me, memberships, active merchant, `can()`, CSRF, login, logout, merchant switch and session refresh. |
| Gate | `frontend/components/shell/app-shell-gate.tsx` | Redirects unauthenticated users to `/login?next=...` and hides the protected shell before auth resolves. |
| Shell | `frontend/components/shell/header.tsx`, `sidebar.tsx` | Account/role/merchant display, merchant switching and sign-out. |
| Settings | `frontend/components/settings/panels/security-panels.tsx`, `settings-workspace.tsx` | `/settings?view=security`, `/settings?view=team`, role-aware access and MFA-unavailable notice. |
| API client | `frontend/lib/api/client.ts` | `credentials: include`, CSRF header for unsafe methods, `X-Requested-With` and honest 401/403 handling. |
| SSE | `frontend/components/events/event-stream-provider.tsx`, `frontend/lib/events/event-manager.ts` | Cookie-only stream, 401 refresh, logout/merchant-switch cache clearing and authoritative query invalidation. |
| Merchant helper | `frontend/lib/data/merchant.ts` | Session-backed active merchant with a neutral pre-auth fallback only. |

```mermaid
flowchart LR
    Login[Login page] --> Provider[AuthProvider]
    Provider --> Gate[AppShellGate]
    Gate --> Shell[Shared shell]
    Provider --> Client[API client with cookies and CSRF]
    Client --> Dependency[enforce_request_access]
    Dependency --> Context[RequestContext and tenant_context]
    Context --> Services[Authoritative services]
    Services --> DB[(PostgreSQL)]
    Services --> Outbox[committed outbox]
    Outbox --> SSE[/api/v1/events/stream]
    SSE --> Manager[shared event manager]
    Manager --> Queries[React Query invalidation]
```

## Request and invalidation flow

1. The browser calls `/auth/csrf`, then posts real credentials to `/auth/login`. Cookies are set by the backend; no token is written to browser storage.
2. `AuthProvider` calls `/auth/session` and `/auth/me`, derives the active merchant from session membership, and exposes role permissions to the shell and settings panels.
3. Every `/api/v1` request is authorized before endpoint execution. Unsafe requests additionally verify CSRF and origin.
4. Authoritative handlers use the server-controlled `tenant_context`; browser-supplied merchant identifiers are ignored.
5. Committed-outbox events continue to drive the single SSE connection. On logout or merchant switch the stream stops, identity resets and React Query caches are cleared.

## Compatibility and evidence

Phase 15 preferences, simulation controls, audit activity, reports, tax, alerts, refunds, invoices, settlements, transactions and dashboard behavior are preserved. `APP_VERSION` is `1.0.0-phase16`, frontend package version is `1.0.0-phase16`, and Alembic current is `a16b1c2d3e4f (head)`. Backend Pytest recorded `230 passed`; frontend ESLint/typecheck passed with `20` test files and `136` unit tests passed, and the production build passed. The verifier manifest records `126/126` URL checks passed.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
