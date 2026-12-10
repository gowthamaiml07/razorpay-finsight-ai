# Tax API

Base prefixes: `/api/v1/tax/intelligence` for all Phase 12 endpoints and `/api/v1/tax/compliance` as a hidden compatibility alias excluded from OpenAPI. Responses are merchant-scoped server-side, use integer paise, timezone-aware UTC timestamps and `data_mode: "synthetic"` where an envelope exposes it.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Shared query parameters

| Parameter | Values / rules |
| --- | --- |
| `period` | `YYYY-MM`; cannot be combined with `range`, `start_date` or `end_date` |
| `range` | `today`, `yesterday`, `7d`, `30d`, `90d`, `365d`, `12m`, `this_month`, `last_month`, `custom`; default `30d` |
| `start_date`, `end_date` | ISO dates; both required for custom; `start < end`; maximum span 366 days |
| `date_basis` | `created_at`, `tax_period`, `issued_at`, `captured_at`, `settlement_date`, `processed_at` |
| `granularity` | `day`, `week`, `month`, `quarter`, `year` |
| `financial_year` | `YYYY` or `YYYY-YY`, for example `2025-26`; April–March boundaries in IST |
| `quarter` | `Q1`, `Q2`, `Q3`, `Q4`; requires `financial_year` |
| `reference_type` | `payment_processing_fee`, `merchant_sale`, `invoice` |
| `search` | Up to 120 characters |
| `reference_id` | Exact reference match, up to 80 characters |
| `payment_method`, `invoice_status`, `settlement_id`, `refund_id` | Source-specific filters |
| `min_amount_paise`, `max_amount_paise` | Non-negative bounds with `min <= max` |
| `reconciliation_status` | Exact v2 status filter |
| `data_quality_status` | Exact data-quality status filter |
| `page`, `page_size` | `1..10000` and `1..200`; defaults `1` and `50` |
| `sort_by`, `sort_order` | Stable sort field and `asc`/`desc`, default `created_at`/`desc` |

`financial_year`, `quarter` and `period` cannot be combined with `range` or custom dates. Named ranges use Asia/Kolkata boundaries; `12m` means the last 365 days. Trend granularity is capped to valid buckets.

## Financial-year endpoints

- `GET /financial-years` — available FY keys, labels and April–March UTC/IST boundaries, plus `current_financial_year`.

## Processing-fee and invoice endpoints

- `GET /processing-fees` — grouped fee/GST analysis by payment method, settlement or tax period; includes integer basis-point rates and previous-window metrics.
- `GET /invoice-gst` — eligible `sent`/`paid`/`overdue` invoice GST, taxable value, discounts, rate evidence and source links.
- `GET /gst-rates` — invoice-item rate buckets (`zero`, `missing` or exact `tax_rate_bps`) with integer half-up expected tax.

## Component and adjustment endpoints

- `GET /gst-components` — CGST/SGST/IGST totals and rows by reference type and tax period; `generic_gst_paise` is diagnostic only.
- `GET /settlement-deductions` — settlement header GST, item GST evidence, unallocated GST, refund and signed adjustment totals; header is authoritative.
- `GET /refund-adjustments` — processed refunds with fee/sale/invoice reversals and signed totals.
- `GET /credit-adjustments` — read-only invoice credit adjustments; `tax_effect_inferred` is always `false`.

## Reconciliation, quality and insights

- `GET /reconciliation-v2` — exact statuses `matched`, `difference_detected`, `missing_evidence`, `not_applicable`, `requires_review`.
- `GET /data-quality` — exact statuses `informational`, `data_inconsistency`, `missing_evidence`, `review_required`, `satisfied`, `not_applicable`; integer `readiness_bps`.
- `GET /insights` — deterministic tax/compliance findings with previous-window comparison and source paths.
- `GET /evidence` — authoritative evidence feed with source links to persisted records and committed financial events.

## Review workflow

- `GET /review-note?financial_year=...&tax_period=...` — persisted accountant review note.
- `PUT /review-note` — upsert note/status keyed by merchant, FY and optional period.
- `GET /review-reminders?financial_year=...` — list reminders.
- `POST /review-reminders` — create a reminder with title, FY, optional period, due date and completion state.
- `PATCH /review-reminders/{id}` — update reminder fields.

Note statuses are `not_reviewed`, `under_review`, `reviewed_internally` and `additional_evidence_required`. These are internal workflow states, not statutory approval.

## Reports

- `GET /reports/export?report=...&format=csv|pdf` — report may be `invoice_gst`, `processing_fees`, `settlement_deductions`, `refund_adjustments`, `credit_adjustments`, `reconciliation`, `missing_evidence`, `period_summary` or `accountant_review`. Exports are capped to 200 rows and written to `storage/exports/phase12/`.

## Retained tax-intelligence endpoints

- `GET /summary`, `/trends`, `/breakdown`, `/periods`, `/anomalies`, `/reconciliation`, `/filing-checklist`, `/explorer`, `/export`.
- `GET /records/{record_id}/detail`, `/evidence`, `/linked-source`, `/timeline`, `/adjustments`.
- These endpoints remain for backwards compatibility. `/filing-checklist` is the documented legacy bottleneck; new workspace sections use the SQL-backed endpoints above.

## Errors

Standardized `APIError` responses include `422 validation_error`, `400 invalid_query`, `400 invalid_range`, `400 invalid_financial_year`, `400 invalid_report`, `400 invalid_format`, `503 database_unavailable` and, on the retained explorer, `400 export_too_large` with `details.max_rows = 20000`. Internal database details are never exposed.

## Adjustment side effect

There is no public signed-adjustment creation endpoint. Adjustments are created only when a synthetic refund is processed; retries reuse existing rows via the unique allocation key. Historical records are never regenerated.
