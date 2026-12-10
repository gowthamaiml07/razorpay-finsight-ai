# Phase 23 test report

Date: 2026-12-02. Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f (head, down f21a1b2c3d4e)`. Phase 23 added no migration.

## Executed checks

```text
from backend/: python -m alembic current
a22b1c2d3e4f (head)

PostgreSQL: 17.12, database finsight_ai, accepting connections
Backend health: status=ok, version=1.0.0-phase22
Database health: status=ok, ready=true, latency_ms=8, pool_size=5
Backend Pytest: 284 passed, 2 warnings
Financial validator: validation_passed=true

from frontend/: npm run lint
passed

from frontend/: npm run typecheck
passed

from frontend/: npm test -- --run
32 test files, 196 tests passed

from frontend/: npm run build
passed; 40 route entries; 29/29 static-generation steps; 12 dynamic routes marked ƒ
```

Evidence:

- `storage/logs/phase23_backend_pytest_final_after_eligibility_clean.log`
- `storage/logs/phase23_financial_validator_final.log`
- `data/manifests/validation_report_phase23.json`
- `storage/logs/phase23_frontend_lint_final_after_eligibility.log`
- `storage/logs/phase23_frontend_typecheck_final_after_eligibility.log`
- `storage/logs/phase23_frontend_unit_final_after_eligibility.log`
- `storage/logs/phase23_frontend_build_final_after_eligibility_clean.log`

## UI audit

```text
npx playwright test --config tests/playwright.config.ts --reporter=list tests/e2e/phase23-ui-audit.spec.ts
4 passed (7.7m)
```

- Desktop route matrix: `3.4m`.
- Desktop login: `7.7s`.
- Mobile route matrix: `3.9m`.
- Mobile login: `9.4s`.
- 105 baseline screenshots; 315 after-directory screenshots; 210 current final captures.
- Exact notices, visible headings, overflow, page errors, console errors and failed requests checked.
- Evidence: `storage/logs/phase23_ui_audit_final.log`.

## Playwright regression

Final full run:

```text
npx playwright test --config tests/playwright.config.ts --reporter=list
312 tests
258 passed
52 skipped
2 failed (37.2m)
```

The two failures were environment-level transients:

1. `phase14-alerts.spec.ts`: a failed-request diagnostic observed `500 http://localhost:3000/health` through the Next.js proxy.
2. `phase19-gemini.spec.ts`: `page.waitForResponse` timed out after 120 seconds waiting for the provider-backed assistant generation response.

Targeted retry:

```text
npx playwright test --config tests/playwright.config.ts --reporter=list tests/e2e/phase14-alerts.spec.ts tests/e2e/phase19-gemini.spec.ts
32 tests
19 passed
13 skipped
1.1m
```

Both previously failing cases passed. Evidence: `storage/logs/phase23_targeted_final_retry.log`.

## Targeted fixes validated

```text
tests/e2e/phase12-tax.spec.ts
20 passed (5.7m)
```

- The tax processed-refund helper now excludes `Refunded` transactions and selects `Captured`/`Partially Refunded` eligibility rows.
- Backend eligibility now matches the refund service rule.

```text
npx playwright test ... tests/e2e/phase20-rag.spec.ts
10 passed, 2 skipped
```

- RAG targeted suite passed after restarting the backend to clear a stale upstream proxy path.
- Evidence: `storage/logs/phase23_phase20_after_backend_restart.log`.

```text
tests/e2e/phase12-tax.spec.ts tests/e2e/phase15-settings.spec.ts
36 tests executed in the targeted validation run; tax and settings failures resolved
```

The settings scenario test now uses the fast `Settlement delay` scenario and waits for a documented `200` cancellation response instead of clicking a control after completion.

## Financial validator

```text
validation_passed=true
PASS minimum, distribution, history, settlement, invoice, tax, refund, reconciliation,
labeling, anomaly-ground-truth, document-checksum and merchant-isolation checks
```

Counts: `5` merchants, `30429` transactions, `1216` settlements, `2692` refunds, `2612` invoices, `44174` tax records, `235` alerts, `99` documents, `148` document chunks, `100` anomalies.

Report: `data/manifests/validation_report_phase23.json`.

## Environment transients and remediation

- One early final backend Pytest run hit a PostgreSQL WAL write error and database recovery. After PostgreSQL returned to accepting connections, the serial full suite passed `284` tests.
- One concurrent frontend build attempt exhausted Node zone memory while backend tests were running. The serial production build completed successfully.
- Several full E2E attempts showed stale Next.js proxy sockets after a backend restart. Restarting frontend and backend together cleared the condition; the final targeted retries passed.
- These are recorded as local environment transients, not hidden or claimed as zero-failure runs.

## Browser diagnostics

- UI audit: zero unexpected page errors, console errors and failed requests.
- Full regression: two transient diagnostics above; no persisted failure after targeted retry.
- Final route smoke: all 15 audited frontend URLs returned `200` after the final frontend restart; backend `/api/v1/health` and `/docs` returned `200`.
- Frontend `/dashboard` returned `200` after restart against the final build.
- Backend `/api/v1/health` returned `200`.
- Evidence: `storage/logs/phase23_final_route_smoke.log`.

## Handoff state

```text
Frontend: http://localhost:3000 (PID 3564)
Backend: http://localhost:8010 (PID 4056)
PostgreSQL: localhost:5432, database finsight_ai
Simulator: stopped, speed 1, active_run_id=null, circuit_breaker_state=closed,
           failure_count=0, total_events_generated=79473
Port 8000: unrelated service, untouched
```

## Boundaries

- The current live Gemini provider remains unverified after the Phase 22 bounded retry returned `provider_unavailable` timeout. Phase 23 did not add a new provider-dependent requirement.
- Screenshot pixel comparison and a full WCAG audit are not claimed.
- Phase 14.5 remains `UNVERIFIED` as a separate legacy follow-up.
- No official filing, real gateway/bank operation, production authentication hardening, credential exposure or public deployment was implemented.
- Phase 24 was not started.
