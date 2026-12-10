# Refund analytics

Phase 11 analytics are derived from the same PostgreSQL refund cohort used by the explorer and exports.

## Available views

- Summary KPIs: processed amount/count, pending amount/count and refund rate.
- Metrics: full/partial counts, average processed amount, average processing duration, unique refunded payments, settlement deduction counts, unallocated deduction counts, net captured revenue and failure counts.
- Trends: bucketed processed/pending/captured amounts with configurable granularity and series filters.
- Reasons: processed refund amounts and counts by reason with share basis points.
- Failures: failed refund amounts, counts and reasons.
- Aging: pending and processed refund age buckets.
- Explorer and CSV export: authoritative filtered rows with server-side sorting and pagination.

## State and freshness

Range, date basis, rate basis, filters, sort, page size and pagination are serialized into the URL. The workspace uses one SSE connection to invalidate matching React Query keys while preserving the current URL state. `data_freshness_at` makes the authoritative snapshot timestamp visible.

## Determinism

No analytics endpoint generates independent random totals. Every figure is computed from merchant-scoped refund and transaction rows, and simulated records are labelled with their data source.
