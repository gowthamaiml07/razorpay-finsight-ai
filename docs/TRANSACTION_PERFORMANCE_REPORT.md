# Transaction performance report

## Method

Measurements were taken locally on Windows with the production frontend on `http://localhost:3000`, backend on `http://localhost:8010` and PostgreSQL on `localhost:5432`. API latency used five sequential `GET` requests per endpoint with PowerShell `Invoke-RestMethod` and includes local HTTP overhead. The detail payment used `sim_pay_90beb499efe8`.

| Measurement | Avg ms | p95 ms | Max ms |
| --- | ---: | ---: | ---: |
| `/transactions/trends?range=30d` | 32.1 | 38.8 | 38.8 |
| `/transactions/explorer?range=30d&page_size=25` | 81.2 | 92.5 | 92.5 |
| `/transactions/{payment_id}/detail` | 21.5 | 24.6 | 24.6 |
| `/transactions/{payment_id}/breakdown` | 13.8 | 14.4 | 14.4 |
| `/transactions/{payment_id}/settlements` | 13.8 | 14.2 | 14.2 |
| `/transactions/{payment_id}/refunds` | 14.0 | 14.7 | 14.7 |
| `/transactions/{payment_id}/invoice` | 11.0 | 14.3 | 14.3 |
| `/transactions/{payment_id}/evidence` | 25.9 | 27.4 | 27.4 |
| `/transactions/summary?range=30d` | 6037.8 | 8289.2 | 8289.2 |
| `/transactions/payment-methods?range=30d` | 4220.5 | 4489.1 | 4489.1 |
| `/transactions/failures?range=30d` | 4166.3 | 4264.6 | 4264.6 |

The three range-aggregation endpoints are materially slower than the row/detail endpoints because they build per-record allocation, refund and settlement context for the whole selected window before aggregating. This is a known Phase 09 performance limitation; React Query caching prevents repeated requests for the same URL, but the first load remains slow on the local dataset. Bulk loading/indexed aggregates are recommended before treating the prototype as production-ready. No endpoint returned an error during these measurements.

## Browser timings from the full E2E run

| Browser check | Result |
| --- | ---: |
| Explorer loads authoritative KPIs, analytics, rows and one shared stream | 13.6–15.9 s |
| Filter/date-basis URL round trip | 12.9–14.2 s |
| Sorting/pagination/analytics filter persistence | 45.1–48.7 s |
| Detail direct URL, refresh, tabs, evidence and back | 19.0–19.5 s |
| CSV export | 22.1–22.8 s |
| Live feed display pause | 12.9–13.6 s |
| Responsive no-overflow check | 12.9–13.1 s |

These durations include multiple authoritative waits, body interaction and response polling inside Playwright; they are not single-page load timings. No horizontal overflow was observed at desktop, mobile or tablet widths.

## SSE synchronization

Phase 09 did not add a second instrumented event-to-refetch timing harness. The existing Phase 05 instrumentation and E2E assertions were preserved: one EventSource, authoritative refetch after debounce, cursor replay without duplicate rows, multi-tab synchronization, filtered-view indicators and fallback polling after stream failure. `docs/LIVE_PAYMENT_FEED.md` describes the invalidation contract.

## Controlled simulation deltas

The controlled run used `max_transactions=20`, changed speed through `PUT /api/v1/simulation/config`, exercised pause/resume, and was stopped afterward. Cumulative counters include earlier controlled E2E activity in the same local database.

| Snapshot | Status | Speed | Interval ms | Events | Transactions | Captured | Gross paise |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | stopped | 5 | 1100 | 24715 | 3533 | 3011 | 1,439,051,800 |
| 1x | running | 1 | 5500 | 24777 | 3551 | 3026 | 1,445,019,700 |
| 2x | running | 2 | 2750 | 24810 | 3558 | 3032 | 1,447,026,600 |
| 5x | running | 5 | 1100 | 24839 | 3561 | 3034 | 1,447,763,500 |
| Paused | paused | 5 | 1100 | 24843 | 3561 | 3034 | 1,447,763,500 |
| Resumed | running | 5 | 1100 | 24847 | 3561 | 3034 | 1,447,763,500 |
| Final | stopped | 5 | 1100 | 24848 | 3561 | 3034 | 1,447,763,500 |

Speed changes were confirmed by the API-reported interval (`5500`, `2750`, `1100` ms). Pause/resume behavior was confirmed by status transitions; captured totals remained stable after resume until the later stop snapshot showed the final committed counts.

## Stream and pool

- Final simulator state: `stopped`, speed `5`, circuit breaker `closed`, `total_events_generated=24848`.
- No failed simulation operations were reported in the final controlled snapshot.
- SQLAlchemy pool and stream publish-latency instrumentation were not added for Phase 09, so no new p95 figures are claimed here.
