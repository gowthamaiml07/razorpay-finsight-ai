# Phase 23 backend responsiveness report

Phase 23 is primarily a frontend design-system audit. This report records backend health, regression safety and observed responsiveness; it is not a new throughput benchmark.

## Runtime state

```text
PostgreSQL: 17.12
Database: finsight_ai
Read-only mode: off
Alembic current: a22b1c2d3e4f (head)
Down revision: f21a1b2c3d4e
Backend health: status=ok, version=1.0.0-phase22
Database health: status=ok, ready=true, database=finsight_ai
Database latency: 8ms
Pool size: 5
Simulator: stopped, speed 1, active_run_id=null, circuit breaker closed, failure_count=0
```

Database health was checked through the authenticated API at `2026-12-02T07:42:36.757729Z`.

## Regression verification

```text
Backend Pytest: 284 passed
Financial validator: validation_passed=true
```

The backend suite includes the additive refund-intelligence eligibility regression coverage added during Phase 23. The validator confirmed integer-paise, settlement, invoice, GST, refund-bound, reconciliation, synthetic-labeling, anomaly-ground-truth, document-checksum and merchant-isolation checks.

Validator counts from `data/manifests/validation_report_phase23.json`:

```text
merchants=5
transactions=30429
settlements=1216
settlement_items=23512
settlement_adjustments=401
refunds=2692
invoices=2612
tax_records=44174
alerts=235
documents=99
document_chunks=148
anomalies=100
```

## Availability through browser verification

The full Playwright suite exercised authenticated sessions and all existing module APIs through the Next.js production proxy. The final run reached 258 passes, 52 skips and two transient failures:

- One `/health` request through the frontend proxy returned `500` during a Phase 14 assertion.
- One Phase 19 assistant generation wait timed out after 120 seconds.

Both cases passed on targeted retry. Restarting the frontend and backend together removes stale Next.js proxy upstream sockets after backend restarts.

## Phase 23 backend change

`backend/app/services/refund_intelligence.py` now marks refund eligibility only for `Captured` and `Partially Refunded` transactions with available balance. This aligns eligibility with `backend/app/services/financial.py`, which correctly rejects refunds on `Refunded` transactions. No financial formula, schema or migration was changed.

## Environment transient

One early final backend Pytest attempt encountered a PostgreSQL WAL write failure:

```text
could not write to log file "00000001000000020000005A" ... Invalid argument
database system is in recovery mode
```

PostgreSQL recovered and reported accepting connections. A serial rerun of the full backend suite passed `284` tests with only two known warnings. The failure is recorded as local storage/WAL resource contention, not an application assertion failure.

## Boundaries

- No Phase 23 load, soak or concurrency benchmark was performed.
- Existing endpoint latency reports remain the authoritative performance evidence for their phases.
- The simulator stayed stopped and no synthetic financial mutation was used for this report.
- No production authentication hardening, real gateway/bank operation, official filing or public deployment was introduced.
