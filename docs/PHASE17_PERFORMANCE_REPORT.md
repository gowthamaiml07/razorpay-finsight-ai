# Phase 17 performance report

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

Evidence: `data/manifests/phase17_reconciliation_performance.json`; verdict `PASS`; simulator stopped. Final medians: page loads `10.97ms`/`4.63ms`; summary `4471.99ms`; trends `4436.54ms`; discrepancies `4639.64ms`; CSV/XLSX/PDF exports `9132.72ms`/`5400.31ms`/`6508.52ms`; single/batch runs `7197.99ms`/`64379.75ms`. Read-only PostgreSQL plan timings were `0.309ms` and `1.308ms`; SSE client latency was `4194.94ms` with `0` pending events. Historical throughput is not computed because stored execution timestamps are second-resolution.
