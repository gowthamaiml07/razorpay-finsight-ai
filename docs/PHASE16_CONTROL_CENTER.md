# Phase 16 authenticated control center

> Scope: the signed-in shell, `/login`, `/settings?view=security`, `/settings?view=team` and role-aware local session controls.

## Sign-in and shell

`/login` is a real credential form, not a mock gate. It displays the exact prototype notice: `Synthetic financial data. This prototype uses local demo accounts; no real payments, bank links or merchant credentials are involved. MFA is not enabled.` Failed sign-in shows an inline error; successful sign-in redirects to the `next` path or the dashboard. The shell account menu shows the signed-in user's role, merchant context and available memberships, and provides merchant switching and sign-out.

`AppShellGate` waits for session resolution before rendering protected routes. Unauthenticated navigation redirects to `/login?next=<encoded original path and query>`. The backend remains authoritative: hiding a UI control never replaces the API permission check.

## Settings views

| View | URL | Access | Content |
| --- | --- | --- | --- |
| Security & sessions | `/settings?view=security` | `security:read` | Current session, session inventory, revoke-current/revoke-all with confirmation, security activity table and MFA-unavailable card. |
| Team access | `/settings?view=team` | `team:read` | Merchant-scoped membership list, invitation creation, role changes, activation, deactivation and removal. |
| Simulation | `/settings?view=simulation` | `simulation:read` / `simulation:control` | Phase 15 control center; read views stay visible to viewers while start/configure actions require control permission. |
| Other settings | `/settings?view=...` | `settings:read` / `settings:write` | Existing Phase 15 preferences, diagnostics and activity with the active `?view=` state preserved. |

Analysts can read settings but receive an `Access restricted` state for security and team tabs; their attempted security/team API reads return `403`. Viewers see simulation state but cannot start or change configuration. These UI restrictions mirror the server matrix rather than replacing it.

## MFA state

The exact UI notice is `MFA is not implemented in this prototype. No MFA enrollment or verification controls are available.` `/auth/session` and `/auth/me` expose `mfa_available: false`. No enrollment, challenge, recovery-code or verification control is rendered; no fake verified state is shown.

## Session controls

- Revoke-current and revoke-all actions are confirmed before sending unsafe requests with fresh CSRF and origin headers.
- Successful revocation clears local session state, React Query caches and the SSE identity, then redirects to `/login`.
- Merchant switching clears caches and reconnects the stream so the new merchant's data cannot be served from the prior tenant's cache.
- Security activity records sign-in success/failure, lockout, logout, merchant switch, invitation/team changes, password-reset lifecycle and session revocation.

## URL and stream behavior

The active `?view=` value remains authoritative for settings deep links, browser back/forward and committed-outbox invalidation. Phase 05–15 SSE behavior is unchanged: one shared connection, cookie authentication, cursor/replay/resync handling and query invalidation that preserves URL state.

## Verification evidence

Forty PNG screenshots exist in `storage/screenshots/phase16`, and all 20 exact required filenames are present. Captured states include login, unauthenticated redirect, owner dashboard, security, team, MFA unavailable, RBAC, analyst restrictions, viewer simulation denial, cross-merchant forgery, tenant isolation, logout, session management, authenticated SSE and assistant constraints. The assistant screenshot is desktop-only, explaining one structural skip in the Phase 16 spec. Full Playwright recorded `228 total`, `196 passed`, `32 skipped`, `0 failed`, with `test-results/.last-run.json` status `passed`.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
