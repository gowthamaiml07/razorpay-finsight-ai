# Processing fee tax analysis

Phase 12 analyses GST on payment processing fees from persisted `tax_records` joined to merchant-scoped `transactions`. Fee and GST values are read from authoritative rows; the analysis never treats a settlement header as a second fee-tax source.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Source and formula

- Source records are `tax_records.reference_type = payment_processing_fee` joined to `transactions.id = tax_records.reference_id` with the same merchant.
- Taxable fee value is the linked transaction's `fee_paise`; recorded GST is the linked transaction's `gst_paise`.
- Seeded records store `cgst_paise = gst_paise // 2` and `sgst_paise = gst_paise - cgst_paise`; `igst_paise` is `0`.
- Only captured, partially refunded and refunded payment statuses are included in the processing-fee cohort.
- Refund-driven reversals are stored as signed tax adjustments; they never modify the original fee record.

## Endpoint and cohorts

`GET /api/v1/tax/intelligence/processing-fees` accepts the shared tax compliance query parameters and returns:

- `record_count`, `fee_paise`, `gst_paise`, `combined_paise`, `average_fee_paise` and `average_gst_paise`.
- `effective_fee_rate_bps` and `effective_tax_rate_bps` as integer basis points.
- `records_with_fee`, `records_with_gst` and `settlement_count`.
- Rows grouped by `payment_method`, `settlement` or `tax_period`, depending on `granularity`, filters and `settlement_id`.

The default natural date basis is `captured_at` with `created_at` fallback. `payment_method`, `settlement_id`, `reference_id` and text `search` narrow the cohort. Each row exposes a `source_path` to the transaction or settlement evidence view.

## Reconciliation links

Processing-fee GST is compared with settlement-item GST in `GET /api/v1/tax/intelligence/reconciliation-v2` under the check `fee_gst_vs_settlement_item_gst`. Settlement header GST remains authoritative for settlement totals; item GST is evidence only and is never added a second time. See `docs/TAX_RECONCILIATION.md`.

## Controlled verification

`data/manifests/phase12_tax_verification.json` records exact SQL/API agreement for the `365d`/`captured_at` cohort:

- Processing-fee records: `10003`.
- Fee taxable value: `14014837` paise.
- Fee GST: `2517776` paise.

The wider legacy `365d`/`created_at` cohort reported `20815` tax records, `5028687503` taxable paise and `905257452` declared tax paise. Rates are integer basis points; no floating-point money arithmetic is used.

## Boundaries

These are synthetic readiness analytics, not a fee-tax determination, official GST return or tax advice. No GSTIN, place-of-supply or reverse-charge inference is performed.
