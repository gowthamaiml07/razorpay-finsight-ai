# Refund API

Base path: `/api/v1`. All amounts are integer paise. All records are merchant-scoped by the server. Errors use the standardized shape `error`, `message`, `details`.

## Analytics and explorer

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/refunds/summary` | Range-aware refund KPIs and generated-at timestamp |
| GET | `/refunds/trends` | Bucketed processed, pending and captured series |
| GET | `/refunds/reasons` | Processed/refund reason ranking with share basis points |
| GET | `/refunds/failures` | Failure reason counts and attributable amounts |
| GET | `/refunds/aging` | Pending and processed refund age buckets |
| GET | `/refunds/explorer` | Server-side filter, sort and pagination |
| GET | `/refunds/export` | CSV export of the authoritative filtered result |
| GET | `/refunds/eligibility/{payment_id}` | Captured/pending/processed/available amounts and linked invoice/settlement evidence |

Common query parameters include `range`, `start_date`, `end_date`, `date_basis`, `granularity`, `refund_status`, `refund_type`, `reason`, `payment_method`, `payment_id`, `settlement_reference`, `deduction_status`, `min_amount_paise`, `max_amount_paise`, `search`, `sort_by`, `sort_order`, `page` and `page_size`.

## Initiation and lifecycle

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/transactions/{payment_id}/refund-eligibility` | Alternative eligibility surface used by the initiation form |
| GET | `/refunds` | Legacy paginated refund list |
| POST | `/refunds` | Create a synthetic refund with idempotency and reservation validation |
| POST | `/refunds/{refund_id}/process` | Move a pending refund to processed |
| POST | `/refunds/{refund_id}/fail` | Move a pending refund to failed with a recorded reason |

`POST /refunds` accepts `transaction_id`, `refund_reference`, `amount_paise`, `refund_reason`, `refund_status`, `initiated_at`, `processed_at`, `data_source`, `idempotency_key`, `currency`, `refund_type` and optional failure metadata.

## Detail sub-resources

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/refunds/{refund_id}/detail` | Authoritative refund record and relationships |
| GET | `/refunds/{refund_id}/timeline` | Deterministic state history plus persisted outbox events |
| GET | `/refunds/{refund_id}/financial-impact` | Gross, refund, net and rate calculations |
| GET | `/refunds/{refund_id}/settlements` | Derived settlement deduction evidence |
| GET | `/refunds/{refund_id}/invoice` | Invoice allocation and refund impact |
| GET | `/refunds/{refund_id}/evidence` | Linked records, event IDs and duplicate-prevention evidence |

The OpenAPI document is served at `/docs` and `/openapi.json`. The API version is `1.0.0-phase12`.
