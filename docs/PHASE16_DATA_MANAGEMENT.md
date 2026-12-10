# Phase 16 data management

> Scope: additive schema, local credential provisioning, scoped exports and preservation of the authoritative PostgreSQL dataset.

## Schema additions

Migration `a16b1c2d3e4f` revises `f15a1b2c3d4e` and adds:

| Table | Key fields | Constraints |
| --- | --- | --- |
| `auth_sessions` | id, merchant_id, user_id, session hash, CSRF hash, last seen, expiry, revocation | Merchant/user FKs, unique session hash, merchant/id uniqueness and scoped indexes. |
| `password_reset_tokens` | id, merchant_id, user_id, token hash, expiry, consumption | Merchant/user FKs, unique token hash, scoped indexes. |
| `invitations` | id, merchant_id, email, role, token hash, inviter, expiry, acceptance/revocation | Merchant FK, unique token hash and email index. |
| `security_events` | id, merchant_id, optional user_id, event type, outcome, JSONB details, timestamp | Merchant FK, merchant/created index and type/user indexes. |

The migration was applied non-destructively. `alembic current` reports `a16b1c2d3e4f (head)`; the development `finsight_ai` database was never reset or dropped.

## Local credential provisioning

`scripts/setup_phase16_auth.py` is idempotent and non-destructive. For every merchant it creates missing demo users for owner, admin, analyst and viewer roles. Passwords come from `PHASE16_*` environment variables when supplied or are generated with `secrets.token_urlsafe`; generated values are written only to `storage/local/phase16_demo_credentials.json` with restrictive file permissions.

The credentials file is local-only. It is not printed by setup, not copied into documentation, not embedded in frontend bundles, not written to verification manifests, and must not be committed. Existing users are left unchanged on rerun.

## Authoritative data and exports

- PostgreSQL remains the source of truth for every financial record and every new auth record.
- Sessions carry the merchant context; browser-supplied merchant identifiers never select data.
- CSV/XLSX/PDF exports for transactions, settlements, invoices, refunds, tax, reports and alerts remain merchant-scoped.
- Settings JSON/CSV export remains filtered to safe values and active merchant scope.
- `data/manifests/phase16_auth_verification.json` stores per-URL status, expected status, actual status and non-secret error codes only.

## Verification data

Backend health reports `status=ok`, `version=1.0.0-phase16`, `environment=development`. The financial validator reports `validation_passed=true` with `23 PASS` checks in `data/manifests/validation_report_phase16_auth.json`; record counts include 5 merchants, 28,861 transactions, 1,214 settlements, 2,275 refunds and 2,528 invoices. The verifier recorded `126/126` URL checks passed and `simulator_stopped=true`.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
