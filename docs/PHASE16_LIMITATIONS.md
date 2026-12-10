# Phase 16 limitations

> Scope: explicit product, security, integration, verification and phase-boundary limitations.

## Authentication and authorization limitations

- No real external email or notifications are sent. Forgot-password and invitation flows do not deliver messages.
- Password reset and invitation token delivery are development-only. Raw tokens are returned only when the environment is not production and `AUTH_DEV_DELIVERY_ENABLED` is true; production configuration omits them.
- No MFA is implemented. `/auth/session` and `/auth/me` report `mfa_available: false`, and the settings UI states that no enrollment or verification controls exist.
- No SSO, OAuth, social identity, external identity provider, password policy engine, account lockout service, device management or production secret rotation is implemented.
- No production authentication hardening beyond this prototype is claimed. The first-party cookie/session design is for local demonstration only.
- Owner and admin share the full permission set; the distinction is deliberately not presented as production-grade separation.

## Data and integration limitations

- Merchant data, payments, settlements, refunds, invoices, tax records, alerts and reports remain synthetic.
- No Gemini/RAG is implemented or invoked by Phase 16. The assistant remains a development preview with explicit backend-only/configuration status.
- No real gateway or bank operations are performed. No Razorpay API call, real refund, settlement payout or bank transfer occurs.
- No real GST filing, official e-invoice, e-waybill, tax advice, accounting filing or public deployment is performed.
- No raw token or password is stored, logged, rendered, screenshotted or written to manifests.

## Verification limitations

- The full Playwright suite recorded `228 total`, `196 passed`, `32 skipped`, `0 failed`; `test-results/.last-run.json` status is `passed`. Skips are structural project gates, not invented explanations.
- The Phase 16 spec recorded `15 passed, 1 skipped`; the assistant constraint screenshot is desktop-only, so that case is gated out of non-desktop projects.
- Browser console, page errors and failed network requests were checked by the Playwright suite with expected authorization denials explicitly allowed.
- Human visual review of the 40 Phase 16 screenshots is still recommended even though all 20 exact required filenames are present.
- No production load test, penetration test, accessibility audit or external security review was performed.

## Legacy and phase limitations

- Phase 14.5 special performance optimization remains `UNVERIFIED`; it is a pending legacy follow-up, not a Phase 16 requirement or blocker.
- Phase 16 is complete and recorded with final verdict `PHASE 16 COMPLETE — READY FOR PHASE 17 (requires explicit approval)`.
- Phase 17 is not started and must not be started without explicit approval.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
