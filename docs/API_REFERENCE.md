# API reference

Base path: `/api/v1`. Interactive docs: `/docs`. Live backend health version: `1.0.0-phase21`. All financial data is scoped server-side to the seeded demo merchant; clients cannot select a merchant with a header or query parameter.

Phase 19 AI surfaces carry exactly: `Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.`

Phase 20 knowledge/RAG surfaces carry exactly: `Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.`

Phase 21 assistant surfaces carry exactly: `Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.`

## Knowledge indexing and grounded RAG

Phase 20 adds `/api/v1/knowledge` and `/api/v1/rag`. Indexing, retrieval, generation and evaluation are merchant-scoped and read-only against authoritative financial records. The answer lookup endpoint returns `{notice, request_id, available, answer}` with HTTP 200 for retrieval-only requests.

- `GET /knowledge/summary`, `/knowledge/sources`, `/knowledge/sources/{source_id}`, `/knowledge/sources/{source_id}/chunks` — knowledge index reads.
- `POST /knowledge/index/run`, `/knowledge/sources/{source_id}/index|reindex|exclude`, `/knowledge/jobs/{job_id}/retry|cancel` — bounded indexing controls.
- `GET /knowledge/jobs`, `/knowledge/embeddings/status`, `/knowledge/diagnostics`, `/knowledge/worker/status` — job and embedding diagnostics.
- `POST /rag/retrieve`, `POST /rag/query` — evidence retrieval and grounded answer generation.
- `GET /rag/requests`, `/rag/requests/{request_id}`, `/rag/requests/{request_id}/evidence`, `/rag/requests/{request_id}/answer` — request history and answer lookup.
- `GET /rag/capabilities`, `/rag/diagnostics`, `/rag/dataset` — capability, diagnostic and evaluation dataset metadata.
- `GET /rag/evaluation/runs`, `POST /rag/evaluation/run`, `GET /rag/evaluation/runs/{run_id}`, `GET /rag/evaluation/runs/{run_id}/cases` — deterministic evaluation.

Detailed permissions and behavior are in `docs/PHASE20_API_REFERENCE.md`.

## Advanced conversational assistant

Phase 21 adds `/api/v1/assistant`. Conversations, messages, feedback, saved responses and audit events are merchant-scoped and persisted in PostgreSQL. The assistant reuses the Phase 19 Gemini gateway and Phase 20 retrieval; it never mutates authoritative financial records.

- `GET /assistant/capabilities`, `/assistant/summary`, `/assistant/diagnostics`, `/assistant/activity`, `/assistant/saved` — metadata, review and audit reads.
- `GET|POST /assistant/conversations`, `GET|PATCH|DELETE /assistant/conversations/{conversation_id}` — persistent conversation lifecycle.
- `GET /assistant/conversations/{conversation_id}/messages`, `POST /assistant/conversations/{conversation_id}/messages|stream` — cursor-paged history, synchronous generation and provider streaming.
- `POST /assistant/requests/{request_id}/cancel` — process-local in-memory cancellation.
- `POST /assistant/messages/{message_id}/feedback|save|regenerate` — review controls and versioned regeneration.
- `GET /assistant/messages/{message_id}/evidence`, `GET /assistant/conversations/{conversation_id}/export` — citations and Markdown/JSON export.

Detailed permissions, schemas, stage frames and bounds are in `docs/ASSISTANT_API_REFERENCE.md`.

## Hallucination guard (`/api/v1/guard`)

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

Phase 22 adds a merchant-scoped, deterministic validation layer over structured assistant, RAG, AI and manual responses. It does not generate answers, retrieve new evidence, compute new authoritative totals or modify financial records. Merchant context is server-controlled; CSRF/origin checks apply to writes.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/guard/status` | Version, notice, configuration and provider-integration points. |
| `GET` | `/api/v1/guard/capabilities` | Sources, claim types, decision literals and limitations. |
| `GET` | `/api/v1/guard/policies` | Active policy version and immutable rule statements. |
| `GET` | `/api/v1/guard/summary` | Range-aware guard rollups and trend buckets. |
| `GET` | `/api/v1/guard/analytics` | Decisions, issue codes, claim statuses and limitations. |
| `GET` | `/api/v1/guard/validations` | Server-side validation explorer with filters and pagination. |
| `GET` | `/api/v1/guard/validation/{validation_id}` | Full validation with claims, citations, conflicts, repaired response and metrics. |
| `GET` | `/api/v1/guard/validation/{validation_id}/evidence` | Evidence timeline and outbox publication state. |
| `GET` | `/api/v1/guard/validation/{validation_id}/assistant-context` | Bounded assistant-ready context with citations and the notice. |
| `GET` | `/api/v1/guard/validations/export.csv` | CSV export; every row includes the exact Phase 22 notice. |
| `GET` | `/api/v1/guard/evaluation/dataset` | Dataset metadata or deterministic cases with checksum. |
| `GET` | `/api/v1/guard/evaluation/runs` | Persisted evaluation history. |
| `GET` | `/api/v1/guard/evaluation/run/{run_id}` | Evaluation checkpoint metrics and per-case results. |
| `GET` | `/api/v1/guard/diagnostics` | Guard version, policy version, surfaces and limitations. |
| `POST` | `/api/v1/guard/validate` | Validate structured output without calling Gemini; requires `guard:use`. |
| `POST` | `/api/v1/guard/evaluation/run` | Bounded deterministic evaluation of stored or supplied cases; requires `guard:use`. |
| `PATCH` | `/api/v1/guard/policies` | Create a new active policy version with bounded limits; requires `guard:manage`. |

Authoritative monetary values are integer paise. Immutable rules include integer-paise exactness, INR currency integrity, no cross-merchant evidence, citation relevance, no double counting, no fabricated records, prompt-injection containment and authoritative calculation primacy. See `docs/GUARD_API_REFERENCE.md` for schemas, query parameters, status codes and export headers.

## Health and metadata

- `GET /health` — unversioned root health.
- `GET /api/v1/health` — versioned health.
- `GET /api/v1/health/database` — PostgreSQL readiness, latency and pool size.
- `GET /api/v1/config` — safe runtime flags and model names; never includes secrets.
- `GET /api/v1/merchant` — current merchant profile.
- `GET /api/v1/settings` — timezone, currency and preferences.
- `GET /api/v1/simulation/status` — current lifecycle, speed, counters and supported event types.
- `GET /api/v1/metrics?range=today|7d|30d|90d|365d` — authoritative cross-page KPI counts and paise totals.

## Gemini financial intelligence

Phase 19 adds backend-only AI endpoints under `/api/v1/ai`. Generated explanations are non-authoritative; integer-paise traces and evidence come from PostgreSQL. Every AI response includes the exact Phase 19 notice.

- `GET /api/v1/ai/status` — provider readiness, model, SDK version, capability flags and `mfa_available=false`.
- `GET /api/v1/ai/models` — discovered Gemini models and inferred capabilities.
- `GET /api/v1/ai/capabilities` — enabled and explicitly unsupported capabilities.
- `GET /api/v1/ai/config` — merchant configuration and effective source.
- `PATCH /api/v1/ai/config` — validated configuration update with audit and committed event.
- `POST /api/v1/ai/test-connection` — harmless structured provider probe.
- `GET /api/v1/ai/tools` — 15 read-only tool definitions and calculation version.
- `POST /api/v1/ai/generate` — evidence-grounded structured explanation with claims, trace and evidence.
- `POST /api/v1/ai/stream` — SSE `started`/`delta`/`completed`/`error` frames with numeric redaction.
- `POST /api/v1/ai/requests/{request_id}/cancel` — cancellation for active streams.
- `GET /api/v1/ai/requests` and `/requests/{request_id}` — merchant request history and tool executions.
- `GET /api/v1/ai/usage?days=1..365` and `/usage/trends?days=1..365` — persisted usage and breakdowns.
- `GET /api/v1/ai/diagnostics` — limits, rate buckets, cache, concurrency, errors and privacy.
- `POST /api/v1/ai/documents/{document_id}/analyze` — review-only document candidate extraction.

Full contract: `docs/GEMINI_API_REFERENCE.md`, `docs/AI_GATEWAY_ARCHITECTURE.md` and `docs/AI_SECURITY_REPORT.md`.

## Financial reads

All list endpoints accept `page`, `page_size`, `search`, `status`, `start_date`, `end_date`, `payment_method`, `sort_by` and `sort_order` where applicable. `page_size` is capped at 200.

- `GET /api/v1/transactions`
- `GET /api/v1/transactions/{transaction_id}`
- Phase 09 transaction investigation routes complement, but do not replace, these legacy transaction list/detail reads.
- `GET /api/v1/settlements`
- `GET /api/v1/settlements/{settlement_id}`
- `GET /api/v1/settlements/{settlement_id}/items`
- `GET /api/v1/refunds`
- `GET /api/v1/refunds/{refund_id}`
- `GET /api/v1/invoices`
- `GET /api/v1/invoices/{invoice_id}`
- `GET /api/v1/tax/records`
- `GET /api/v1/tax/records/{record_id}`
- `GET /api/v1/alerts`
- `GET /api/v1/alerts/{alert_id}`
- `GET /api/v1/reports`
- `GET /api/v1/documents`

## Settlement Explorer

Phase 08 adds authoritative settlement investigation routes under `/api/v1/settlements`. They complement, but do not replace, the legacy settlement list/detail routes above. All list, summary, trend and export routes accept `range=today|yesterday|7d|30d|90d|365d|this_month|last_month|custom`, `start_date`, `end_date`, `date_basis=settlement_date|created_at|completed_at`, `status`, `search`, `min_amount_paise`, `max_amount_paise`, `reconciliation_status`, `discrepancy=none|shortfall|excess`, `scheduled_status=upcoming|not_upcoming`, `page`, `page_size` and `sort_by`/`sort_order` where applicable. `page_size` is capped at 200; custom dates require both values and use Asia/Kolkata boundaries.

- `GET /api/v1/settlements/summary` — integer-paise KPIs, reconciliation counts, net/absolute discrepancy and next settlement across all future pending/processing records.
- `GET /api/v1/settlements/trends?granularity=day|week|month` — payout, count, discrepancy, fee/tax and completion-proxy buckets.
- `GET /api/v1/settlements/explorer` — server-side filtered, sorted and paginated settlement rows with discrepancy classification.
- `GET /api/v1/settlements/export` — CSV snapshot of the exact filtered result set.
- `GET /api/v1/settlements/{settlement_id}/detail` — authoritative payout record and computed discrepancy.
- `GET /api/v1/settlements/{settlement_id}/breakdown` — gross, refunds, fees, GST and signed adjustments.
- `GET /api/v1/settlements/{settlement_id}/transactions`, `/refunds`, `/adjustments`, `/timeline`, `/evidence`, `/discrepancy` — investigation subviews.
- `GET /api/v1/settlements/{settlement_id}/export?scope=breakdown|transactions` — scoped CSV export.

Completed-at filtering uses the settlement's recorded `updated_at` completion proxy and is labelled as such in the UI; it is not a bank confirmation timestamp. Full contract and formulas are in `docs/SETTLEMENT_API.md` and `docs/SETTLEMENT_CALCULATION_RULES.md`.

## Transactions Explorer

Phase 09 adds authoritative payment investigation routes under `/api/v1/transactions`. They complement, but do not replace, the legacy transaction list/detail/mutation routes. List, summary, trend and export routes accept `range=today|yesterday|7d|30d|90d|365d|12m|this_month|last_month|custom`, `start_date`, `end_date`, `date_basis=created_at|captured_at|updated_at`, `status`, `payment_method`, `refund_status`, `settlement_status`, `search`, `min_amount_paise`, `max_amount_paise`, `failure_category`, `discrepancy=all|associated|none`, `page`, `page_size`, `sort_by`, `sort_order` and `granularity` where applicable. `page_size` is capped at 200; custom dates require both values and use Asia/Kolkata boundaries.

- `GET /api/v1/transactions/summary` — integer-paise KPIs and status/method/refund/settlement breakdowns.
- `GET /api/v1/transactions/trends` — count, amount, rate, fee, GST and refund buckets.
- `GET /api/v1/transactions/payment-methods` — method-level success, amount and fee analytics.
- `GET /api/v1/transactions/failures` — failure counts and method distribution with an explicit limitation note.
- `GET /api/v1/transactions/explorer` — filtered, sorted, paginated rows with allocation and discrepancy metadata.
- `GET /api/v1/transactions/export` — CSV snapshot of the exact filtered result set, capped at 20,000 rows.
- `GET /api/v1/transactions/{payment_id}/detail`, `/timeline`, `/breakdown`, `/settlements`, `/refunds`, `/invoice`, `/evidence` — investigation subviews.

Failure reasons are not persisted: `failure_reason` is `null` and the only category is `Failure reason not recorded`. Invoices are linked only through matching `customer_reference`; settlement adjustments stay at settlement level. Full contract and formulas are in `docs/TRANSACTION_API.md` and `docs/PAYMENT_METRIC_DEFINITIONS.md`.

## Dashboard

- `GET /api/v1/dashboard/overview?range=today|yesterday|7d|30d|90d|365d|this_month|last_month|custom&start_date=&end_date=&granularity=auto|hour|day|week|month&limit=8` — authoritative single request for dashboard KPIs, trend, breakdowns, deductions, recent records, deterministic insights and health checks.
- `GET /api/v1/dashboard/summary?range=today|7d|30d|90d|365d` — legacy compatibility route; not used by the Phase 07 dashboard.
- `GET /api/v1/dashboard/activity?range=today|7d|30d|90d|365d` — legacy compatibility route; not used by the Phase 07 dashboard.
- `GET /api/v1/tax/summary?period=YYYY-MM`

The overview endpoint requires both dates for `custom`, rejects named ranges combined with custom dates, enforces `start_date <= end_date`, caps custom spans at 366 days, clamps `limit` to `1..50`, and returns integer paise, integer basis points and UTC timestamps. Granularity `auto` uses hour/day/week/month thresholds and coarsens to stay under 400 trend points. Full contract and formulas are in `docs/DASHBOARD_API.md` and `docs/DASHBOARD_METRIC_DEFINITIONS.md`.

`period_days=1|7|30|90|365` remains supported on legacy routes for backward compatibility. When `range` is supplied it overrides `period_days`; `today` starts at Asia/Kolkata midnight. Dashboard and metrics responses expose integer paise, timezone-aware timestamps and `data_mode: synthetic`.

## Simulation engine

All simulation routes live under `/api/v1/simulation`:

- `GET /status` — lifecycle state, speed, counters, worker, circuit breaker and phase label.
- `POST /start`, `POST /pause`, `POST /resume`, `POST /stop` — lifecycle control.
- `PUT /config` — apply speed `1`, `2` or `5`.
- `POST /anomaly/trigger` — queue a deterministic development anomaly.
- `GET /metrics`, `GET /events`, `GET /runs`, `GET /operations` — operational reads.

State-changing routes depend on `require_local_simulation_control` and are available only to local development clients. Merchant context remains server-controlled. Generated financial events use the schema in `docs/SIMULATION_EVENT_SCHEMA.md`; request and response details are in `docs/SIMULATION_API.md`.

Phase 05 adds `/api/v1/events/stream`, `/recent`, `/status` and `/metrics`. Frame shapes, cursors and resync reasons are documented in `docs/EVENT_STREAM_API.md`; the delivery path is documented in `docs/SSE_ARCHITECTURE.md`.

## Mutations

- `POST /api/v1/transactions`
- `POST /api/v1/transactions/{transaction_id}/status`
- `POST /api/v1/settlements`
- `POST /api/v1/settlements/{settlement_id}/items`
- `POST /api/v1/settlements/{settlement_id}/status`
- `POST /api/v1/refunds`
- `POST /api/v1/refunds/{refund_id}/status`
- `POST /api/v1/invoices`
- `POST /api/v1/tax/records`
- `POST /api/v1/alerts`

Mutations validate status transitions, money values, refund limits and settlement arithmetic. Successful financial mutations write an event and an outbox row in the same transaction.

## Error format

Errors use a consistent shape:

```json
{
  "error": "refund_exceeds_captured_amount",
  "message": "Refunds cannot exceed the captured transaction amount.",
  "details": {}
}
```

Validation errors use `validation_error` with status `422`. Unavailable database access returns `database_unavailable` with status `503` and does not expose connection details.

## Invoice workspace

Phase 10 adds authoritative invoice investigation and document routes under `/api/v1/invoices`. They complement, but do not replace, the legacy invoice list/detail reads above. List, summary, trend, aging, customer, explorer and export routes accept `range=today|yesterday|7d|30d|90d|365d|12m|this_month|last_month|custom`, `start_date`, `end_date`, `date_basis=issued_at|due_at|updated_at`, `search`, `customer_reference`, `invoice_number`, `status=draft|issued|sent|paid|overdue|cancelled`, `min_amount_paise`, `max_amount_paise`, `page`, `page_size`, `sort_by`, `sort_order` and `granularity=hour|day|week|month` where applicable. `page_size` is capped at `200`; custom dates require both values and use Asia/Kolkata boundaries.

- `GET /api/v1/invoices/summary` — integer-paise KPIs and lifecycle breakdowns.
- `GET /api/v1/invoices/trends` — invoice count, collection, outstanding and rate buckets.
- `GET /api/v1/invoices/aging` — outstanding and overdue aging buckets.
- `GET /api/v1/invoices/customers` — customer-level invoice and collection aggregation.
- `GET /api/v1/invoices/explorer` — server-side filtered, sorted and paginated invoice rows.
- `GET /api/v1/invoices/export` — CSV snapshot of the exact filtered result set.
- `GET /api/v1/invoices/{invoice_id}/detail`, `/line-items`, `/payments`, `/timeline`, `/evidence`, `/reminders` — investigation subviews.
- `GET /api/v1/invoices/{invoice_id}/pdf` — deterministic invoice PDF.

Summary KPI keys are `total_invoices`, `billed_paise`, `collected_paise`, `outstanding_paise` and `overdue_paise`. Summary metric keys are `paid_invoices`, `issued_invoices`, `overdue_invoices`, `cancelled_invoices`, `collection_rate_bps` and `average_invoice_paise`. The Phase 10 contract has no `collection_status`, `min_outstanding_paise` or `overdue=yes|no|all` filter.

Phase 10 mutations add `POST /api/v1/invoices`, `PATCH /api/v1/invoices/{invoice_id}`, `POST /api/v1/invoices/{invoice_id}/issue`, `POST /api/v1/invoices/{invoice_id}/cancel`, `POST /api/v1/invoices/{invoice_id}/reminders` and `POST /api/v1/invoices/{invoice_id}/simulate-payment`. Reminder and simulated-payment/local-credit controls use the local-development boundary; merchant context remains server-controlled. PDF generation uses `reportlab==4.4.4`, with `pillow 13.0.0` present as a dependency. Measured latency is in `docs/INVOICE_PERFORMANCE_REPORT.md`.

## Refund workspace

Phase 11 adds authoritative refund investigation and synthetic lifecycle routes under `/api/v1/refunds`. They complement, but do not replace, the legacy refund list/detail/mutation reads above. Summary, analytics, explorer and export routes accept `range=today|yesterday|7d|30d|90d|365d|12m|this_month|last_month|custom`, `start_date`, `end_date`, `date_basis=created_at|initiated_at|processed_at`, `refund_status=pending|processed|failed`, `refund_type=full|partial`, `reason`, `payment_method`, `payment_id`, `settlement_reference`, `deduction_status`, `min_amount_paise`, `max_amount_paise`, `page`, `page_size`, `sort_by`, `sort_order` and `granularity=hour|day|week|month` where applicable.

- `GET /api/v1/refunds/summary` — range-aware integer-paise refund KPIs and refund rate.
- `GET /api/v1/refunds/trends`, `/reasons`, `/failures`, `/aging` — deterministic refund analytics.
- `GET /api/v1/refunds/explorer` — filtered, sorted, paginated refund rows.
- `GET /api/v1/refunds/export` — CSV snapshot of the exact filtered result.
- `GET /api/v1/refunds/eligibility/{payment_id}` — captured, processed, pending and available amounts plus linked evidence.
- `GET /api/v1/refunds/{refund_id}/detail`, `/timeline`, `/financial-impact`, `/settlements`, `/invoice`, `/evidence` — investigation subviews.
- `POST /api/v1/refunds`, `POST /api/v1/refunds/{refund_id}/process`, `POST /api/v1/refunds/{refund_id}/fail` — synthetic initiation and safe lifecycle transitions.

Initiation enforces merchant-scoped idempotency keys and SHA-256 request hashes, integer-paise full/partial validation, captured-status eligibility and pending reservations. Settlement deductions are derived from `settlement_items.refund_paise`; invoice refund impact uses sequential allocation. Full contract and formulas are in `docs/REFUND_API.md`, `docs/REFUND_CALCULATION_RULES.md` and `docs/REFUND_LIFECYCLE.md`. Measured latency is in `docs/REFUND_PERFORMANCE_REPORT.md`.

## Tax and compliance intelligence

Phase 12 adds authoritative SQL-backed tax routes under `/api/v1/tax/intelligence`, with a hidden compatibility alias prefix `/api/v1/tax/compliance/...` excluded from OpenAPI. They complement, but do not replace, the legacy `/api/v1/tax/records` and `/api/v1/tax/summary` reads.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

Analytic, explorer and export routes accept `period=YYYY-MM`, `range=today|yesterday|7d|30d|90d|365d|12m|this_month|last_month|custom`, `start_date`, `end_date`, `date_basis=created_at|tax_period|issued_at|captured_at|settlement_date|processed_at`, `granularity=day|week|month|quarter|year`, `financial_year=YYYY|YYYY-YY`, `quarter=Q1|Q2|Q3|Q4`, `reference_type=payment_processing_fee|merchant_sale|invoice`, `payment_method`, `invoice_status`, `settlement_id`, `refund_id`, `search`, `reference_id`, `min_amount_paise`, `max_amount_paise`, reconciliation/data-quality status filters, `page`, `page_size`, `sort_by` and `sort_order`. `page_size` is capped at 200, custom dates use Asia/Kolkata boundaries, and `12m` means the last 365 days. `financial_year`, `quarter` and `period` cannot be combined with `range` or custom dates.

- `GET /api/v1/tax/intelligence/financial-years` — FY keys, labels and April–March boundaries.
- `GET /api/v1/tax/intelligence/processing-fees` — fee/GST totals, integer basis-point rates and grouped evidence.
- `GET /api/v1/tax/intelligence/invoice-gst` — eligible sent/paid/overdue invoice GST and rate evidence.
- `GET /api/v1/tax/intelligence/gst-components` and `/gst-rates` — persisted CGST/SGST/IGST totals and rate buckets.
- `GET /api/v1/tax/intelligence/settlement-deductions`, `/refund-adjustments`, `/credit-adjustments` — settlement, signed refund and read-only credit analysis.
- `GET /api/v1/tax/intelligence/reconciliation-v2`, `/data-quality`, `/insights`, `/evidence` — deterministic readiness checks and evidence feed.
- `GET /api/v1/tax/intelligence/review-note`, `PUT /review-note` — internal accountant review note workflow.
- `GET /api/v1/tax/intelligence/review-reminders`, `POST /review-reminders`, `PATCH /review-reminders/{id}` — internal reminder workflow.
- `GET /api/v1/tax/intelligence/reports/export?report=...&format=csv|pdf` — bounded CSV/PDF accountant-review reports written under `storage/exports/phase12/`.
- `GET /api/v1/tax/intelligence/summary`, `/trends`, `/breakdown`, `/periods`, `/anomalies`, `/reconciliation`, `/filing-checklist`, `/explorer`, `/export` — retained compatibility endpoints.
- `GET /api/v1/tax/intelligence/records/{record_id}/detail`, `/evidence`, `/linked-source`, `/timeline`, `/adjustments` — authoritative record investigation subviews.

The retained explorer export is capped at 20,000 rows with `400 export_too_large`. Signed tax adjustments are created only as a side effect of processing synthetic refunds, never through a public creation endpoint. All money is integer paise, and unique `(merchant_id, refund_id, tax_record_id, allocation_sequence)` keys prevent double-counting across payment allocations. Full contract and formulas are in `docs/TAX_API.md`, `docs/TAX_CALCULATION_RULES.md`, `docs/GST_COMPONENT_MODEL.md`, `docs/TAX_ADJUSTMENT_RULES.md`, `docs/TAX_RECONCILIATION.md` and `docs/TAX_DATA_QUALITY.md`; measured latency is in `docs/TAX_PERFORMANCE_REPORT.md`.

## Financial reports

Phase 13 adds authoritative report generation under `/api/v1/reports`. Every configuration, schedule, generated report, evidence row and audit event is merchant-scoped server-side. Live previews and generated snapshots are derived from PostgreSQL; no browser-computed totals are persisted.

> Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.

- `GET /api/v1/reports/templates` — 13 deterministic templates with columns, filters, date bases, groupings, calculation definitions, limitations and `calculation_version=phase13-v1`.
- `GET /api/v1/reports/summary` — total, current-month, completed, active and failed report counts plus storage totals and the latest report.
- `GET /api/v1/reports/history` — server-side search, template/status/format/date filters and sorting/pagination for generated reports.
- `POST /api/v1/reports/preview` — authoritative preview with rows, summary, comparison, charts, deterministic insights, evidence coverage and the exact synthetic-data notice.
- `POST /api/v1/reports/generate` — queued report generation; accepts optional `Idempotency-Key`. Same-key retries return the original report.
- `GET /api/v1/reports/configurations`, `POST`, `PATCH /{configuration_id}`, `DELETE /{configuration_id}` — saved report configuration lifecycle.
- `GET /api/v1/reports/schedules`, `POST`, `PATCH /{schedule_id}` — enabled schedules in Asia/Kolkata with deterministic next-run times.
- `POST /api/v1/reports/schedules/{schedule_id}/run?occurrence_key=...` — manual or scheduled occurrence; duplicate occurrence keys are prevented.
- `GET /api/v1/reports/schedules/{schedule_id}/runs` — bounded schedule run history.
- `GET /api/v1/reports/{report_id}` — generated report metadata and status.
- `GET /api/v1/reports/{report_id}/snapshot` — immutable JSON snapshot including rows, summary, charts, insights, evidence coverage and notice.
- `GET /api/v1/reports/{report_id}/records` — paginated snapshot rows with server-side search.
- `GET /api/v1/reports/{report_id}/evidence` — persisted evidence rows linked to authoritative sources.
- `GET /api/v1/reports/{report_id}/audit` — queued/processing/completed/failed audit trail.
- `GET /api/v1/reports/{report_id}/assistant-context` — deterministic suggested questions, evidence references and `ai_status="development_not_configured"`; never a generated answer.
- `GET /api/v1/reports/{report_id}/download` — CSV, XLSX or PDF bytes from backend-controlled storage with checksum header and `no-store`.
- `POST /api/v1/reports/{report_id}/retry` — creates a new report from the immutable configuration with retry lineage.
- `DELETE /api/v1/reports/{report_id}` — deletes the report, file, evidence and audit rows.

Report periods accept `range_key=today|yesterday|7d|30d|90d|12m|this_month|previous_month|current_quarter|previous_quarter|current_fy|previous_fy|custom`, custom `start_date`/`end_date` in `YYYY-MM-DD`, or `financial_year=FYYYY-YY` plus `quarter=Q1|Q2|Q3|Q4`. FY/quarter cohorts cannot be combined with ranges; custom ranges are capped at 2,000 days. Supported date bases include `captured_at`, `created_at`, `settlement_date`, `actual_payout_at`, `initiated_at`, `processed_at`, `issued_at`, `due_at` and `tax_period`. Generation begins as `queued`, moves to `processing`, then `completed` or `failed`, and emits committed-outbox `report.queued`, `report.processing`, `report.completed` and `report.failed` events. Full contract and formulas are in `docs/REPORTS_API.md`, `docs/REPORTS_CALCULATION_RULES.md` and `docs/REPORTS_MODULE_ARCHITECTURE.md`.

## Alerts and anomaly detection

Phase 14 adds authoritative alert and anomaly routes under `/api/v1/alerts` and `/api/v1/anomalies`. All rules, detections, evidence, lifecycle events and notifications are merchant-scoped server-side.

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

- `GET /alerts/summary` — status/severity/category counts, unread notifications and priority totals.
- `GET /alerts`, `/alerts/trends`, `/alerts/categories`, `/alerts/severity` — server-side explorer and analytics.
- `GET /alerts/rules`, `/alerts/rules/{rule_id}` — versioned rule workspace and detail.
- `PATCH /alerts/rules/{rule_id}`, `POST /alerts/rules/{rule_id}/test`, `POST /alerts/rules/{rule_id}/restore` — bounded rule lifecycle.
- `GET /alerts/{alert_id}`, `/evidence`, `/timeline`, `/assistant-context` — authoritative detail and explainability.
- `POST /alerts/{alert_id}/acknowledge`, `/review`, `/resolve`, `/dismiss`, `/reopen`, `/notes` — lifecycle and review actions.
- `GET /alerts/notifications`, `POST /alerts/notifications/{alert_id}/read`, `POST /alerts/notifications/read-all` — notification center.
- `GET /alerts/export` — CSV snapshot of the exact filtered alert query.
- `GET /anomalies`, `/anomalies/summary`, `/anomalies/model/status`, `/anomalies/model/metrics` — detection and model reads.
- `POST /anomalies/model/train`, `POST /anomalies/detect` — bounded synchronous training/detection.

Detection methods are `rule`, `statistical`, `ml` and `hybrid`; alert statuses are `open`, `acknowledged`, `under_review`, `resolved`, `dismissed` and `snoozed`. Test triggers never mutate financial records; they preserve deduplication and only mark an existing alert notification unread when the entity is already represented. Full contract is in `docs/ALERT_API.md`; measured latency is in `docs/ALERT_PERFORMANCE_REPORT.md`.

## Document processing

Phase 18 adds authoritative document intake and evidence extraction under `/api/v1/documents`. All records are merchant-scoped server-side through the Phase 16 session; browser-supplied merchant identifiers are ignored. Authentication is required, unsafe methods require CSRF/origin checks, and cross-tenant identifier guesses return not-found responses. Uploads are capped at 20 MiB and restricted to PDF, PNG/JPG/JPEG/WEBP, CSV, XLSX and TXT/MD. Files are written only under sanitized `storage/uploads/{merchant_id}/{document_id}/` paths, and downloads resolve database-controlled storage keys only.

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

- `GET /api/v1/documents/capabilities` — supported formats, size cap, installed libraries and local OCR availability.
- `GET /api/v1/documents/templates` — deterministic synthetic templates.
- `GET /api/v1/documents/analytics` — status, type, finding and review counts.
- `GET /api/v1/documents/` and `POST /api/v1/documents/upload` — merchant-scoped library and validated upload.
- `POST /api/v1/documents/samples/generate` — bounded generation of synthetic document fixtures.
- `GET /api/v1/documents/{documentId}` — authoritative document detail.
- `POST /api/v1/documents/{documentId}/process`, `/reprocess` — bounded local processing/reprocessing.
- `POST /api/v1/documents/{documentId}/review` — review state and notes; never mutates financial records.
- `GET /api/v1/documents/{documentId}/download` — original bytes through a database-controlled storage key.
- `GET /api/v1/documents/export` and `GET /api/v1/documents/{documentId}/export` — collection/single-document CSV, XLSX or PDF exports.
- `GET /api/v1/documents/{documentId}/pages`, `/text`, `/tables`, `/fields`, `/validations`, `/evidence`, `/chunks`, `/timeline`, `/financial-matches`, `/assistant-context` — evidence subviews.
- `GET /api/v1/documents/audit` and `GET /api/v1/documents/jobs` — append-only audit and bounded job state.

Amounts are normalized with `Decimal` to integer paise; no float money is used. Matching prefers exact identifiers before amount/date/reference candidates and is read-only. Extracted text is untrusted: directive-like phrases become validation findings and cannot change configuration, authorization, merchant context, financial records or external requests. Citations use `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`; chunks are capped at 900 characters. Assistant context exposes deterministic structured evidence only.

Committed-outbox events are `document.uploaded`, `document.processing.started`, `document.processing.completed`, `document.processing.failed`, `document.reviewed` and `document.samples.generated`. Smoke evidence recorded a `settlement_report` text-layer PDF, a scanned `settlement_report` through `rapidocr-onnxruntime`, a `gst_statement` CSV and a `payout_summary` XLSX processed with the exact notice. On this Windows host, Application Control policy blocked the Shapely DLL, so a minimal in-process `Polygon` geometry shim is used while real local ONNX OCR models remain in use. Full contract is in `docs/DOCUMENT_API.md`; OCR limitations are in `docs/OCR_PIPELINE.md`.
