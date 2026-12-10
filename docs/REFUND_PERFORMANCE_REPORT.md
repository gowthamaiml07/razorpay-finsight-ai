# Refund performance report

## Method

Ten sequential samples were measured for each authoritative refund endpoint against the local FastAPI service on port `8010`, using the Phase 11 verification script. Values are wall-clock milliseconds observed on 2026-11-26; this is a local prototype baseline, not a production SLA.

## Results

| Endpoint | p50 ms | p95 ms | max ms |
| --- | ---: | ---: | ---: |
| summary | 243.59 | 394.02 | 394.02 |
| trends | 408.19 | 551.53 | 551.53 |
| reasons | 155.12 | 290.40 | 290.40 |
| failures | 153.53 | 291.76 | 291.76 |
| aging | 152.03 | 292.22 | 292.22 |
| explorer | 141.61 | 280.40 | 280.40 |
| detail | 23.69 | 25.81 | 25.81 |
| timeline | 8.68 | 10.66 | 10.66 |
| financial-impact | 26.12 | 27.98 | 27.98 |
| settlements | 18.71 | 19.78 | 19.78 |
| invoice | 13.68 | 15.42 | 15.42 |
| evidence | 25.51 | 27.78 | 27.78 |
| export | 169.98 | 375.99 | 375.99 |

Worst observed p95: `551.53 ms`, below the `1000 ms` local verification threshold.

## SSE

A committed `refund.created` event was delivered to an SSE client with cursor replay enabled in `2123.97 ms`, below the `5000 ms` local threshold. The same event was subsequently present in the outbox-backed timeline for the created refund.

## Notes

- Query cost is dominated by range analytics; detail sub-resources remain below `30 ms` p95.
- The frontend uses one shared event stream and React Query invalidation rather than independent polling streams.
- No production caching, read replicas or auth overhead were introduced.
