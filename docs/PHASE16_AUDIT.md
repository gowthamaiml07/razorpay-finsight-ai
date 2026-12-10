# Phase 16 security and configuration audit

> Scope: merchant-scoped security events, team lifecycle records and their relationship to the Phase 15 configuration audit trail.

## Security event model

`security_events` is a new merchant-scoped PostgreSQL table with `id`, `merchant_id`, optional `user_id`, `event_type`, `outcome`, JSONB `details` and `created_at`. It has a merchant/created index plus merchant, user and event-type indexes. Raw session tokens, CSRF tokens, reset tokens, invitation tokens and password values are never written to `details`.

Recorded event types include:

| Event | Trigger |
| --- | --- |
| `login_succeeded`, `login_failed`, `login_locked` | Credential validation, unknown user, wrong password or failure threshold. |
| `logout` | Explicit sign-out. |
| `merchant_switched` | Successful membership-scoped merchant switch. |
| `password_reset_requested`, `password_reset_completed` | Development-only reset lifecycle. |
| `invitation_accepted` | Invitation accepted and local user created. |
| `team_invitation_created`, `team_role_updated` | Team administration. |
| `team_member_activated`, `team_member_deactivated`, `team_member_removed` | Scoped membership lifecycle. |
| `session_revoked` | Current-session or revoke-all action, including scope and revocation count. |

Failure details record non-secret context such as normalized email and a generic reason such as `unknown_user` or `invalid_password`; they do not include supplied passwords.

## Read surfaces

| Endpoint | Access | Behavior |
| --- | --- | --- |
| `GET /api/v1/security/events` | `security:read` | Paginated merchant-scoped events with optional event-type filter. |
| `GET /api/v1/security/activity` | `security:read` | Alias of the same activity view. |
| `GET /api/v1/security/sessions` | `security:read` | Active and revoked sessions for the merchant, with `current` flag. |

The settings security panel renders the event type, outcome, timestamp and details. Analysts and viewers cannot read these APIs or see the corresponding tabs; their attempts return `403 permission_denied`.

## Relationship to Phase 15 audit

Phase 15 configuration audit activity continues to record safe preference/configuration diffs with its existing actor field. Phase 16 does not retroactively attribute those rows to authenticated users and does not change their values. Authentication, team and session actions are recorded in the new `security_events` stream so the two trails remain separate and explicit.

## Retention and integrity

- Events are append-only in the API surface; there is no endpoint to edit or delete them.
- All events include `merchant_id` and are queried through the session-derived tenant context.
- Session revocation, deactivation and removal revoke database sessions immediately while retaining the audit record.
- The development database was never reset or dropped; migration `a16b1c2d3e4f` is additive with down revision `f15a1b2c3d4e`.

## Verification evidence

The verifier confirmed authenticated `200` for security events, activity and sessions, analyst `403` for security events, and `tenant_forgery_ignored=true`. Alembic current is `a16b1c2d3e4f (head)`. The financial validator reports `validation_passed=true` with `23 PASS` checks in `data/manifests/validation_report_phase16_auth.json`.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
