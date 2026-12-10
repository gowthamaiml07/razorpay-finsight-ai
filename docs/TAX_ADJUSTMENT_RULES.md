# Tax adjustment rules

Signed tax adjustments are deterministic, merchant-scoped reversals created as a side effect of processing a synthetic refund. They are the only place where a negative GST effect is persisted; original `tax_records` remain non-negative.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Persisted model

Migration `c7f0a9d4e1b8_phase12_tax_compliance.py` follows `b4e7c1d9f2a6` and adds `tax_review_notes` and `tax_review_reminders`. Signed adjustment rows use the established `tax_adjustments` model with:

- `allocation_sequence > 0`.
- Non-positive taxable and component amounts.
- `total_tax_paise = cgst_paise + sgst_paise + igst_paise`.
- Unique key `(merchant_id, refund_id, tax_record_id, allocation_sequence)`.

## Allocation order

1. Invoice allocations are consumed in deterministic `created_at, id` order.
2. The refund amount is assigned sequentially; later allocations receive zero after coverage is complete.
3. `refund_invoice` rows are created for positive-share allocations that have an invoice tax record.
4. `refund_merchant_sale` is used for any remaining uncovered amount.
5. `refund_processing_fee` reverses fee GST independently using refund amount over captured amount.
6. Proportional integer rounding is half-up: `(value * numerator * 2 + denominator) // (2 * denominator)`.
7. Reversals are capped at the original record's taxable value.
8. A non-positive refund amount creates no adjustment.

Nested transactions, `IntegrityError` reuse and the unique key make retries idempotent. A processed refund must produce exactly one signed row per distinct allocation key; a multi-allocation payment cannot double-count the same refund share.

## Reporting

- Legacy tax KPIs: `signed_adjustment_paise` and `adjusted_tax_paise = total_tax_paise + signed_adjustment_paise`.
- `GET /api/v1/tax/intelligence/refund-adjustments` reports processed refunds, `fee_reversal_paise`, `sale_reversal_paise`, `invoice_reversal_paise`, `gst_reversal_paise`, `signed_total_paise`, `adjustment_count` and `refunds_without_adjustment`.
- `GET /api/v1/tax/intelligence/records/{record_id}/adjustments` reports signed rows for one tax record.
- Reconciliation checks verify that processed refunds have signed evidence and that adjustment references are present.

## Controlled verification

`data/manifests/phase12_tax_verification.json` records `36` passing checks. For the controlled `365d`/`processed_at` refund cohort:

- Signed adjustment total: `-21672` paise.
- Unique allocation keys: `24`.
- All signed totals were non-positive.

For the legacy `365d`/`created_at` cohort, declared tax `905257452` paise plus signed adjustment yields adjusted tax `905235780` paise. E2E also demonstrated no duplicate multi-allocation reversals, partial/full/multiple/failed/settlement/invoice refunds and filtered SSE invalidation preserving FY/quarter URL state.

## Boundaries

Adjustments are synthetic accounting evidence for accountant review. No gateway, bank or Razorpay operation is performed, and no adjustment is filed with a tax authority.
