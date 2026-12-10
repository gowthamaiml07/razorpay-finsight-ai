# Tax calculation rules

Phase 12 uses authoritative PostgreSQL rows and deterministic integer arithmetic for all tax figures. No floating-point money arithmetic is used and no display value is recomputed into a new persisted total.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Seeded tax records

- Source table: `tax_records`; every row is merchant-scoped and labelled `synthetic`.
- `payment_processing_fee`: taxable value is `transaction.fee_paise`; total tax is `transaction.gst_paise`; CGST is `gst // 2`, SGST is `gst - cgst`, IGST is `0`.
- `merchant_sale`: taxable value is `transaction.amount_paise`; total tax is `amount_paise * 18 // 100`; CGST/SGST split evenly with the remainder assigned to SGST; IGST is `0`.
- `invoice`: taxable value is `invoice.subtotal_paise`; total tax is `invoice.tax_amount_paise`; CGST/SGST split evenly with the remainder assigned to SGST; IGST is `0`.
- Tax periods are `YYYY-MM` strings derived from capture time for payments and issue time for invoices.
- Invoice GST analysis uses eligible `sent`, `paid` and `overdue` invoices and taxable value `subtotal_paise - discount_paise`.

## Per-record enrichment

- Expected processing-fee tax is the linked transaction's `gst_paise`.
- Expected merchant-sale tax is `transaction.amount_paise * 18 // 100`.
- Expected invoice tax is `invoice.tax_amount_paise`.
- `signed_adjustment_paise` is the sum of persisted `tax_adjustments.total_tax_paise` for that tax record.
- `adjusted_tax_paise = total_tax_paise + signed_adjustment_paise`.
- `difference_paise = adjusted_tax_paise - expected_tax_paise`.
- `reconciliation_status` is `missing` when the source link is absent, `matched` when difference is zero, and `variance` otherwise.

## Rate and basis-point formulas

- Integer half-up proportional rounding: `(value * numerator * 2 + denominator) // (2 * denominator)`.
- Invoice rate expected tax: `(taxable * tax_rate_bps + 5000) // 10000`.
- Basis points: `safe_bps(numerator, denominator)` with integer output; used for effective rates, shares and `readiness_bps`.
- Financial-year boundaries: 1 April 00:00 IST to the following 1 April, exclusive. Q1 April–June, Q2 July–September, Q3 October–December, Q4 January–March.

## Signed refund tax adjustments

`tax_adjustments` records negative-paise reversals after a pending refund is processed. It is not a new refund ledger; the refund remains authoritative in the Phase 11 tables.

- Model constraints require `allocation_sequence > 0`, non-positive taxable and component amounts, and `total_tax_paise = cgst_paise + sgst_paise + igst_paise`.
- Unique key `(merchant_id, refund_id, tax_record_id, allocation_sequence)` prevents duplicate adjustments for the same refund allocation.
- Invoice allocations are consumed in `created_at, id` order and the refund is allocated sequentially; later allocations receive zero once coverage is complete.
- `refund_invoice`: one row per positive-share allocation that has an invoice tax record.
- `refund_merchant_sale`: one row for any remaining uncovered refund amount.
- `refund_processing_fee`: one row against the fee record, proportional to refund amount over captured amount.
- Taxable amounts are capped at the original tax record's taxable value.
- Nested transactions and `IntegrityError` reuse make retries idempotent.
- A refund with `amount_paise <= 0` creates no tax adjustment.

## No double-count rule

A processed refund must produce exactly one signed adjustment per distinct `(refund, tax record, allocation sequence)` key. Sequential invoice allocation ensures per-allocation numerators sum to the refund amount and do not exceed it. Processing-fee GST is a separate reversal and is not added to merchant-sale or invoice tax. `settlements.gst_amount_paise` is authoritative; settlement item GST is evidence only.

## Controlled SQL-vs-API verification

`scripts/verify_phase12_tax.py` produced `36` passing checks in `data/manifests/phase12_tax_verification.json`. Exact controlled values:

- Legacy cohort: `20815` records, taxable `5028687503`, CGST `452626180`, SGST `452631272`, IGST `0`, total tax `905257452`, adjusted tax `905235780`.
- Processing fees: `10003` records, fees `14014837`, fee GST `2517776`.
- Eligible invoices: `1229`, taxable `333935750`, GST `60112935`.
- Components: CGST `429368296`, SGST `429373134`, IGST `0`, total `858741430`.
- Settlements: `907`, header GST `3133255`; header not double-counted with item GST.
- Refunds: signed total `-21672`, `24` unique allocation keys.
- Credits: `0` count and total; `tax_effect_inferred = false`.
- FY/Q4 April–March IST boundaries, exact reconciliation/data-quality statuses and integer `readiness_bps` verified.

Backend regression tests cover multi-allocation sequencing and missing-invoice-tax fallback; the live development database did not contain a multi-allocation candidate at handoff.

## Boundaries

These rules produce synthetic accountant-review evidence. They do not constitute an official GST computation, return, e-invoice, e-waybill or tax advice.
