# Invoice GST analysis

Phase 12 derives invoice GST analytics from persisted invoices and invoice items. It reports recorded values, rate evidence and component availability without inferring a tax rate or changing an invoice.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Eligible cohort

`GET /api/v1/tax/intelligence/invoice-gst` uses `sent`, `paid` and `overdue` invoices only. Draft and cancelled invoices are excluded and reported through `excluded_invoice_count`. The natural date basis is `issued_at`; `invoice_status`, `reference_id`, `search` and shared pagination/filter parameters are supported.

## Recorded values

- Taxable value is `invoice.subtotal_paise - invoice.discount_paise`.
- Recorded GST is `invoice.tax_amount_paise`.
- Gross invoice value and discount are reported from persisted fields.
- `recorded_rate_bps` is returned only when all invoice items share one recorded rate; otherwise it is `null`. A missing rate is never replaced with an assumed standard rate.
- `component_breakdown_available` indicates that at least one persisted invoice item exists.
- Each row links to `/invoices/{invoice_id}`.

Metrics include `eligible_invoice_count`, `excluded_invoice_count`, `taxable_value_paise`, `recorded_gst_paise`, `gross_invoice_value_paise`, `discount_paise`, `records_with_tax`, `records_with_rate`, `records_with_component_breakdown` and `average_gst_paise`, plus previous-window comparisons.

## Rate buckets

`GET /api/v1/tax/intelligence/gst-rates` groups eligible invoice items by recorded `tax_rate_bps`. Buckets are `zero`, `missing` and the exact integer basis-point value. Expected tax uses integer half-up arithmetic: `(taxable * rate_bps + 5000) // 10000`. Missing rates are reported, not inferred.

## Controlled verification

`scripts/verify_phase12_tax.py` matched SQL and API for the `365d`/`issued_at` cohort:

- Eligible invoices: `1229`.
- Invoice taxable value: `333935750` paise.
- Invoice GST: `60112935` paise.

Reconciliation checks compare invoice header tax with the sum of item tax and compare rate-derived expected tax with recorded item tax; see `docs/TAX_RECONCILIATION.md`. Data-quality checks report missing GSTIN, missing rate basis points, duplicate invoice numbers and inconsistent header/item totals; see `docs/TAX_DATA_QUALITY.md`.

## Boundaries

No invoice is filed as an e-invoice, no e-waybill is generated, and no GST liability is determined. Place of supply is not modelled, and the disclaimer at the top of this document applies to all invoice GST views and exports.
