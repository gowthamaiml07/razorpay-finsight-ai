# Transaction API

Base path: `/api/v1/transactions`. OpenAPI version remains `1.0.0-phase05`; the Phase 09 routes are additive. All data is merchant-scoped on the server.

## Shared query parameters

| Parameter | Values | Notes |
| --- | --- | --- |
| `range` | `today`, `yesterday`, `7d`, `30d`, `90d`, `365d`, `12m`, `this_month`, `last_month`, `custom` | `custom` requires both dates. |
| `start_date`, `end_date` | `YYYY-MM-DD` | Asia/Kolkata day boundaries, stored as UTC instants; end is exclusive. Same-day start/end is valid. |
| `date_basis` | `created_at`, `captured_at`, `updated_at` | `captured_at` excludes rows without a capture timestamp. |
| `status` | `Created`, `Authorized`, `Captured`, `Failed`, `Partially Refunded`, `Refunded` | Payment status. |
| `payment_method` | `UPI`, `Credit Card`, `Debit Card`, `Net Banking`, `Wallet` | Payment instrument family. |
| `refund_status` | `pending`, `processed`, `failed`, `none` | `none` means no refund row. |
| `settlement_status` | `unsettled`, `allocated`, `pending`, `processing`, `completed`, `failed` | Derived from settlement allocation records. |
| `search` | string | Matches payment ID, order ID or customer reference, up to 120 characters. |
| `min_amount_paise`, `max_amount_paise` | non-negative integers | Min must be less than or equal to max. |
| `failure_category` | `Failure reason not recorded` | Only supported category; no fabricated gateway reason exists. |
| `discrepancy` | `all`, `associated`, `none` | Filters by association with a seeded settlement discrepancy. |
| `page`, `page_size` | integers | `page_size` capped at 200. |
| `sort_by`, `sort_order` | `created_at`, `updated_at`, `captured_at`, `amount_paise`, `fee_paise`, `payment_id`, `id`; `asc`/`desc` | Server-side sorting. |
| `granularity` | `hour`, `day`, `week`, `month` | Trend route and chart only. |

## Routes

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/summary` | KPIs, metrics, status/method/refund/settlement breakdowns. |
| `GET` | `/trends` | Date buckets for count, success/failure, paise and ratios. |
| `GET` | `/payment-methods` | Method-level counts, amounts, rates and fees. |
| `GET` | `/failures` | Failure totals and category/method counts with an explicit limitation note. |
| `GET` | `/explorer` | Filtered, sorted, paginated transaction rows with allocation and discrepancy metadata. |
| `GET` | `/export` | CSV snapshot of the exact filtered result set, capped at 20,000 rows. |
| `GET` | `/{payment_id}/detail` | Authoritative transaction record and derived net fields. |
| `GET` | `/{payment_id}/timeline` | Committed financial events plus authoritative record timestamps. |
| `GET` | `/{payment_id}/breakdown` | Gross, fees, GST, refunds, expected net and unallocated remainder. |
| `GET` | `/{payment_id}/settlements` | Settlement item allocations with links to payout detail. |
| `GET` | `/{payment_id}/refunds` | Refund rows, settlement deduction attribution and remaining refundable amount. |
| `GET` | `/{payment_id}/invoice` | Customer-reference invoice link, contribution and explicit limitation note. |
| `GET` | `/{payment_id}/evidence` | Citation-style evidence rows from persisted tables and events, capped at 100. |

## Response guarantees

- Monetary values are integer paise; ratios are integer basis points.
- Timestamps are timezone-aware; storage is UTC and display defaults to Asia/Kolkata.
- `data_mode` is `synthetic`; simulated records are additionally labelled in row/detail payloads.
- `failure_reason` is always `null`; `failure_category` is `Failure reason not recorded` for failed rows.
- Invoice linkage is by matching `customer_reference`, not a payment-specific invoice field.
- Settlement adjustments are settlement-level and are not attributed to an individual transaction.
- CSV numeric cells are plain numeric values; a leading apostrophe is used only for non-numeric spreadsheet-injection risks.
- Invalid ranges, unknown sort keys, oversized pages, inverted amounts and oversized exports return standardized errors without internal details.
- `GET /api/v1/transactions/{payment_id}` and legacy list/mutation routes remain available and are not replaced by these intelligence routes.

## Example authoritative URLs

```text
/api/v1/transactions/summary?range=30d&date_basis=created_at
/api/v1/transactions/trends?range=7d&granularity=day
/api/v1/transactions/payment-methods?range=30d
/api/v1/transactions/failures?range=30d
/api/v1/transactions/explorer?range=30d&status=Captured&page=1&page_size=25&sort_by=amount_paise&sort_order=desc
/api/v1/transactions/export?range=7d&payment_method=UPI
/api/v1/transactions/sim_pay_90beb499efe8/detail
/api/v1/transactions/sim_pay_90beb499efe8/breakdown
/api/v1/transactions/sim_pay_90beb499efe8/evidence
```
