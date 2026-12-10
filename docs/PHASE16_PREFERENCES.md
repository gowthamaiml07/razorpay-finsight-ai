# Phase 16 preferences under authenticated sessions

> Scope: preservation of Phase 15 preference behavior while merchant, identity and permission context now come from a real local session.

## What changed

Phase 16 does not redefine preference values, categories, rounding or formatting rules. It changes how the workspace is entered and which role may reach preference surfaces:

- The active merchant is derived from `AuthSession` membership, not `settings.demo_merchant_id` or a browser-supplied value.
- `settings:read` gates preference views; `settings:write` gates preference patches and restore-defaults actions.
- `AuthProvider` supplies `activeMerchant`, `can("settings:read")`, `can("settings:write")` and session state to the existing settings workspace.
- Committed-outbox invalidation still preserves the active `?view=` parameter.

## Preserved Phase 15 semantics

| Behavior | Status |
| --- | --- |
| Versioned optimistic preference writes | Preserved; conflicts remain explicit errors rather than silent overwrites. |
| Merchant-scoped preference rows | Preserved; scope is now selected by authenticated session membership. |
| Currency, date, number and tabular-money formatting | Preserved; no new formatting rule was introduced. |
| Safe-value export filtering | Preserved; exports remain scoped to the active merchant. |
| Configuration activity explorer | Preserved and still readable with `settings:read`. |
| Diagnostics, data summary and system health | Preserved; now reached through an authenticated shell. |
| Restore defaults and model management | Preserved; role-gated by the existing path permission resolver. |

Phase 15 configuration audit rows retain their existing local actor model; Phase 16 adds separate `security_events` for authentication, team and session actions rather than rewriting those historical rows.

## Example request sequence

1. Sign in through `/api/v1/auth/login` with a provisioned local account.
2. Read `/api/v1/auth/session` and `/api/v1/auth/me` to resolve role and active merchant.
3. Load `/api/v1/settings` and `/api/v1/settings/general` for the active merchant.
4. Patch a preference only if the session contains `settings:write`; include fresh CSRF and a matching origin.
5. Let committed settings events invalidate React Query without replacing the current `?view=` URL.

## Verification evidence

The verifier confirmed authenticated `200` responses for `/settings`, `/settings/general`, `/settings/activity`, `/settings/data-summary`, `/settings/diagnostics`, `/settings/system-health`, `/settings/export` and `/settings/model-management`; analyst writes to `/settings/general` returned `403`. Backend Pytest recorded `230 passed`, and Phase 15 preference tests remain in that suite.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
