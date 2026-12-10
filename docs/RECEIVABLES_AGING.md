# Receivables aging

Phase 10 exposes `GET /api/v1/invoices/aging`. Aging figures are database-backed and returned through the versioned invoice API for the server-controlled merchant.

## Aging rules

- Aging buckets are based on the Asia/Kolkata due date; storage is UTC.
- Overdue covers only unpaid/partial invoices past due.
- Paid and cancelled invoices are excluded.
- `date_basis` supports `issued_at`, `due_at` and `updated_at`.
- Summary KPI keys include `outstanding_paise` and `overdue_paise`.
- Derived collection uses linked payment allocations net of linked processed refunds and credit adjustments.
- There is no `collection_status` filter, no `min_outstanding_paise` filter and no `overdue=yes|no|all` filter.

## Controlled overdue scenario

Created on 2026-11-26:

| Scenario | State | Invoice ID | Invoice number |
| --- | --- | --- | --- |
| B | overdue partial | `e9d58f74-8664-45ad-9312-4eb6ce0bb84c` | `INV-P10B-170204-B` |

## Live updates

The frontend uses one `EventSource`. Invoice events invalidate the aging React Query family together with summary, trends, customers, explorer, detail and subview families while preserving URL filters. SSE payloads are change signals only.
