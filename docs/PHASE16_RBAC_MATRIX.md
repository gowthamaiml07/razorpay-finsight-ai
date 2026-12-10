# Phase 16 RBAC matrix

> Scope: deterministic role permissions for every `/api/v1` route, with deny-by-default resolution before endpoint execution.

## Permission vocabulary

`app.core.permissions.Permission` defines exactly these values:

| Permission | Meaning |
| --- | --- |
| `finance:read` | Read financial records and analytics. |
| `finance:write` | Mutate financial records. |
| `finance:export` | Export scoped financial data. |
| `refund:initiate` | Initiate synthetic refund operations. |
| `report:read` | Read report templates, history and generated records. |
| `report:generate` | Generate or mutate reports and configurations. |
| `report:export` | Download reports, snapshots and assistant evidence. |
| `alert:read` | Read alerts, anomalies and notifications. |
| `alert:manage` | Reconcile, acknowledge, resolve, dismiss or update rules. |
| `settings:read` | Read settings, diagnostics and activity. |
| `settings:write` | Patch preferences or restore configuration. |
| `simulation:read` | Read simulation state, history and metrics. |
| `simulation:control` | Start, pause, resume, stop or reconfigure simulation. |
| `security:read` | Read security activity and session inventory. |
| `team:read` | Read workspace membership. |
| `team:manage` | Invite, activate, deactivate, change role or remove members. |

## Role matrix

| Permission | Owner | Admin | Analyst | Viewer |
| --- | --- | --- | --- | --- |
| `finance:read` | Allowed | Allowed | Allowed | Allowed |
| `finance:write` | Allowed | Allowed | Denied | Denied |
| `finance:export` | Allowed | Allowed | Allowed | Denied |
| `refund:initiate` | Allowed | Allowed | Denied | Denied |
| `report:read` | Allowed | Allowed | Allowed | Allowed |
| `report:generate` | Allowed | Allowed | Allowed | Denied |
| `report:export` | Allowed | Allowed | Allowed | Denied |
| `alert:read` | Allowed | Allowed | Allowed | Allowed |
| `alert:manage` | Allowed | Allowed | Allowed | Denied |
| `settings:read` | Allowed | Allowed | Allowed | Allowed |
| `settings:write` | Allowed | Allowed | Denied | Denied |
| `simulation:read` | Allowed | Allowed | Allowed | Allowed |
| `simulation:control` | Allowed | Allowed | Denied | Denied |
| `security:read` | Allowed | Allowed | Denied | Denied |
| `team:read` | Allowed | Allowed | Denied | Denied |
| `team:manage` | Allowed | Allowed | Denied | Denied |

Owner and admin both receive the full permission set in this prototype. The distinction is retained at the identity/role layer for future hardening; no hidden admin-only mutation route is claimed. A workspace must retain at least one active owner, enforced for role change, deactivation and removal.

## Path and method resolution

| Path family | Safe methods | Unsafe methods |
| --- | --- | --- |
| `/api/v1/team*` | `team:read` | `team:manage` |
| `/api/v1/security*` | `security:read` | `security:read` |
| `/api/v1/settings*` | `settings:read` | `settings:write` |
| `/api/v1/simulation*` | `simulation:read` | `simulation:control` |
| `/api/v1/reports*`, `/api/v1/tax/reports*` | `report:export` for export/download/assistant-context; otherwise `report:read` | `report:generate` |
| `/api/v1/alerts*`, `/api/v1/anomalies*` | `alert:read` | `alert:manage` |
| `/api/v1/refunds*` | `finance:read` | `refund:initiate` |
| remaining `/api/v1*` | `finance:read` | `finance:write` |
| non-public `/api/v1/auth/*` | authenticated session only | authenticated session plus CSRF/origin |

Unknown roles resolve to an empty permission set. Public paths and auth-only paths return no path permission; they still pass through session and CSRF checks as applicable.

## Executed restriction checks

The verification manifest `data/manifests/phase16_auth_verification.json` records these expected `403 permission_denied` results:

- viewer `PATCH /api/v1/simulation/config`;
- viewer `POST /api/v1/refunds`;
- analyst `GET /api/v1/security/events`;
- analyst `GET /api/v1/team`;
- analyst `PATCH /api/v1/settings/general`;
- analyst `PATCH /api/v1/simulation/config`;
- analyst `POST /api/v1/refunds`.

Analyst `GET /api/v1/settings` is intentionally allowed and separately confirmed as `200`; the UI still hides restricted team/security controls for that role.

## Verification evidence

The latest verifier run recorded `126/126` URL checks passed and `role_403=true`. The full Playwright suite recorded `228 total`, `196 passed`, `32 skipped`, `0 failed`, and the Phase 16 spec recorded `15 passed, 1 skipped` because the assistant screenshot is desktop-only.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
