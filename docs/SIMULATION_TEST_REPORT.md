# Simulation test report

This report records the Phase 04 verification already executed in the workspace. It is not a claim of additional test execution during the documentation update.

## Migration and backend

Commands run from `backend`:

```text
backend\.venv\Scripts\python -m alembic upgrade head
upgrade 8c41fbcbafaf -> 1e0d27128472 succeeded

backend\.venv\Scripts\python -m alembic check
No new upgrade operations detected.

backend\.venv\Scripts\python -m pytest -q
30 passed
One known Starlette anyio.abc.BlockingPortal deprecation warning.
```

A final smoke test found and fixed a metrics pool-status parsing bug. `SimulationManager.metrics` now reads pool counters through SQLAlchemy pool methods instead of parsing `pool.status()`, and `test_phase04_metrics_endpoint` covers the endpoint. The smoke test also found a duplicate legacy `/simulation/status` route in `financial.py`; it was removed so the typed route in the simulation router is authoritative and OpenAPI starts without duplicate-operation warnings. The backend suite and Playwright suite were rerun after both fixes.

The new revision is `1e0d27128472_phase04_simulation_engine`, applied on top of `8c41fbcbafaf`.

## Frontend and browser

Commands run from the repository root:

```text
npm run typecheck --prefix frontend
exit 0

npm run lint --prefix frontend
exit 0

npm run build --prefix frontend
exit 0
14 static pages generated

npm run test:e2e
11 passed, 1 skipped
```

The skip is the intentional desktop skip of the mobile-only navigation test. Playwright includes a new simulation control flow at desktop 1440x900 and mobile 390x844.

## Dataset verification

Commands run from the repository root:

```text
backend\.venv\Scripts\python scripts\validate_dataset.py
validation_passed=true
23 checks PASS
report=data/manifests/validation_report.json

backend\.venv\Scripts\python scripts\dataset_statistics.py
transactions=25058
settlements=502
refunds=1507
invoices=2012
adjustments=153
alerts=153
documents=50
anomalies=100
```

## Live backend checks

After restart:

```text
http://localhost:8010/health -> ok
openapi.json version -> 1.0.0-phase04
/api/v1/simulation/status -> stopped, speed 5, phase label "Phase 04 simulation engine"
/api/v1/simulation/metrics -> stopped, db_pool.size 5, circuit closed
```

Additional read endpoints returned data: `/api/v1/simulation/events` total 13097, `/api/v1/simulation/runs` total 3 and `/api/v1/simulation/operations` total 38.

## Screenshots

Playwright captured:

```text
storage/dashboard-desktop.png
storage/dashboard-mobile.png
storage/transactions-desktop.png
storage/transactions-mobile.png
storage/settlements-desktop.png
storage/settlements-mobile.png
storage/simulation-running-desktop.png
storage/simulation-running-mobile.png
storage/simulation-paused-desktop.png
storage/simulation-paused-mobile.png
```

Browser automation verifies behavior and captures screenshots, but it cannot visually inspect screenshot pixels in this environment. Human review of the captured images is still recommended.

## Handoff state

- Final simulator state after E2E: stopped.
- Frontend: PID 17512, port 3000.
- Backend: PID 25968, port 8010.
- PostgreSQL: PID 7464, port 5432.
- Unrelated port 8000 service: PID 22764, untouched.
- Local services were left running.

## Known boundary

Phase 05 SSE/real-time stream and Gemini/RAG remain unimplemented.
