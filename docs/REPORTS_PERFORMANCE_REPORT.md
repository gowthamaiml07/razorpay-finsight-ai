# Phase 13 reports performance

Measurements were taken on 2026-11-27 against the running local stack: Next.js production server on port `3000`, FastAPI/uvicorn on port `8010` and PostgreSQL on port `5432`. `scripts/measure_phase13_reports.py` wrote `data/manifests/phase13_reports_performance.json`. Five warm requests were measured per case; values below are p95 wall-clock milliseconds.

| Endpoint case | Avg ms | p95 ms | Max ms |
| --- | ---: | ---: | ---: |
| `GET /templates` | 2064.89 | 2065.13 | 2131.37 |
| `GET /summary` | 2071.09 | 2077.79 | 2087.41 |
| `GET /history` | 2049.99 | 2054.75 | 2066.42 |
| `POST /preview` transaction 90d | 2603.32 | 2587.58 | 2980.25 |
| `GET /{reportId}` | 2066.70 | 2071.47 | 2083.56 |
| `GET /{reportId}/snapshot` | 2058.52 | 2063.05 | 2076.90 |
| `GET /{reportId}/records` | 2050.82 | 2056.12 | 2064.21 |
| `GET /{reportId}/evidence` | 2050.54 | 2062.16 | 2065.73 |
| `GET /{reportId}/audit` | 2062.26 | 2087.87 | 2091.45 |
| `GET /{reportId}/assistant-context` | 2053.67 | 2060.26 | 2062.54 |
| `GET /{reportId}/download` | 2049.27 | 2052.89 | 2076.57 |

The local FastAPI baseline includes about two seconds of request overhead, as documented for Phase 12. Detail endpoints read persisted snapshots and therefore remain stable; the authoritative preview is the most expensive case because it builds the cohort from PostgreSQL on demand. Generation is bounded to two concurrent slots, snapshots are capped at 25,000 rows and schedule ticks are serialized by a process lock.

Safe future optimization would include caching immutable snapshots in memory, SQL-side preview grouping for large cohorts and request-scoped summary reuse. No such optimization was claimed for Phase 13.
