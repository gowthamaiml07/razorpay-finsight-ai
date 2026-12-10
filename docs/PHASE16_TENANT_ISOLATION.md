# Phase 16 tenant isolation

> Scope: session-derived merchant context, membership-scoped switching and denial of browser-supplied tenant selection.

## Source of truth

The active merchant is derived only from the authenticated database session. `enforce_request_access` loads the session, user and merchant, requires the user and session merchant to match, requires an active user and active merchant, then calls `auth_context.activate()` to set the request-scoped `tenant_context`. The prior value is reset in a `finally` block after the request.

No `X-Merchant-ID` header, `merchant_id` query parameter or request body field can select a tenant. Browser-supplied values are inert on authoritative endpoints; the E2E suite and the verification script deliberately send forged identifiers and compare results against the authenticated baseline.

```mermaid
flowchart LR
    Browser[Browser cookie] --> Dependency[enforce_request_access]
    Dependency --> Session[auth_sessions hash lookup]
    Session --> User[users row and active check]
    User --> Merchant[merchants row and active check]
    Merchant --> Context[RequestContext merchant_id]
    Context --> Permission[required_permission]
    Permission --> API[Authoritative endpoint]
    API --> Data[merchant-scoped query]
    Forged[Forged header or query] --> Ignored[Ignored by backend]
```

## Membership and switching

`/auth/me` returns all active users with the same email, each with merchant id, merchant name, role and active status. `/auth/switch-merchant` accepts a target merchant id, verifies an active membership for that email and active target merchant, rebinds the current session, rotates CSRF and records `merchant_switched`. A user without membership receives `403 merchant_membership_required`.

## Scoped surfaces

| Surface | Isolation behavior |
| --- | --- |
| Dashboard, transactions, settlements | Queries use `tenant_context.get_merchant_id()`, never browser selection. |
| Invoices, refunds, tax and reports | Same merchant-scoped repository filters and export scoping as Phase 05–15. |
| Alerts, anomalies and notifications | Merchant-scoped findings, evidence and rule state. |
| Settings and preferences | Merchant-scoped rows and diagnostics; writes remain role-gated. |
| Simulation | Merchant-scoped runs, sessions and events; control remains permission-gated. |
| SSE | Stream, status, metrics and recent events are filtered by session merchant. |
| Team and security | Membership, events and session inventory are filtered by session merchant. |
| Exports and downloads | CSV/XLSX/PDF and assistant context derive records from the session merchant only. |

`auth_sessions`, `password_reset_tokens`, `invitations` and `security_events` all include `merchant_id` with foreign keys to `merchants`, merchant/id unique constraints and indexes for scoped reads.

## Executed forgery checks

The verifier logs in as owner in `finsight-demo-merchant` and as owner in a distinct second merchant. It then requests `/dashboard/overview?range=30d` with a foreign `merchant_id` query parameter and `X-Merchant-ID` header, and compares deductions plus recent transaction identifiers against the unmodified baseline. It also requests `/events/recent` with a foreign merchant query value and confirms every returned item remains in the active merchant.

Both checks passed in `data/manifests/phase16_auth_verification.json`; the manifest records `tenant_forgery_ignored=true` and does not record token, password or merchant selection values as trusted context.

## Verification evidence

- Backend tests cover cross-merchant forgery, scoped SSE and scoped exports.
- Playwright covers cross-merchant forgery and tenant-isolation screenshots at desktop, mobile and tablet widths.
- Financial validator reports `validation_passed=true` with `23 PASS` checks, including `isolation:merchant_fk` with `0` orphans.
- Alembic current is `a16b1c2d3e4f (head)` and the development database was not reset or dropped.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
