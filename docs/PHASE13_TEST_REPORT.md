# Phase 13 test report

Status: complete for the database-backed financial reports and export intelligence scope. Phase 14 was not started.

> Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.

## Environment

- Date: 2026-11-27.
- Frontend: Next.js production server on `http://localhost:3000`, port `3000`.
- Backend: FastAPI/uvicorn on `http://localhost:8010`, port `8010`.
- PostgreSQL: localhost `5432`.
- Unrelated port `8000` service was not touched.
- Simulator was stopped at handoff.

## Database and migration verification

```text
backend\.venv\Scripts\python.exe -m alembic current (from backend/)
d4c8b7f6a2e9 (head)
```

Applied migrations were additive/non-destructive:

- `a3f7c1e9d2b4`, down `c7f0a9d4e1b8`: created report configurations, generated reports, schedules, schedule runs, report evidence and report audit events.
- `d4c8b7f6a2e9`, down `a3f7c1e9d2b4`: widened `report_evidence.recorded_value_paise` to `BIGINT`.

The second migration was added after E2E generation exposed a real `NumericValueOutOfRange` error for aggregate paise above 32-bit range. Failed smoke/E2E reports created before the fix were deleted through the API; the development database was never dropped or reset.

## Backend verification

```text
& .\.venv\Scripts\python.exe -m pytest tests/test_reports.py -q
42 passed

& .\.venv\Scripts\python.exe -m pytest --tb=short -q
191 passed, 1 warning
```

The warning is the pre-existing Starlette/anyio `BlockingPortal` deprecation notice. Backend tests cover:

- all 13 templates, exact synthetic notice, formats and calculation version;
- preview for every template, deterministic insights, evidence coverage and comparison;
- FY/quarter and custom date cohorts, invalid range/config rejection;
- generation, immutable snapshot, metadata, records, evidence, audit and assistant context;
- idempotency, history filters, retry, delete and failed generation handling;
- CSV/XLSX/PDF downloads with content-type, checksum and byte-level assertions;
- saved configurations, schedules, run history and duplicate occurrence prevention;
- committed-outbox report events and report summary counts.

## Frontend verification

```text
npm run lint
passed

npm run typecheck
passed

npm test -- --run
14 files passed, 104 tests passed

npm run build
passed; 25 static pages including /reports; /reports/[reportId] dynamic
```

Frontend tests cover URL parsing/serialization, invalid values, template-aware state normalization, config mapping, cache keys, API paths/methods/payloads/download URLs, and report SSE invalidation including `report.completed` and resync.

A production build initially failed because `/reports` used `useSearchParams()` without a Suspense boundary. The page was wrapped with the existing shared fallback pattern; lint, typecheck, unit tests and production build then passed.

## Financial validator

```text
backend\.venv\Scripts\python.exe scripts/validate_dataset.py --output data/manifests/validation_report.json
validation_passed=true; 23 PASS checks
```

All Phase 02–12 integrity checks remained passing after the Phase 13 migrations and report generation activity.

## Browser/E2E verification

Targeted Phase 13 suite:

```text
npx playwright test --config tests/playwright.config.ts tests/e2e/phase13-reports.spec.ts --reporter=line
9 passed, 5 skipped (29.5s)
```

Cases verified:

- 13 authoritative templates, preview, synthetic notice and generate affordance;
- FY/quarter/grouping/format/comparison URL persistence;
- UI generation to detail snapshot and download headers/checksum;
- history filters, sorting and pagination from URL;
- schedules and schedule run history;
- report lifecycle SSE refetch preserving history page/filter URL state;
- responsive detail at desktop, mobile and tablet widths.

Full suite:

```text
npx playwright test --config tests/playwright.config.ts --reporter=line
151 passed, 20 skipped, 1 failed (18.1m)
```

The single failure was the pre-existing Phase 05 SSE case `synchronizes simulation status across tabs without manual refresh`, timing out during its cleanup call after the browser context had closed. It was rerun in isolation:

```text
npx playwright test --config tests/playwright.config.ts -g "synchronizes simulation status across tabs" --reporter=line
2 passed (16.2s)
```

No Phase 13 case failed in the full run.

## Authoritative URLs exercised

- `http://localhost:3000/reports`
- `http://localhost:3000/reports?view=history&template=transaction_report&status=completed&page=2&page_size=10&sort_by=created_at&sort_order=desc`
- `http://localhost:3000/reports?view=schedules`
- `http://localhost:3000/reports/[reportId]`
- `http://localhost:8010/api/v1/reports/templates`
- `http://localhost:8010/api/v1/reports/summary`
- `http://localhost:8010/api/v1/reports/history`
- `http://localhost:8010/api/v1/reports/preview`
- `http://localhost:8010/api/v1/reports/generate`
- `http://localhost:8010/api/v1/reports/{reportId}`
- `http://localhost:8010/api/v1/reports/{reportId}/snapshot`
- `http://localhost:8010/api/v1/reports/{reportId}/records`
- `http://localhost:8010/api/v1/reports/{reportId}/evidence`
- `http://localhost:8010/api/v1/reports/{reportId}/audit`
- `http://localhost:8010/api/v1/reports/{reportId}/assistant-context`
- `http://localhost:8010/api/v1/reports/{reportId}/download`
- `http://localhost:8010/docs`
- `http://localhost:8010/health`
- `http://localhost:8010/api/v1/events/status`

All required route smoke URLs from `AGENTS.md` were opened in Windows after hosting.

## Screenshots

Thirteen PNGs were captured under `storage/screenshots/phase13/`:

- `reports-builder-desktop.png`
- `reports-builder-mobile.png`
- `reports-builder-tablet.png`
- `reports-builder-fy-quarter.png`
- `reports-history-mobile.png`
- `reports-history-tablet.png`
- `reports-history-filters.png`
- `reports-history-sse-preserved.png`
- `reports-schedules-run.png`
- `report-detail-desktop.png`
- `report-detail-mobile.png`
- `report-detail-tablet.png`
- `report-detail-generated.png`

## Performance

`scripts/measure_phase13_reports.py` produced `data/manifests/phase13_reports_performance.json`. p95 values were approximately `2.05–2.09 s` for persisted detail/download cases and `2.59 s` for a 90-day authoritative transaction preview; local FastAPI adds about two seconds of request overhead. Full values are in `docs/REPORTS_PERFORMANCE_REPORT.md`.

## Boundaries and known issues

- No real gateway/bank operation, official filing, Gemini/RAG, production authentication, credential exposure or public deployment was performed.
- One full-suite SSE cleanup timeout remains documented; isolated rerun passed.
- Backend Pytest and Vitest emit non-fatal dependency/config warnings.
- Human visual review of screenshots is recommended.
