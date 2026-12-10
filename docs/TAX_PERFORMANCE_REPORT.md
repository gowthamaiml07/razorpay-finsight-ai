# Tax performance report

Measurements were taken on 2026-11-27 against the running local stack: Next.js production server on port `3000`, FastAPI/uvicorn on port `8010` and PostgreSQL on port `5432`. `scripts/measure_phase12_tax.py` wrote `data/manifests/phase12_tax_performance.json`. Values below are p95 wall-clock milliseconds from that report.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Retained legacy endpoints

| Endpoint | p95 |
| --- | ---: |
| `/summary?range=365d&date_basis=created_at` | 5097.06 ms |
| `/trends?range=365d&granularity=month` | 5453.09 ms |
| `/breakdown?range=365d` | 5135.58 ms |
| `/reconciliation?range=365d` | 5403.16 ms |
| `/filing-checklist?range=365d` | 11573.57 ms |
| `/explorer?range=365d&page_size=25` | 5062.83 ms |
| `/records/gen-tax-sale-00-00000/detail` | 2612.58 ms |

These endpoints remain for backwards compatibility. `/filing-checklist` is the retained bottleneck.

## SQL-backed workspace endpoints

| Endpoint | p95 |
| --- | ---: |
| `/processing-fees` | 2912.93 ms |
| `/invoice-gst` | 2156.32 ms |
| `/gst-components` | 2176.46 ms |
| `/gst-rates` | 2096.43 ms |
| `/settlement-deductions` | 2113.39 ms |
| `/refund-adjustments` | 2113.58 ms |
| `/credit-adjustments` | 2066.28 ms |
| `/reconciliation-v2` | 2481.76 ms |
| `/data-quality` | 2183.62 ms |
| `/insights` | 2109.86 ms |
| `/evidence` | 2160.96 ms |

## Interpretation

- The local FastAPI baseline contributes roughly two seconds of request overhead, so these numbers are not production latency guarantees.
- New workspace sections are SQL-backed and materially faster than the retained legacy cohort endpoints.
- The workspace still fetches all panels through authoritative APIs over one SSE connection; SSE payloads are change signals only.
- CSV export is capped at 20,000 rows on the retained explorer; report generation forces `page_size=200` for a bounded snapshot.
- Safe future optimization would include request-scoped cohort reuse, SQL-side sort/paginate/export and precomputed filing-checklist inputs. No such optimization was claimed in Phase 12.

## Verification context

Backend Pytest `149 passed, 1 warning in 23.50s`; full Playwright `143 passed, 15 skipped (13.0m)`; frontend unit tests `89` across `12` files; SQL-vs-API verification `36` checks. See `docs/PHASE12_TEST_REPORT.md`.
