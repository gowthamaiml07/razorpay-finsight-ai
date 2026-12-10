# Phase 14 test report

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

## Environment

- Frontend: Next.js production server on `http://localhost:3000`.
- Backend: FastAPI/uvicorn on `http://localhost:8010`, OpenAPI `1.0.0-phase14`.
- PostgreSQL: localhost `5432`; Alembic head `e6b1c2d3f4a5`.
- Simulator: stopped before and after verification.
- Port `8000` was not touched.

## Executed checks

| Check | Actual result |
| --- | --- |
| `python -m alembic current` | `e6b1c2d3f4a5 (head)` |
| `python -m pytest --tb=short -q` | `199` tests collected and all passed; only the non-fatal Starlette `BlockingPortal` deprecation warning |
| `npm run lint` | Passed |
| `npm run typecheck` | Passed |
| `npm test -- --run` | `16` files, `119` tests passed; non-fatal Vite config warning |
| `npm run build` | Passed; `25` static pages, including `/alerts` and `/alerts/[alertId]` |
| `scripts/validate_dataset.py` | `validation_passed=true`, `23` PASS checks |
| `npx playwright test --config tests/playwright.config.ts tests/e2e/phase14-alerts.spec.ts --reporter=line` | `11 passed`, `11 skipped` (project-gated duplicates) |
| Full Playwright suite | `165 passed`, `31 skipped`, `0 failed` in `15.1m` |
| `scripts/measure_phase14_alerts.py` | `data/manifests/phase14_alerts_performance.json` written |
| Local URL/health checks | All required app/backend URLs returned HTTP `200`; simulator `stopped` |

## Phase 14 E2E coverage

Verified authoritative summary/KPIs/charts, exact synthetic notice, URL-synchronized tabs, direct load/refresh/back navigation, advanced filters, server-side sorting/pagination, CSV export, alert detail, financial evidence, lifecycle transitions, review notes, rule patch/test/restore, bounded model training, model status/metrics, score distribution, explanations, notification read state, committed-outbox SSE invalidation preserving filters and `page`, empty/error states, and desktop/mobile/tablet no-overflow behavior.

Console errors, page errors, failed network requests and HTTP `>=400` responses were asserted by the Phase 14 suite, with only the deliberately forced error-state route excluded through exact documented patterns.

## Defects found and fixed during verification

- `withAlertFilters` reset `page` to `1` when a patch omitted `page`. Fixed with `page: patch.page ?? 1` and covered by a unit test.
- Simulation stop could deadlock because a transaction-level advisory lock was released by an early commit inside lease acquisition. The lock is now acquired after lease/heartbeat/status checks and before sequence capture.
- Test-trigger detection could violate the unique alert entity constraint when creating fresh fingerprints. Test triggers now mark the existing alert notification unread while preserving deduplication.
- SSE cleanup after simulation status sync was not reliably idempotent. It is now status-first, time-bounded and has a regression test proving one stream remains.
- Phase 12 FY/quarter E2E needed longer auto-wait for the cohort note under full-suite load; the assertion now has a `20s` timeout.
- A Phase 09 mobile explorer test was flaky because it waited on a `waitForResponse` race under long-suite load. The helper now waits for authoritative UI readiness, asserts no error state, and retries once.

## Screenshots

All 28 required Phase 14 screenshots were captured under `storage/screenshots/phase14/` and verified non-empty. Visual confirmation was automated through DOM/layout assertions and image file checks; no manual pixel-level review is claimed.

## Limitations

- UI “Run detection” controls use bounded requests in automated verification; the unbounded `limit_records: 5000` path was not used.
- Supervised accuracy metrics are not presented because no independent confirmed-fraud labels exist.
- `detection-execution-history.png` captures the authoritative last-detection strip rather than a dedicated history page.
- Human review of screenshots is still recommended.
- Gemini/RAG, production authentication, real gateway/bank operations, official filings and public deployment remain out of scope.

## Final verdict

PHASE 14 COMPLETE — READY FOR PHASE 15.
