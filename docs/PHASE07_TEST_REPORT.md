# Phase 07 test report

## Scope

Phase 07 dashboard intelligence verification covered the authoritative overview API, range validation, financial arithmetic, deterministic insights, health checks, responsive dashboard UI, URL state, live-activity behavior, screenshots and the full existing regression suite.

## Executed commands and actual results

```text
npm --prefix frontend run lint
exit 0

npm --prefix frontend run typecheck
exit 0

npm --prefix frontend run test
5 files passed, 34 tests passed

npm --prefix frontend run build
Compiled successfully; 15 static routes generated.

backend/.venv/Scripts/python -m pytest backend/tests -q -o addopts=
68 passed, 1 warning in 9.91s

backend/.venv/Scripts/python -m pytest backend/tests/test_dashboard_overview.py -q
14 passed

backend/.venv/Scripts/python -m pytest backend/tests/test_phase03_api.py -q
3 passed

backend/.venv/Scripts/python scripts/validate_dataset.py --run-key finsight-phase03-v1
validation_passed=true; 23 PASS checks
Report: data/manifests/validation_report.json

npx playwright test --config tests/playwright.config.ts tests/e2e/phase07-dashboard.spec.ts
12 passed (19.0s)

npx playwright test --config tests/playwright.config.ts
Running 48 tests using 1 worker
41 passed, 7 skipped, 0 failed (2.6m)
```

All commands were run from `C:\Users\gowth\razorpay-finsight-ai` unless the command itself uses a prefix. Use `backend\.venv\Scripts\python.exe` for backend commands; system Python cannot import the installed Alembic CLI in this environment.

## Endpoint and service checks

```text
GET http://localhost:8010/api/v1/health                               200
GET http://localhost:8010/api/v1/health/database                     200
GET http://localhost:8010/api/v1/dashboard/overview?range=30d        200
GET http://localhost:3000/dashboard                                  200
```

Final simulator state after the full E2E suite and URL checks: `stopped`, `speed=5`, `active_run_id=null`, `circuit_breaker_state=closed`, `failed_operations=0`, `total_events_generated=23932`.

## Playwright coverage

- Desktop and mobile dashboard overflow/route checks.
- Named overview range request assertion and `/range=90d` URL persistence.
- Six KPI comparison cards, trend controls, deductions, recent transactions, insights and health.
- Granularity, series and insight-category URL persistence.
- Display-only live feed pause/resume without stream teardown.
- Invalid custom range shows an accessible error instead of issuing a bad request.
- Custom range requests explicit `start_date` and `end_date` from a hydrated URL.
- Exactly one SSE stream with SSE headers.
- Financial SSE events reach the live activity feed and trigger authoritative refetch.
- Cursor reconnect, deduplication, multi-tab status sync and polling fallback remain green.
- Transaction filters and page survive new-record indicators.

Seven tests are intentionally skipped for viewport/platform scope: one desktop skip of the mobile-only navigation test, one mobile skip of the desktop-only sidebar persistence test, and five mobile skips of desktop-only multi-tab/SSE scenarios. No core assertion was weakened; the prior SSE cleanup timeout was fixed by using the authoritative `ensureSimulationStopped(request)` helper instead of UI-only cleanup.

## Screenshots

Captured into `storage/screenshots/phase07/`:

- `dashboard-desktop.png` — 196,786 bytes, desktop viewport `1440x900`.
- `dashboard-mobile.png` — 161,897 bytes, mobile viewport `390x844`.

Both files were generated and read successfully. `design-references/` only contains `.gitkeep`, so no pixel-reference comparison is possible; DOM assertions, overflow checks and human review of the artifacts are the available verification methods.

## Known issues and boundaries

- Vitest emits a non-fatal ESM/CommonJS config loader warning.
- Pytest emits a non-fatal Starlette `anyio.abc.BlockingPortal` deprecation warning.
- System Python fails to import the installed Alembic CLI; use the backend virtual environment.
- `scripts/validate_dataset.py` does not accept `--db-url`; it uses configured settings. The first invocation with that flag failed with `error: unrecognized arguments: --db-url` and was corrected.
- A dashboard load produced two identical overview requests and one stream request with no failed responses; see `docs/DASHBOARD_PERFORMANCE_REPORT.md`.
- `upcoming_settlements` is empty because the seeded dataset has no future settlement dates; the empty state is verified.
- No migration was added; Alembic baseline remains `2f6a9b1c4d80 (head)`.
- Gemini/RAG, production authentication, Razorpay integration and public deployment remain out of scope.

## Handoff state

Frontend PID `14116` on port `3000`, backend PID `7092` on port `8010`, PostgreSQL on `5432` database `finsight_ai`. Port `8000` PID `22764` is an unrelated service and was not touched. Services were left running and the simulator was stopped. The following Windows browser URLs were opened after hosting: dashboard, transactions, settlements, settings, assistant, API docs, overview, legacy summary and event status.
