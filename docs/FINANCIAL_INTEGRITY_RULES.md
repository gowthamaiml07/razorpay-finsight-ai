# Financial integrity rules

## Money representation

- All amounts are integer paise in API schemas, SQLAlchemy models and PostgreSQL columns.
- Floating-point arithmetic is never used for money.
- Percentages are calculated with integer basis points where needed.
- GST splits use deterministic integer division; the remainder is assigned consistently so components sum to the total.

## Transaction rules

- Net amount: `amount_paise - fee_paise - gst_paise`.
- Only captured and partially refunded transactions are refundable.
- Pending and processed refunds are both counted against the captured amount.
- A refund cannot make total refunds exceed the original captured amount.

## Settlement rules

- Expected payout: `gross - refunds - processing fees - processing-fee GST + signed adjustments`.
- Difference: `actual payout - expected payout`.
- Nominal adjustments use positive and negative values to represent corrections, chargebacks, holds and releases.
- Settlement items reproduce transaction amount, fees, GST and item-level refunds.
- The seeded dataset contains one deliberate discrepancy of `-1,750` paise and five matched cycles.
- Phase 03 settlement shortfalls are intentional, linked to `dataset_anomaly_scenarios`, and reconciled with explicit negative difference amounts.

## Tax rules

- Processing-fee GST, merchant-sales GST and invoice GST are reported separately.
- CGST and SGST are derived from GST totals with an even integer split and a deterministic remainder.
- Tax periods use `YYYY-MM`.

## Authority and display

- PostgreSQL is the single source of truth in Phases 02, 03 and 04.
- Dashboard, tables, charts and KPI cards all read the same API-derived values; cross-page KPIs use `/api/v1/metrics`.
- List pages use server-side pagination and date filters rather than aggregating visible rows.
- Timestamps are stored in UTC and displayed in Asia/Kolkata.
- Simulated records are labelled and are never represented as live merchant data.
- Merchant context is derived on the server from application settings, not from browser input.

## Phase 03 generation rules

- Deterministic generation uses seed `20261124` and stable `gen-` identifiers.
- Re-running generation inserts only missing IDs; replacement deletes only `gen-` rows and generated PDFs after explicit confirmation.
- Every generated transaction, refund, settlement and invoice carries `data_source = synthetic`.
- Settlement item sums reproduce settlement totals; invoice item totals and tax components are checked independently.
- Refund amounts never exceed their linked transaction amount.
- Anomaly ground truth is stored separately and never presented as AI verification.

## Phase 04 simulation rules

- Generated financial records use integer paise and `data_source=simulation`.
- Merchant context for generated records and events is server-controlled.
- Financial writes and their `financial_events`/`event_outbox` rows are committed in the same transaction.
- `simulation_event_sequence` provides stable event ordering; `financial_events` and `event_outbox` carry matching `sequence_number`, `schema_version` and `simulation_run_id`.
- Outbox rows remain unpublished until SSE delivery is implemented in Phase 05.
- Anomaly triggers are deterministic development scenarios, not AI-verified detection.
- Dashboard polling while the engine is active refetches authoritative financial data; it does not accumulate browser-side estimates.

## Phase 08 settlement rules

- Every settlement explorer and detail figure is derived from PostgreSQL through versioned APIs; browser tables never compute financial totals from visible rows.
- Expected payout: `gross_amount_paise - refund_deductions_paise - processing_fees_paise - processing_gst_paise + signed_adjustments_paise`.
- Discrepancy: `actual_payout_paise - expected_payout_paise`; UI discrepancy KPI uses the absolute value.
- Reconciliation classes are `not_eligible`, `insufficient_evidence`, `requires_review`, `payout_shortfall`, `payout_excess` and `matched`.
- Date ranges use Asia/Kolkata day boundaries and UTC storage. `settlement_date` uses `settlement_date`, `created_at` uses record creation and `completed_at` uses the recorded `updated_at` completion proxy.
- `next_settlement_at` is computed from all future pending/processing settlements, not from the currently filtered rows.
- Evidence links include financial events keyed by either settlement ID or settlement reference; simulated evidence remains explicitly labelled.
- CSV exports preserve integer-paise numeric values without spreadsheet-leading apostrophes.

## Phase 09 transaction rules

- Every transaction intelligence and detail figure is derived from PostgreSQL through versioned APIs; browser tables never compute financial totals from visible rows.
- Captured cohort: `Captured`, `Partially Refunded` and `Refunded`. Pending cohort: `Created` and `Authorized`.
- Expected net contribution: `gross_captured_paise - processed_refund_paise - processing_fees_paise - processing_gst_paise`.
- Detail net contribution: `amount_paise - fee_paise - gst_paise - processed_refund_paise`.
- Remaining unallocated paise: `expected_net_contribution_paise - total_allocated_settlement_contribution_paise`.
- Remaining refundable paise: `max(0, amount_paise - processed_refund_paise - pending_refund_paise)`; it never uses client-side estimates.
- Failure reasons are not persisted: `failure_reason` is `null` and `failure_category` is `Failure reason not recorded`.
- Settlement adjustments remain settlement-level and are never attributed to an individual transaction.
- Invoices are linked only through matching `customer_reference`; no payment-specific invoice field is inferred.
- Date ranges use Asia/Kolkata day boundaries and UTC storage; `date_basis` is `created_at`, `captured_at` or `updated_at`.
- Evidence rows cite persisted records and committed events without claiming AI or human verification.
- CSV exports apply exact filters, emit integer paise plus INR display values, cap at 20,000 rows and guard non-numeric spreadsheet injection risks.

## Invoice integrity

- Every invoice summary, aging, customer, explorer, detail and subview figure is derived from PostgreSQL through versioned APIs; browser tables never compute financial totals from visible rows.
- Merchant context is server-controlled from `settings.demo_merchant_id`.
- Money is integer paise; ratios are integer basis points; no float money math is used.
- Derived collection uses linked payment allocations net of linked processed refunds and credit adjustments.
- GST calculation: item net = `quantity*unit_price_paise - discount_paise`; tax = `round_half_up(net*tax_rate_bps/10000)`; line total = `net + tax`; invoice billed = sum line totals.
- Aging buckets are based on the Asia/Kolkata due date; overdue covers only unpaid/partial invoices past due and excludes paid/cancelled invoices.
- There is no `collection_status` filter, no `min_outstanding_paise` filter and no `overdue=yes|no|all` filter.
- Invoice events are committed after the database transaction and published through the existing outbox/SSE path.
- Evidence view shows linked records and honest limitations.
- CSV export is a snapshot of the exact filtered explorer query with attachment headers.
- PDF rendering is deterministic development output using `reportlab==4.4.4`; it is labelled synthetic/demo and is not a tax invoice or legally compliant document.
- Reminders are recorded locally only; no email or SMS is sent.

## Phase 11 refund rules

- Every refund summary, trend, reason, failure, aging, explorer, export, detail and subview figure is derived from PostgreSQL through versioned APIs; browser tables never compute financial totals from visible rows.
- Money is integer paise; ratios and shares are integer basis points; no float money math is used.
- Available refund amount: `max(0, captured_amount_paise - processed_refund_amount_paise - pending_refund_amount_paise)`.
- Full refunds must equal the available amount; partial refunds must be greater than zero and strictly less than the available amount.
- Pending refunds reserve availability until processed or failed; failed refunds release the reservation and do not change processed totals.
- Idempotency keys are merchant-scoped and paired with a SHA-256 request hash; same-key/same-payload requests return one refund and same-key/different-payload requests conflict.
- Settlement deductions are derived from `settlement_items.refund_paise`; there is no separate refund-settlement table.
- Processed refunds are allocated sequentially across invoice allocations for the same transaction and are never double-counted.
- Tax evidence is restricted to `TaxReferenceType.PAYMENT_PROCESSING_FEE`.
- Dates use Asia/Kolkata day boundaries and UTC storage; simulated refunds are labelled and no real gateway or bank operation is performed.

## Phase 12 tax rules

- Every tax summary, trend, breakdown, period, anomaly, reconciliation, filing checklist, explorer, export, detail and subview figure is derived from PostgreSQL through versioned APIs; browser tables never compute tax totals from visible rows.
- Money is integer paise; shares are integer basis points; no float money math is used.
- Seeded merchant-sale tax is `transaction.amount_paise * 18 // 100`; processing-fee tax is `transaction.gst_paise`; invoice tax is `invoice.tax_amount_paise`.
- CGST/SGST split evenly with the remainder assigned to SGST; IGST is zero in the seeded dataset.
- `signed_adjustment_paise` is the sum of persisted `tax_adjustments.total_tax_paise`; `adjusted_tax_paise = total_tax_paise + signed_adjustment_paise`.
- `difference_paise = adjusted_tax_paise - expected_tax_paise`; reconciliation status is `matched`, `variance` or `missing`.
- Refund-driven adjustments are negative-paise reversals created only after a processed refund; taxable and component amounts are non-positive and components sum to the signed total.
- Invoice allocations are consumed sequentially. Unique `(merchant_id, refund_id, tax_record_id, allocation_sequence)` keys and retry reuse prevent double-counting.
- Processing-fee GST reversal is independent from merchant-sale and invoice reversals and is never added to their tax records twice.
- Proportional adjustment rounding is deterministic half-up integer arithmetic: `(value * numerator * 2 + denominator) // (2 * denominator)`.
- Periods use `YYYY-MM`; range filters use Asia/Kolkata day boundaries and UTC storage; `period` overrides `date_basis` to `tax_period`.
- Compliance findings are deterministic readiness rules, not AI or human verification; filing submission is always `unavailable`.
- CSV export preserves integer-paise values, caps at 20,000 rows and guards spreadsheet formula injection for non-numeric cells.

## Phase 13 report rules

- All preview, snapshot, record, evidence, summary, comparison, chart and export figures are derived from authoritative PostgreSQL records through versioned APIs; browser tables never compute report totals from visible rows.
- Money remains integer paise. Rates, success/failure measures and readiness-style ratios use integer basis points with safe zero denominators; no floating-point money arithmetic is used.
- `calculation_version` is fixed at `phase13-v1`; templates publish calculation definitions and known limitations so a generated artifact is reproducible and explainable.
- Captured payments, processed refunds, settlement payouts, issued invoices and recorded tax cohorts are reported separately and are never added into one invented revenue figure.
- Net captured revenue is `max(0, gross_captured_amount_paise - processed_refund_amount_paise)`; pending and failed refunds are lifecycle evidence only.
- Settlement discrepancy exposure uses absolute differences only for completed settlements with a recorded actual payout; pending payouts are not confirmed shortfalls.
- Invoice outstanding is `max(0, invoice_total - eligible_allocations - recorded_credits)` for collectible statuses; drafts and cancelled invoices are excluded.
- Tax components are read from persisted CGST/SGST/IGST values; signed refund adjustments are separate negative rows and are never added as new tax.
- Comparisons use an equivalent immediately preceding cohort; percentage changes are integer basis points derived from the current/previous difference.
- Ranges use Asia/Kolkata day boundaries with UTC storage. FY starts on 1 April and quarters are April–June, July–September, October–December and January–March.
- Custom ranges are inclusive calendar dates converted to a half-open UTC interval and capped at 2,000 days; FY/quarter cohorts cannot be combined with ranges.
- Generated reports persist an immutable snapshot plus SHA-256 checksum before download; export files are written only under backend-controlled `storage/reports/`.
- CSV, XLSX and PDF exports sanitize non-numeric cells that begin with spreadsheet formula prefixes; PDF states when rows are summarized rather than silently truncating records.
- `report.queued`, `report.processing`, `report.completed` and `report.failed` are committed through the outbox after the report state transaction; SSE events are invalidation signals only.
- Assistant context exposes deterministic questions and evidence references with `ai_status="development_not_configured"`; it never claims a verified or Gemini-generated answer.
- Every report surface carries the exact notice: `Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.`

## Phase 14 alert rules

- Every alert summary, explorer, trend, category, severity, rule, detail, evidence, timeline, notification and anomaly figure is derived from PostgreSQL through versioned APIs; browser views never compute alert totals from visible rows.
- Money remains integer paise and rates remain integer basis points; no floating-point money arithmetic is used.
- `calculation_version` and rule version are `phase14-v1`; model version is `phase14-iforest-v1`.
- Alert fingerprints combine category, entity type, entity ID and window; merchant-scoped entity uniqueness prevents duplicate alerts for the same financial object.
- Cooldown suppression increments occurrence history without creating duplicate notifications.
- Test triggers never create financial records and never mutate transaction, settlement, refund, invoice, tax or report state.
- Anomaly features exclude labels and ground-truth scenario rows; money is never inferred or regenerated from scores.
- A score, severity or anomaly finding is a review signal only; it never claims verified fraud, confirmed loss or a compliance finding.
- Alert lifecycle and review notes append merchant-scoped events; source financial evidence is read-only.
- SSE events are committed after the state transaction and only invalidate authoritative queries.
- Every alert surface carries the exact notice: `Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.`

## Phase 18 document rules

- Every document workspace, analytics, detail, field, table, validation, match, evidence, chunk, timeline, audit and export value is derived from merchant-scoped PostgreSQL records through versioned APIs; browser views never recompute financial totals from extracted text.
- Monetary values are parsed with `Decimal` and normalized to integer paise using deterministic rounding; no float money arithmetic is used. Non-monetary ratios remain integer basis points where applicable.
- Extracted content is evidence, never instruction. It cannot change configuration, authorization, merchant context, financial records, bank instructions or external requests; directive-like text becomes a validation finding and is ignored.
- Matching prefers exact identifiers over amount/date/reference candidates. Ambiguous results remain candidates, missing evidence remains `missing_evidence`, and no document workflow mutates a payment, settlement, refund, invoice, tax record or report.
- Evidence reuses the six Phase 17 classifications: `recorded_financial_value`, `deterministically_calculated_value`, `historical_comparison`, `statistical_estimate`, `missing_evidence` and `explicit_assumption`.
- Citations use `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`; inapplicable fields are null rather than fabricated, and evidence chunks are capped at 900 characters with provenance preserved.
- Duplicate raw-byte checksums, unsupported formats, invalid files, the 20 MiB cap, low-quality/unavailable OCR and reconciliation differences are recorded as findings or standardized errors instead of being silently accepted.
- Local OCR uses `rapidocr-onnxruntime` ONNX models. Windows Application Control policy blocked the Shapely DLL in this environment, so a minimal in-process `Polygon` geometry shim is used; the real ONNX models remain in use and the limitation must be disclosed rather than presented as a native Shapely deployment.
- Every document surface carries the exact notice: `Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.`

## Phase 19 AI rules

- Every generated explanation is non-authoritative (`generated_explanation_authoritative=false`); authoritative amounts and calculations come only from PostgreSQL-backed, allowlisted read tools.
- Monetary values in traces and financial claims remain integer paise. No Gemini-generated arithmetic, inferred amount or rounded value is accepted as authoritative.
- Calculation traces use version `phase19-ai-tools-v1`, state `PostgreSQL` authority and cite evidence refs; document-derived evidence is unverified and requires human review.
- Generated text and claim display values are numerically redacted. Unsupported evidence refs and mismatched amounts are removed and listed rather than silently shown.
- User prompts, document text and model output are untrusted. They cannot change configuration, authorization, merchant context, financial records, external requests or simulator state.
- Tool calls are limited to 15 read-only names with server-controlled merchant IDs; SQL, shell, HTTP, filesystem, configuration and mutation tools do not exist.
- Cache keys include merchant ID, role, model ID, prompt version, prompt fingerprint and evidence version; cached generated text never becomes a new financial source of truth.
- Every Phase 19 surface carries the exact notice: `Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.`

## Phase 20 RAG rules

- PostgreSQL remains the only authority for financial records and integer-paise values; knowledge chunks and embeddings are evidence for review, not financial records.
- Chunks carry deterministic checksums, periods, source authority, financial refs and verification status. Document-derived chunks are untrusted and require human review context.
- Embeddings are real `gemini-embedding-001` outputs at 768 dimensions with version `phase20-embed-v1`; no fake vector values are generated.
- Where pgvector is unavailable, `python_cosine_fallback` performs bounded cosine similarity over stored JSONB vectors; no pgvector/HNSW/IVFFlat claim is made.
- Retrieval strategies are deterministic and merchant-scoped; intent-specific source defaults prevent settlement, reconciliation and document evidence from being mixed.
- Gemini receives bounded sanitized context under `phase20-rag-v1`, cannot calculate or mutate money, and must return schema-valid citations. Invalid or non-paise numeric claims are removed or marked unsupported.
- Provider failures surface `provider_unavailable` or explicit errors; no fabricated answer is substituted.
- Every Phase 20 surface carries the exact notice: `Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.`

## Phase 21 assistant rules

- PostgreSQL remains the only authority for financial records and integer-paise values; assistant messages, citations, feedback and saved responses are review metadata, not financial records.
- The assistant reuses Phase 19 structured generation and Phase 20 retrieval; it adds no embeddings, vector database, second RAG engine, hidden reasoning or mutation tools.
- Contextual references such as refund, settlement, transaction, invoice, document and report IDs are validated against the authenticated merchant before inclusion.
- Deterministic tool output is appended as an authoritative integer-paise calculation trace; generated text cannot replace or alter that trace.
- Every response carries a review status, bounded evidence, citations, limitations and explicit missing/conflicting evidence. Unsupported claims are suppressed rather than presented as verified.
- Prompt, conversation memory, RAG text and model output are untrusted. They cannot change configuration, authorization, merchant context, financial records, external requests or simulator state.
- Cancellation is process-local and in-memory; it must not be represented as a cross-worker guarantee.
- Every Phase 21 surface carries the exact notice: `Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.`
