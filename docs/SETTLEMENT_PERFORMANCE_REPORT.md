# Settlement performance report

## Method

Measurements were taken locally on Windows with the production frontend on `http://localhost:3000`, backend on `http://localhost:8010` and PostgreSQL on `localhost:5432`. API latency used five sequential `GET` requests per endpoint from Node and includes local HTTP overhead. Browser page load used Playwright Chromium at `1440x900` with `waitUntil: "load"`. SSE event-to-refetch timing patched the existing `EventSource` and `fetch` calls in the page; no second stream was opened.

| Measurement | Result |
| --- | ---: |
| Settlement explorer page load | 960 ms |
| Explorer API avg / p95 / max | 254.6 / 260 / 322 ms |
| Summary API avg / p95 / max | 440.8 / 455 / 500 ms |
| Trends API avg / p95 / max | 234.6 / 239 / 244 ms |
| Detail API avg / p95 / max | 120.6 / 137 / 137 ms |
| Breakdown API avg / p95 / max | 24.2 / 26 / 28 ms |
| Transactions subview API avg / p95 / max | 23.6 / 24 / 28 ms |

The summary endpoint remains the heaviest settlement request because it aggregates KPIs, reconciliation classes and next settlement across the range. It stays below 500 ms locally with a warm database.

## SSE synchronization

| Speed | Relevant SSE event received | Event-to-refetch start avg / p95 / max | Event-to-refetch complete avg / p95 / max | Refetch responses observed |
| --- | --- | --- | --- | --- |
| 1x | yes, `settlement.created` + `anomaly.generated` | 515.33 / 515 / 517 ms | 1131.67 / 1027 / 1342 ms | 3 |
| 2x | yes, `settlement.created` + `anomaly.generated` | 675.5 / 949 / 950 ms | 1507 / 1835 / 2237 ms | 6 |
| 5x | yes, `settlement.created` + `anomaly.generated` | 777.71 / 1224 / 1768 ms | 1496.43 / 1972 / 2300 ms | 7 |

Refetch URLs were the exact explorer, trends and summary query keys for the current URL state. Multiple financial frames in a short window occasionally produced more than one debounced invalidation batch; all were authoritative API refetches and no SSE payload was used as a financial total.

## Controlled simulation deltas

Each run used `max_transactions=12` with a deterministic `settlement_discrepancy` anomaly trigger and was stopped afterward.

| Speed | Events generated | Settlement count | Pending paise before → after | Absolute discrepancy paise |
| --- | ---: | ---: | --- | --- |
| 1x | +12 | 662 → 663 | 32,505,883 → 33,993,793 | 36,702 unchanged |
| 2x | +11 | 663 → 664 | 33,993,793 → 35,802,090 | 36,702 unchanged |
| 5x | +11 | 664 → 665 | 35,802,090 → 38,248,492 | 36,702 unchanged |

Completed count and total settled paise were unchanged because the controlled runs generated pending settlements. `next_settlement_at` remained `null`; settlement dates for generated rows are current-day cycles, not future schedules.

## Stream and pool

- Stream publish latency during the final 5x run: count 101, avg 25.51 ms, p95 62.206 ms, max 180.187 ms.
- Heartbeat latency p95 stayed at 31 ms.
- Pending stream events remained `0`; no connection rejections or drops were observed.
- At the immediate post-5x snapshot the SQLAlchemy pool showed size 5, checked out 6 and overflow 4 while several browser/refetch connections were active. A later settled snapshot showed size 5, checked in 4, checked out 1 and overflow 0, circuit breaker `closed`, failed operations `0`.
- Final simulator state: `stopped`, speed `5`, `total_events_generated=24031`, circuit breaker `closed`.
