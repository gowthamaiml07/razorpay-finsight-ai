# Reports calculation rules

Phase 13 reports use authoritative PostgreSQL rows through versioned APIs. The calculation version is `phase13-v1`; templates publish their definitions and limitations so previews and generated snapshots are reproducible and explainable.

> Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.

## Period rules

- All day boundaries use Asia/Kolkata and storage remains UTC. `ReportWindow` is half-open `[start, end)` and publishes `previous_start`/`previous_end`.
- Range presets are `today`, `yesterday`, `7d`, `30d`, `90d`, `12m`, `this_month`, `previous_month`, `current_quarter`, `previous_quarter`, `current_fy` and `previous_fy`.
- FY keys use `FYYYY-YY` and run from 1 April to 31 March. Quarters are April–June, July–September, October–December and January–March.
- Custom ranges require both `YYYY-MM-DD` dates, use inclusive calendar dates converted to a half-open UTC interval, require `start_date < end_date` and cannot exceed 2,000 days.
- FY/quarter cohorts cannot be combined with range or custom-date inputs.
- Comparisons use an equivalent immediately preceding cohort. Percentage changes are integer basis points: `safe_bps(current - previous, abs(previous))`, returning zero for a zero denominator.

## Financial summary

- `gross_captured_amount_paise`: sum of eligible `transactions.amount_paise` where `captured_at` is in the cohort.
- Transaction counts use `created_at`; statuses are normalized into successful, failed and pending groups.
- `payment_success_rate_bps`: successful count divided by successful + failed + pending count, in integer basis points.
- `processed_refund_amount_paise`: sum of processed refunds where `processed_at` is in the cohort. Pending and failed refunds are excluded from deductions.
- `net_captured_revenue_paise`: `max(0, gross_captured_amount_paise - processed_refund_amount_paise)`.
- `processing_fee_paise`: sum of recorded `transactions.fee_paise`.
- `processing_fee_gst_paise`: sum of persisted CGST + SGST + IGST on `payment_processing_fee` tax records.
- `combined_processing_charges_paise`: fees plus recorded fee GST.
- Expected and actual settlement payouts are read from settlement records; pending settlements are not shortfalls.
- `settlement_discrepancy_exposure_paise`: sum of absolute actual-minus-expected differences only for completed settlements with a recorded actual payout.
- Invoice figures include collectible statuses only. `outstanding_invoice_receivables_paise` sums `max(0, invoice_total - eligible_allocations - recorded_credits)`.
- Issued invoices and captured payments are separate cohorts and are never merged into one invented revenue total.

## Template-specific definitions

- Transaction report: net captured amount is `max(0, captured amount - processed refunds)`; failure reasons appear only when recorded.
- Settlement report: expected payout is gross minus refund deductions, fees and fee GST plus signed adjustments; signed discrepancy is actual minus expected only when an actual payout exists.
- Settlement discrepancy report: uses recorded expected/actual values and reports missing evidence without inferring root causes.
- Refund report: only processed refunds are financial deductions; pending and failed rows remain lifecycle evidence.
- Invoice report: outstanding is `max(0, total - eligible allocations - credits)`; drafts and cancelled invoices are excluded.
- AR aging: overdue buckets are measured at selected period end in Asia/Kolkata.
- Payment-method performance: success rate is integer basis points; unrecorded methods are grouped as `Not recorded`.
- Failed-payment analysis: failure rate is failed count over all cohort transactions in basis points; no gateway codes, fraud conclusions or causes are inferred.
- Processing fee report: combined charges equal recorded fee plus recorded GST; settlement header GST is never re-added to item GST.
- GST/tax summary: components are read from persisted values and signed adjustments are negative reversals, never new tax.
- Refund adjustment report: allocations are consumed in deterministic order and a refund share is applied at most once.
- Merchant financial review: every row links to an authoritative source; no derived value replaces a recorded value.

## Rows, grouping and charts

- Row builders read merchant-scoped authoritative tables and attach internal `_timestamp`, `_source`, `_source_value` and `_group_value` metadata for deterministic grouping.
- `group_rows` sums integer columns within a group and preserves the first non-numeric representative value; missing labels become `Not recorded`.
- `charts_from_rows` creates a time-series by day/week/month/quarter/year in Asia/Kolkata and a bounded distribution chart. Both report `totals_reconcile: true`; the distribution is limited to 50 labels while CSV/XLSX retain the detailed records.
- `row_summary` totals integer `*._paise` keys and counts integer `*_count` keys. Internal keys and booleans are ignored.
- Comparisons and insights use the financial summary, not visible table rows.

## Deterministic insights

Insights are rules with stable titles, metrics, comparison basis, deterministic rule names, evidence references and navigation actions. Rules fire only for a positive delta in the expected direction:

- captured amount increase, processed refund increase, success-rate decrease, processing-fee increase, positive completed-settlement discrepancy exposure and outstanding-receivable increase.
- Additional rule: eligible invoiced revenue greater than zero with no recorded invoice GST produces `Recorded tax evidence is incomplete` and links to `/tax/evidence`.

No insight is generated by Gemini, inference or a language model.

## Evidence and exports

- Evidence rows link source type, source ID, recorded paise value, calculation definition, cohort label, source resource and recorded timestamp. `recorded_value_paise` is `BIGINT` because aggregate paise can exceed 32-bit range. Generation persists an aggregate evidence row plus up to 200 record-level evidence rows.
- Generated snapshots are immutable and capped at 25,000 rows; previews are paginated at up to 100 rows per page and history/detail records at up to 200.
- A SHA-256 checksum is computed over the final export bytes and stored on the report before the download route exposes the file.
- CSV/XLSX sanitize non-numeric cells beginning with spreadsheet formula prefixes; PDF explicitly states when additional records exist instead of silently truncating.
- Every preview, snapshot, assistant context and export carries the exact synthetic-data notice.
