# Settlement API

Base path: `/api/v1/settlements`. OpenAPI version remains `1.0.0-phase05`; the Phase 08 routes are additive. All data is merchant-scoped on the server.

## Shared query parameters

| Parameter | Values | Notes |
| --- | --- | --- |
| `range` | `today`, `yesterday`, `7d`, `30d`, `90d`, `365d`, `this_month`, `last_month`, `custom` | `custom` requires both dates. |
| `start_date`, `end_date` | `YYYY-MM-DD` | Asia/Kolkata day boundaries, stored as UTC instants; end is exclusive. Same-day start/end is valid. |
| `date_basis` | `settlement_date`, `created_at`, `completed_at` | `completed_at` uses the recorded `updated_at` completion proxy. |
| `status` | `pending`, `processing`, `completed`, `failed` | Settlement status. |
| `search` | string | Matches settlement ID, reference or UTR. |
| `min_amount_paise`, `max_amount_paise` | non-negative integers | Min must be less than or equal to max. |
| `reconciliation_status` | `not_eligible`, `matched`, `payout_shortfall`, `payout_excess`, `insufficient_evidence`, `requires_review` | Exact reconciliation class. |
| `discrepancy` | `none`, `shortfall`, `excess` | Derived from signed discrepancy. |
| `scheduled_status` | `upcoming`, `not_upcoming` | Future scheduled settlement state. |
| `page`, `page_size` | integers | `page_size` capped at 200. |
| `sort_by`, `sort_order` | supported column keys, `asc`/`desc` | Server-side sorting. |
| `granularity` | `day`, `week`, `month` | Trend routes and charts only. |

## Routes

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/summary` | KPIs, metrics, status/reconciliation breakdown and next settlement. |
| `GET` | `/trends` | Date buckets for expected/actual payout, counts, discrepancy, fees/taxes and completion proxy. |
| `GET` | `/explorer` | Filtered, sorted, paginated rows with discrepancy and evidence metadata. |
| `GET` | `/export` | CSV of the exact filtered explorer result set. |
| `GET` | `/{settlement_id}/detail` | Authoritative settlement record and computed discrepancy. |
| `GET` | `/{settlement_id}/breakdown` | Gross, refunds, fees, GST and signed adjustments. |
| `GET` | `/{settlement_id}/transactions` | Transactions allocated to the settlement. |
| `GET` | `/{settlement_id}/refunds` | Refunds deducted from the settlement. |
| `GET` | `/{settlement_id}/adjustments` | Nominal signed adjustments. |
| `GET` | `/{settlement_id}/timeline` | Chronological authoritative events. |
| `GET` | `/{settlement_id}/evidence` | Linked records and committed financial events. |
| `GET` | `/{settlement_id}/discrepancy` | Expected/actual difference and classification. |
| `GET` | `/{settlement_id}/export?scope=breakdown\|transactions` | Scoped CSV export. |

## Response guarantees

- Monetary values are integer paise; ratios are integer basis points.
- Timestamps are timezone-aware; storage is UTC and display defaults to Asia/Kolkata.
- `data_mode` is `synthetic`; simulated records are additionally labelled in row/detail payloads.
- `next_settlement_at` is computed from all future pending/processing settlements, not from filtered rows.
- Evidence rows match either `settlement.id` or `settlement.settlement_reference`.
- CSV numeric cells are plain numeric values; negative values are not apostrophe-prefixed.
- Invalid ranges, unknown sort keys, oversized pages and inverted amounts return standardized errors without internal details.

## Example authoritative URLs

```text
/api/v1/settlements/summary?range=30d&date_basis=settlement_date
/api/v1/settlements/trends?range=30d&granularity=day
/api/v1/settlements/explorer?range=30d&status=completed&reconciliation=matched&page=1&page_size=25&sort_by=settlement_date&sort_order=desc
/api/v1/settlements/explorer?discrepancy=shortfall
/api/v1/settlements/export?range=30d&status=completed
/api/v1/settlements/gen-settlement-00-00195/detail
/api/v1/settlements/gen-settlement-00-00195/evidence
/api/v1/settlements/gen-settlement-00-00195/export?scope=transactions
```
