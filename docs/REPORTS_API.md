# Reports API

Base prefix: `/api/v1/reports`. OpenAPI version: `1.0.0-phase13`. All report resources are scoped to the server-selected demo merchant; clients cannot pass a merchant ID.

> Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.

## Templates

`GET /templates` returns 13 deterministic templates from `backend/app/services/report_templates.py`:

| Category | Template IDs |
| --- | --- |
| Summary | `financial_performance_summary`, `merchant_financial_review_report` |
| Payments | `transaction_report`, `payment_method_performance_report`, `failed_payment_analysis_report` |
| Settlements | `settlement_report`, `settlement_discrepancy_report` |
| Refunds | `refund_report` |
| Invoices | `invoice_report`, `accounts_receivable_aging_report` |
| Tax | `processing_fee_report`, `gst_tax_summary_report`, `refund_adjustment_report` |

Each template publishes `date_bases`, `supported_filters`, `available_columns`, `supported_groupings`, `export_formats`, `calculation_definitions`, `known_limitations`, `calculation_version="phase13-v1"` and `synthetic_data_notice`.

## Report configuration

`ReportConfigIn` uses `extra="forbid"` and accepts:

- `template_id` — required known template ID.
- `name`, `description` — optional bounded labels.
- `range_key` — `today`, `yesterday`, `7d`, `30d`, `90d`, `12m`, `this_month`, `previous_month`, `current_quarter`, `previous_quarter`, `current_fy`, `previous_fy`, `custom`.
- `start_date`, `end_date` — `YYYY-MM-DD`, required together for custom ranges, with `start_date < end_date`.
- `financial_year` — `FYYYY-YY`; `quarter` — `Q1`–`Q4`; cannot be combined with ranges or custom dates.
- `date_basis` — must be supported by the selected template.
- `filters` — only template-supported keys plus `search`; amount bounds are non-negative integers and string filters are bounded.
- `columns` — unique supported column keys; an empty list means all template columns.
- `grouping` — `none` or a template-supported grouping.
- `export_format` — `csv`, `xlsx` or `pdf`.
- `include_comparison` — adds an equivalent prior-cohort comparison.
- `idempotency_key` — optional stable key also accepted as the `Idempotency-Key` header during generation.

Validation errors are standardized as `422`/`400` API errors and never leak internals.

## Endpoints

### Catalog and workspace

- `GET /templates` — all templates sorted by name.
- `GET /summary` — report counts, template/configuration/schedule counts, total export bytes and latest report.
- `GET /history` — `page`, `page_size`, `search`, `template_id`, `report_status`, `export_format`, `start_date`, `end_date`, `sort_by`, `sort_order`. Date filters use ISO-8601 timestamps.

### Preview and generation

- `POST /preview` — body `{config, page, page_size}`. Returns authoritative rows, summary, optional comparison, charts, deterministic insights, columns, evidence coverage, limitations and the exact synthetic-data notice. Nothing is persisted.
- `POST /generate` — body `{config, configuration_id?, idempotency_key?}`; optional `Idempotency-Key` header. Returns `202` and a `queued`/`processing` report object. Same-key retries return the original report.
- `POST /{report_id}/retry` — creates a new report from the stored configuration with `retry_of` lineage.
- `DELETE /{report_id}` — deletes the report, storage file, evidence and audit rows.

### Saved configurations

- `GET /configurations` — saved configurations for the merchant.
- `POST /configurations` — body `{name, description, config}`.
- `PATCH /configurations/{configuration_id}` — partial `name`, `description` or validated `config`.
- `DELETE /configurations/{configuration_id}` — removes a saved configuration.

### Schedules

- `GET /schedules` — enabled/disabled schedules with Asia/Kolkata time and next run.
- `POST /schedules` — body `{configuration_id, name, frequency, time_ist, enabled}`; frequency is `daily`, `weekly`, `monthly` or `quarterly`.
- `PATCH /schedules/{schedule_id}` — partial `name`, `frequency`, `time_ist`, `enabled`; changing frequency/time recomputes the next run.
- `POST /schedules/{schedule_id}/run?occurrence_key=...` — manual or automatic occurrence. Duplicate keys return `status="duplicate_prevented"`.
- `GET /schedules/{schedule_id}/runs` — latest 100 schedule runs.

### Generated report detail

- `GET /{report_id}` — metadata, status, totals, checksum and download availability.
- `GET /{report_id}/snapshot` — immutable snapshot with period, source cutoff, summary, comparison, charts, columns, rows, insights, evidence coverage, definitions, limitations and notice. Fails with `409 snapshot_unavailable` before completion.
- `GET /{report_id}/records` — paginated snapshot rows with server-side `search`.
- `GET /{report_id}/evidence` — persisted evidence rows and source links.
- `GET /{report_id}/audit` — queued/processing/completed/failed audit trail.
- `GET /{report_id}/assistant-context` — suggested questions, deterministic context, `ai_status="development_not_configured"` and the exact notice.
- `GET /{report_id}/download` — generated bytes with correct media type, `Content-Disposition`, `Cache-Control: no-store` and `X-Report-Checksum`.

## Lifecycle and events

States are `queued`, `processing`, `completed` and `failed`; `cancelled` is a supported schema value but is not emitted by the demo scheduler. Generation is bounded to two concurrent slots. Startup recovery marks stale queued/processing reports as failed with an explicit audit message. Scheduler ticks run at 30-second intervals with a lock and deterministic occurrence keys.

Committed-outbox events emitted by the report service:

- `report.queued` — report row committed with idempotency and period.
- `report.processing` — claim committed before authoritative row building.
- `report.completed` — snapshot, checksum, evidence and audit committed before publication.
- `report.failed` — failed state and error audit committed before publication.

The frontend also recognizes `report.cancelled` and `report.scheduled` for future producers. SSE payloads are invalidation signals only; report figures are always refetched from authoritative APIs.

## Exports

CSV preserves integer-paise values and escapes non-numeric cells beginning with spreadsheet formula prefixes. XLSX provides formatted headers, stable column widths and wrapped cells. PDF includes merchant, cohort, summary, chart-ready totals, insights, limitations, evidence coverage and an explicit note when large datasets are summarized rather than silently truncated. All formats carry the exact synthetic-data notice.
