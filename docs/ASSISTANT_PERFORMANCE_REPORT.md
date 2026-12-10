# Phase 21 assistant performance report

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Application version: `1.0.0-phase21`.

## Method

Script: `scripts/measure_phase21_assistant.py`. Final result: `PHASE 21 PERFORMANCE PASS`, 11 measurements. The run was bounded and GET-only: assistant endpoints used 3 iterations and event/simulation/health probes used 2. No mutating assistant call was made and simulator state was not changed.

Sources: `storage/reports/phase21_assistant_performance.json` and `data/manifests/phase21_assistant_performance.json`.

## Measurements (ms)

| Operation | Iterations | p50 | p95 | Max | Mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /assistant/summary` | 3 | 2069.65 | 2097.58 | 2097.58 | 2075.63 |
| `GET /assistant/capabilities` | 3 | 2064.77 | 2091.04 | 2091.04 | 2069.97 |
| `GET /assistant/diagnostics` | 3 | 2055.73 | 2092.88 | 2092.88 | 2066.65 |
| `GET /assistant/activity` | 3 | 2071.47 | 2111.45 | 2111.45 | 2084.60 |
| `GET /assistant/saved` | 3 | 2066.00 | 2093.54 | 2093.54 | 2071.72 |
| `GET /assistant/conversations` | 3 | 2076.28 | 2082.39 | 2082.39 | 2077.20 |
| `GET /events/status` | 2 | 2065.64 | 2152.84 | 2152.84 | 2109.24 |
| `GET /events/metrics` | 2 | 2113.15 | 2150.85 | 2150.85 | 2132.00 |
| `GET /events/recent?limit=5` | 2 | 2074.47 | 2090.56 | 2090.56 | 2082.51 |
| `GET /simulation/status` | 2 | 2097.66 | 2102.05 | 2102.05 | 2099.86 |
| `GET /health` | 2 | 2022.00 | 2061.69 | 2061.69 | 2041.85 |

The roughly two-second local baseline is common across all probes and should not be interpreted as provider generation latency. Diagnostics explicitly separate retrieval and generation timings and state that no provider cost is estimated without authoritative billing data.

## Committed outbox

The final report records `events_published_total=62110`, `events_pending_total=0` and `data_mode=synthetic`. Assistant lifecycle publish latency had 15 samples: p50 `0.009347s`, p95 `0.020866s`, max `0.020866s`, last `0.006368s`.

## Bounded controls not probed by this script

- Conversation memory is limited to the latest 8 eligible messages.
- Per-user request limiter allows 20 requests per 60 seconds.
- Input is bounded by `gemini_max_input_chars`; message content is bounded by schema validation.
- Cancellation uses a process-local in-memory event registry and is best-effort across workers or restarts.
- These controls are implementation limits, not SLA guarantees, and were not benchmarked by the GET-only script.

## Browser evidence

- Targeted regression: 9 passed, 1 skipped.
- Phase 13 responsive regression: 2 passed.
- Final full Playwright run: 292 tests, 244 passed, 48 skipped, 0 failed, 22.6m.
- Phase 21 E2E asserted zero console errors, page errors and failed browser requests, no horizontal overflow, and SSE invalidation preserving the active assistant view.
- Screenshots are stored under `storage/screenshots/phase21/`.

## Boundaries and known limitations

No official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment are implemented. Phase 21 adds no embeddings or vector database. The exact Phase 20 notice remains on Phase 20 surfaces. Phase 14.5 remains `UNVERIFIED` as an unrelated legacy follow-up. Screenshot pixel inspection is not reliable in this environment; DOM assertions and bounded-layout checks were used. Swagger CSP warnings are non-blocking.
