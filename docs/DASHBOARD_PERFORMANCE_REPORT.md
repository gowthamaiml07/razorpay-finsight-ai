# Dashboard performance report

## Method

Measurements were taken locally against the Phase 07 build with PostgreSQL, backend on port `8010` and frontend on port `3000`. Five sequential requests were timed per named range against `GET /api/v1/dashboard/overview`. Browser request counts were measured by loading `http://localhost:3000/dashboard`, waiting for network idle/settle, and inspecting requests to the backend.

Environment notes: this is a local development workstation, not a production benchmark. The first `today` request was a cold aggregation and was materially slower than subsequent calls.

## Overview endpoint samples

| Range | Min | Max | Average | Response bytes | Trend points | Insights | Health checks | Recent transactions | Upcoming settlements |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `today` | 98.0 ms | 2369.4 ms | 559.0 ms | 12,313 | 18 | 5 | 5 | 8 | 0 |
| `7d` | 89.7 ms | 104.2 ms | 99.0 ms | 10,744 | 8 | 5 | 5 | 8 | 0 |
| `30d` | 87.4 ms | 90.5 ms | 88.8 ms | 14,542 | 31 | 5 | 5 | 8 | 0 |
| `90d` | 100.6 ms | 110.9 ms | 104.8 ms | 12,109 | 14 | 5 | 5 | 8 | 0 |
| `365d` | 130.5 ms | 143.7 ms | 135.0 ms | 12,043 | 13 | 5 | 5 | 8 | 0 |
| `this_month` | 85.9 ms | 91.4 ms | 88.3 ms | 13,383 | 24 | 5 | 5 | 8 | 0 |
| `last_month` | 75.0 ms | 79.7 ms | 76.6 ms | 14,539 | 32 | 5 | 5 | 8 | 0 |

Warm responses are consistently below 150 ms in this environment. The cold `today` outlier is retained in the report rather than discarded.

## Browser request behavior

A dashboard load produced:

- `overviewRequests: 2`
- `streamRequests: 1`
- `failedResponses: []`

Both overview requests were identical:

```text
http://localhost:8010/api/v1/dashboard/overview?range=30d&granularity=auto&limit=8
```

They occurred approximately 368 ms apart. The extra refetch is consistent with the existing authoritative synchronization path after stream state settles; it is not a second SSE connection, and no failed responses were observed. Playwright also verifies that the dashboard opens exactly one event stream with SSE headers.

## Design choices affecting performance

- One endpoint returns all dashboard sections, avoiding seven separate range queries.
- Grouped SQL is used for trend and breakdowns instead of per-record Python aggregation.
- Trend buckets are zero-filled in a bounded loop capped at 400 points.
- Auto granularity coarsens long ranges before querying.
- `limit` clamps recent lists to `1..50`.
- React Query caches per exact parameter key and refetches only after debounced invalidation.
- The live feed pauses rendering updates locally without stopping the SSE connection or changing financial totals.

## Data artifact note

`upcoming_settlements` was `0` for all measured ranges because the seeded dataset has no future settlement dates relative to the measurement date. The UI has an explicit empty state for this case; it is not a failed request.
