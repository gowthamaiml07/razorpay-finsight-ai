# Phase 15 test report

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Verified results

| Check | Result |
| --- | --- |
| Backend Pytest | `221 passed`, `0 failed` |
| Alembic | `f15a1b2c3d4e (head)` |
| Backend health | `status=ok`, `version=1.0.0-phase15`, `environment=development` |
| Frontend ESLint | Passed |
| Frontend TypeScript | Passed |
| Frontend unit tests | `20` test files, `136` tests passed |
| Next.js production build | Passed |
| Final full Playwright suite | `212 total`, `181 passed`, `31 skipped`, `0 failed` |
| Stored Playwright artifact | `test-results/.last-run.json` = `{"status":"passed","failedTests":[]}` |
| Phase 15 targeted E2E | `16 passed` |
| Legacy simulation/SSE/Phase 15 targeted rerun | `36 passed` |
| Financial validator | `validation_passed=true`, `23 PASS` checks |
| Validator output | `data/manifests/validation_report_phase15_settings.json` |
| Performance manifest | `data/manifests/phase15_settings_performance.json` |
| Scenario definitions | `11` items, all required fields present |
| Session CSV | `200`, `text/csv; charset=utf-8`, filename `phase15-simulation-sessions.csv` |
| Simulator handoff state | `stopped` |
| Local services | Frontend `http://localhost:3000`, backend `http://localhost:8010` |

No fabricated results are included. The stored Playwright artifact contains only overall status and failed-test ids; it does not contain a raw HTML or JSON report and does not provide textual reasons for skipped tests.

## Phase 15 E2E coverage

`tests/e2e/phase15-settings.spec.ts` verified the canonical URL, every settings view, deep links and back/forward navigation, server-controlled merchant display, Zod/Pydantic preference validation, optimistic concurrency, restore defaults, export, audit activity, health/data-summary/diagnostics, model management, lifecycle speeds, bounded scenarios, session history/export, live monitor, circuit breaker, exact synthetic notice and SSE invalidation preserving the active view.

Controlled 1x/2x/5x simulation was exercised and the simulator was returned to stopped. Legacy dashboard, settlement, transaction, invoice, refund, tax, reports and alerts behavior remained intact in the full suite.

## Screenshots

All `34/34` exact Phase 15 screenshots exist under `storage/screenshots/phase15/`; `0` are missing:

```text
settings-desktop.png
settings-mobile.png
settings-tablet.png
settings-overview.png
settings-merchant-profile.png
settings-general-preferences.png
settings-appearance.png
settings-financial-preferences.png
settings-simulation-control.png
simulation-running.png
simulation-paused.png
simulation-stopped.png
simulation-speed-control.png
simulation-transaction-config.png
simulation-payment-distribution.png
simulation-settlement-config.png
simulation-refund-config.png
simulation-invoice-config.png
simulation-scenario-library.png
simulation-scenario-execution.png
simulation-session-history.png
simulation-live-monitor.png
settings-notifications.png
settings-anomaly-detection.png
settings-model-management.png
settings-report-preferences.png
settings-system-health.png
settings-performance-diagnostics.png
settings-data-management.png
settings-activity-log.png
settings-restore-defaults.png
settings-validation-error.png
settings-loading-state.png
settings-error-state.png
```

Viewport expectations are recorded separately: desktop `1440x900`, mobile `390x844`, tablet `1024x768`. The stored filenames do not encode viewport sizes.

## Full Playwright skip ledger (31)

Every skip below is a structural project gate: desktop suites do not run under the mobile project, and one mobile suite does not run under the desktop project. Tablet is simulated by resizing inside desktop tests. No textual skip reasons are stored, so none are invented here.

| File:line | Test title | Gate |
| --- | --- | --- |
| `design-system.spec.ts:20` | `sidebar collapse state persists` | mobile skipped by desktop gate at `:21` |
| `dashboard.spec.ts:105` | `mobile navigation opens and links to settlements` | desktop skipped by mobile gate at `:106` |
| `phase08-settlements.spec.ts:33` | `explorer loads authoritative KPIs, analytics and settlement rows` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:66` | `filters, custom range and persistence survive URL round trips` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:101` | `sorting, pagination and trend bucket clicks persist in the URL` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:119` | `invalid filters and empty results use authoritative error and empty states` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:128` | `detail supports direct URL, refresh, tabs and back navigation` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:163` | `CSV exports download from explorer and detail` | mobile skipped by desktop gate |
| `phase08-settlements.spec.ts:204` | `phase 08 settlement screenshots capture filters, analytics and detail sections` | mobile skipped by desktop gate |
| `phase12-tax-compliance.spec.ts:57` | `captures desktop, tablet and mobile workspace routes` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase12-tax-compliance.spec.ts:99` | `preserves legacy overview and exposes detailed tax sections` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase12-tax-compliance.spec.ts:121` | `persists financial year, quarter and compliance filters through reload and SSE invalidation` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase12-tax-compliance.spec.ts:164` | `links tax rows to authoritative invoice, settlement and refund records` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase12-tax-compliance.spec.ts:177` | `saves an accountant review note and manages a follow-up reminder` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase12-tax-compliance.spec.ts:196` | `downloads all CSV reports and the PDF period summary` | mobile skipped by beforeEach desktop gate at `:50` |
| `phase13-reports.spec.ts:171` | `builder preserves FY and quarter state in the URL` | mobile skipped by desktop gate |
| `phase13-reports.spec.ts:183` | `generates a report from the builder and opens its detail snapshot` | mobile skipped by desktop gate |
| `phase13-reports.spec.ts:205` | `history applies filters, sorting and pagination from the URL` | mobile skipped by desktop gate |
| `phase13-reports.spec.ts:225` | `schedule workspace exposes saved schedules and run history` | mobile skipped by desktop gate |
| `phase13-reports.spec.ts:265` | `report lifecycle SSE preserves history URL state` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:293` | `overview renders authoritative KPIs, charts and the exact synthetic notice` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:320` | `tabs sync with the URL and survive direct load, refresh and back navigation` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:350` | `advanced filters, sorting, pagination and CSV export use authoritative data` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:408` | `alert detail renders evidence, lifecycle transitions and review notes` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:455` | `rules workspace patches, tests and restores a real rule` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:518` | `anomaly workspace trains, explains and evaluates deterministic detections` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:556` | `detection execution status and notification read state use real APIs` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:586` | `committed SSE events invalidate alert queries while preserving filters and page URL state` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:616` | `empty and error states surface authoritative API conditions` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:647` | `tablet layout remains usable without horizontal overflow` | mobile skipped by desktop gate |
| `phase14-alerts.spec.ts:638` | `mobile layout remains usable without horizontal overflow` | desktop skipped by mobile gate |

## Known unresolved follow-up

Phase 14.5 special performance optimization has no explicit completion evidence in the repository. It is recorded as `UNVERIFIED` and a pending legacy follow-up. It does not change the Phase 15 result and is not a Phase 15 blocker.
