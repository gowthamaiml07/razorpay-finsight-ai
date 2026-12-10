# Phase 14 alerts performance and verification

Phase 14 verification targeted the real local stack: Next.js production server on port `3000`, FastAPI/uvicorn on port `8010` and PostgreSQL on port `5432`. The simulator was stopped before, during and after measurement.

`scripts/measure_phase14_alerts.py` wrote `data/manifests/phase14_alerts_performance.json`.

## Environment

| Field | Value |
| --- | --- |
| Generated at | `2026-11-27T10:23:33.606303+00:00` |
| Python | `3.12.10` |
| Platform | `Windows-11-10.0.26200-SP0` |
| Frontend | `http://localhost:3000` |
| Backend | `http://localhost:8010/api/v1` |
| Read samples | `5` per case |
| Mutation samples | `3` per case |
| Simulation status | `stopped` |
| Alert records | `117` |

## Performance results

All values are wall-clock milliseconds. `p50` and `p95` are taken from actual recorded samples, not estimates.

| Case | Samples | Avg ms | p50 ms | p95 ms | Min ms | Max ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `alerts_page` | 5 | 14.64 | 15.10 | 24.16 | 3.68 | 24.16 |
| `summary` | 5 | 2051.50 | 2052.39 | 2070.27 | 2035.15 | 2070.27 |
| `alerts_list` | 5 | 2072.89 | 2075.06 | 2093.18 | 2045.91 | 2093.18 |
| `trends` | 5 | 2065.44 | 2055.68 | 2090.65 | 2040.19 | 2090.65 |
| `categories` | 5 | 2067.68 | 2067.41 | 2071.54 | 2063.71 | 2071.54 |
| `severity` | 5 | 2062.29 | 2059.79 | 2086.57 | 2044.25 | 2086.57 |
| `rules` | 5 | 2062.93 | 2060.50 | 2070.15 | 2055.84 | 2070.15 |
| `anomalies` | 5 | 2065.73 | 2070.41 | 2077.67 | 2048.00 | 2077.67 |
| `anomaly_summary` | 5 | 2060.70 | 2062.69 | 2071.55 | 2045.68 | 2071.55 |
| `model_status` | 5 | 2049.62 | 2053.09 | 2059.54 | 2031.29 | 2059.54 |
| `model_metrics` | 5 | 2052.56 | 2054.20 | 2069.25 | 2031.42 | 2069.25 |
| `export_csv` | 5 | 2058.03 | 2062.01 | 2095.92 | 2029.06 | 2095.92 |
| `bounded_manual_detection` | 3 | 2119.85 | 2128.12 | 2135.61 | 2095.83 | 2135.61 |
| `bounded_model_train` | 3 | 2387.85 | 2401.49 | 2460.33 | 2301.72 | 2460.33 |
| `alert_detail` | 5 | 2066.57 | 2068.90 | 2082.22 | 2048.66 | 2082.22 |
| `alert_evidence` | 5 | 2067.38 | 2067.34 | 2084.18 | 2055.74 | 2084.18 |
| `alert_timeline` | 5 | 2047.20 | 2044.86 | 2058.09 | 2039.37 | 2058.09 |
| `alert_assistant_context` | 5 | 2060.86 | 2060.05 | 2072.46 | 2045.83 | 2072.46 |

The local FastAPI baseline includes approximately two seconds of request overhead, consistent with earlier phase measurements. Read-heavy cases are stable around `2.0s` to `2.1s`; bounded model training is the slowest measured mutation at `2460.33ms` p95. No caching, query rewrite or other optimization was applied during Phase 14 verification.

## E2E verification

Executed:

```powershell
npx playwright test --config tests/playwright.config.ts tests/e2e/phase14-alerts.spec.ts --reporter=line
```

Actual result after fixes: `22 tests using 1 worker`, `11 passed`, `11 skipped`. The skipped tests are Playwright project-gated duplicates; each unique scenario ran once on desktop and mobile. The full suite also passed with `165 passed`, `31 skipped` and `0 failed`.

Verified scenarios included:

- Authoritative summary, KPIs, charts, priority panel and exact synthetic notice.
- URL-synced tabs, direct URL, refresh and browser back navigation.
- Advanced filters, sorting, URL-driven pagination and CSV download.
- Alert detail, financial evidence, lifecycle actions, review notes, timeline and assistant context.
- Rule configuration PATCH, preview, enable/disable and restoration of original state.
- Anomaly workspace, bounded training, model status, model metrics, score distribution and explanations.
- Detection status and notification center unread/mark-read behavior.
- Committed-outbox SSE invalidation preserving alert filters and `page=2` URL state.
- Empty/error states, mobile layout and in-test `1024x768` tablet layout.
- Console errors, page errors, failed requests and HTTP `>=400` responses were asserted for all tests; the forced error-state response was ignored only through the exact documented route/console patterns.

## Screenshots

All 28 required screenshots were written to `storage/screenshots/phase14/` and verified to exist and be non-empty:

`alerts-desktop.png`, `alerts-mobile.png`, `alerts-tablet.png`, `alerts-kpi-cards.png`, `alerts-priority-panel.png`, `alerts-trend.png`, `alerts-severity-distribution.png`, `alerts-category-breakdown.png`, `alerts-advanced-filters.png`, `alerts-data-table.png`, `alert-detail.png`, `alert-financial-evidence.png`, `alert-lifecycle.png`, `alert-review-notes.png`, `alert-rule-configuration.png`, `alert-rule-testing.png`, `anomaly-detection-workspace.png`, `anomaly-statistical-analysis.png`, `anomaly-model-status.png`, `anomaly-model-evaluation.png`, `anomaly-score-distribution.png`, `anomaly-explanation.png`, `detection-execution-history.png`, `notification-center.png`, `alert-export.png`, `alerts-live-update.png`, `alerts-empty-state.png`, `alerts-error-state.png`.

Visual confirmation was limited to automated DOM/layout assertions and file checks; no manual pixel-level image review is claimed in this report.

## Resolved verification issues

- `withAlertFilters` reset `page` to `1` when a patch omitted `page`. It now uses `page: patch.page ?? 1`, with a unit test covering the fix.
- Simulation stop could deadlock when a transaction-level advisory lock was released by an early commit in lease acquisition. The lock is now acquired after lease/heartbeat/status checks and before sequence capture.
- A `trigger_type="test"` detection could violate the unique alert entity constraint. Test triggers now mark an existing alert notification unread instead of inserting a duplicate alert.
- SSE cleanup after simulation status sync was not reliably idempotent. It is now status-first and time-bounded, with a regression test proving one stream remains.
- A Phase 09 mobile explorer test was flaky because it waited on a `waitForResponse` race under long-suite load. The helper now waits for authoritative UI readiness and retries once if the first load shows a backend error state.

## Limitations

- There is no dedicated detection execution history screen. `detection-execution-history.png` captures the authoritative overview “Last detection” status strip after a bounded detection run.
- UI “Run detection” controls invoke an unbounded `limit_records: 5000` request with `include_ml: true`. E2E and performance runs therefore used bounded API calls: detection with `{ trigger_type: "manual", rule_keys: ["overdue_invoice"], include_ml: false, limit_records: 40 }` and training with `{ limit_records: 80 }`.
- Supervised model metrics remain unavailable because no independent confirmed-fraud labels map to evaluation entities. Unsupervised score distribution, threshold and model status are exposed instead.
- Human visual review of captured screenshots is still recommended.
- Backend health returned `status: ok`. Frontend `/alerts` returned HTTP `200`. The simulator remained stopped at handoff; local services remained running.

## Supporting checks

| Check | Result |
| --- | --- |
| `npm run lint` | Passed |
| `npm run typecheck` | Passed |
| `npm test -- --run` | Passed: 16 files, 119 tests |
| `npm run build` | Passed: Next.js 16.4.6 Turbopack build, 25 static pages |
| Backend Pytest | Passed: 199 tests collected and all passed |
| Full Playwright suite | Passed: 165 passed, 31 skipped, 0 failed |
| Backend health | `status: ok` |
| Frontend `/alerts` | HTTP `200` |
| Simulation status | `stopped` |

## Source artifacts

- `tests/e2e/phase14-alerts.spec.ts`
- `scripts/measure_phase14_alerts.py`
- `data/manifests/phase14_alerts_performance.json`
- `storage/screenshots/phase14/`
