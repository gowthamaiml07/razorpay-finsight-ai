# Phase 15 limitations and integration placeholders

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Product boundaries

- Phase 15 is an independent local prototype. It does not implement production authentication, SSO, merchant onboarding, RBAC, approvals or public deployment controls.
- State-changing simulation and model-management actions are local-only. Settings PATCH/restore/export are prototype controls that must be placed behind real authorization before exposure.
- No gateway, bank, payout provider, tax authority, email/SMS provider or webhook destination is contacted. All generated records are synthetic and remain in PostgreSQL.
- Gemini credentials stay backend-only and no Phase 15 route invokes Gemini or a RAG pipeline.
- Merchant context is server-controlled; browser-supplied merchant ids are not trusted. This prepares for authorization but is not authorization.

## Preference and monitoring placeholders

- Dark theme is listed but disabled because all financial modules do not yet have verified dark tokens.
- Notification preferences change display and quiet-hour presentation only; they do not suppress detection, alerts or committed events.
- Anomaly scores are deterministic/statistical demonstration values, not fraud probabilities or compliance findings.
- `recent_request_errors.available=false` is an explicit placeholder in diagnostics; no fabricated error stream is shown.
- Settings export is intentionally not importable. There is no bulk settings upload endpoint.
- Activity/audit rows record local configuration changes only. They are not a tamper-evident or regulatory audit log and have no automated retention policy.
- Data summary currently references the Phase 14 readiness validator manifest; the Phase 15 validator output is a separate manifest.
- The shell `Integrations` section contains an activity link only; external integration panels remain out of scope.

## Verification limitations

- Final Playwright: `212 total`, `181 passed`, `31 skipped`, `0 failed`; `.last-run.json` status is `passed` with `failedTests=[]`.
- All 31 skips are structural project gates, not feature failures: desktop-only suites skip under the mobile project, and one mobile suite skips under the desktop project. Tablet layouts are exercised by resizing inside desktop tests. The report does not invent textual skip reasons because the stored results contain none.
- No raw Playwright HTML or JSON report exists; only `test-results/.last-run.json` remains as the stored run artifact. Detailed names and gates are recorded in `docs/PHASE15_TEST_REPORT.md`.
- Phase 14.5 special performance optimization has no explicit completion evidence in the repository. It is recorded as `UNVERIFIED` and a pending legacy follow-up, not a Phase 15 requirement or blocker.
- Performance measurements use three GET-only samples against the local stack; they are not production benchmarks. No optimization was claimed or applied.

## Explicitly out of scope

Real payment/refund/settlement operations, official GST filings, real tax advice, fraud confirmation, law-enforcement workflows, real alert delivery, production credentials, public deployment, Gemini/RAG answers and Phase 16 work are not part of Phase 15.
