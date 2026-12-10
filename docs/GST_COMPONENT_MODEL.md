# GST component model

Phase 12 reports GST through one persisted merchant-scoped tax model in PostgreSQL. Components are stored as integer paise on `tax_records`; signed reversals live separately in `tax_adjustments`. The workspace never invents a component split or recomputes a total from a display value.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Component identity

| Field | Meaning |
| --- | --- |
| `taxable_amount_paise` | Value on which recorded GST is based. Processing fees use `transaction.fee_paise`; merchant sales use `transaction.amount_paise`; invoices use `invoice.subtotal_paise - invoice.discount_paise`. |
| `cgst_paise` | Central GST component persisted on the tax record. |
| `sgst_paise` | State GST component persisted on the tax record. |
| `igst_paise` | Integrated GST component persisted on the tax record. |
| `total_tax_paise` | Persisted total, constrained to equal the sum of the three components. |
| `tax_period` | `YYYY-MM` period derived from the source date and used for period/FY/quarter filtering. |
| `signed_adjustment_paise` | Sum of signed refund-driven reversals for the record. |
| `adjusted_tax_paise` | `total_tax_paise + signed_adjustment_paise`. |

Legacy seeded records split equal components with the remainder assigned to SGST and store `igst_paise = 0`. The Phase 12 component service reports the persisted values exactly; it does not redistribute a generic GST amount into components. If a record has positive total tax but all three components are zero, the data-quality view reports `missing_component_breakdown` instead of assuming a split.

## Date basis and periods

- `created_at`: tax-record creation time.
- `tax_period`: persisted `YYYY-MM` string filtered with Asia/Kolkata month boundaries.
- Natural source bases: `captured_at` for processing fees, `issued_at` for invoices, `settlement_date` for settlement deductions and `processed_at` for refund adjustments.
- Financial years start on 1 April and end on the following 1 April in Asia/Kolkata. `Q1` is April–June, `Q2` July–September, `Q3` October–December and `Q4` January–March.
- `financial_year`, `quarter` and `period` cannot be combined with `range`, `start_date` or `end_date`; a `quarter` requires a financial year.

## Authoritative endpoint

`GET /api/v1/tax/intelligence/gst-components` returns a cohort envelope with component totals, `generic_gst_paise`, counts of records with and without components, and paginated rows by reference type and tax period. `generic_gst_paise` is the positive remainder after subtracting persisted CGST, SGST and IGST from the persisted total; it is a diagnostic value, not a redistributed tax component.

A hidden compatibility alias is registered at `/api/v1/tax/compliance/gst-components` and is excluded from OpenAPI.

## Controlled SQL-vs-API evidence

`scripts/verify_phase12_tax.py` produced `36` passing checks in `data/manifests/phase12_tax_verification.json`. For the controlled `365d` component cohort, SQL and API agreed exactly:

- CGST: `429368296` paise.
- SGST: `429373134` paise.
- IGST: `0` paise.
- Total tax: `858741430` paise.

The legacy `365d`/`created_at` cohort also matched: CGST `452626180`, SGST `452631272`, IGST `0`, total tax `905257452`, taxable value `5028687503` and `20815` records. FY and Q4 boundary checks confirmed April–March financial years in IST.

## Boundaries

Components are informational evidence for accountant review. Place of supply is not modelled, IGST applicability is not inferred, and no value here is an official GST return, filing or tax advice.
