# Tax data quality

`GET /api/v1/tax/intelligence/data-quality` reports deterministic evidence gaps across eligible invoices, tax records, signed adjustments and settlements. It never fills missing data by inference.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Exact statuses

Allowed statuses are `informational`, `data_inconsistency`, `missing_evidence`, `review_required`, `satisfied` and `not_applicable`. Every row includes `applicable`, `satisfied`, `observed_count`, `expected_count`, a detail string, a note and a `source_path`.

## Checks

| Check | Category | Failure status |
| --- | --- | --- |
| `missing_invoice_gstin` | invoice | `missing_evidence` |
| `missing_invoice_rate_bps` | invoice | `missing_evidence`; `not_applicable` when no items exist |
| `missing_taxable_amounts` | tax_record | `missing_evidence`; `not_applicable` when no records exist |
| `missing_component_breakdown` | tax_record | `missing_evidence` when total tax is positive but all components are zero |
| `duplicate_invoice_numbers` | invoice | `data_inconsistency` |
| `inconsistent_invoice_tax_totals` | invoice | `data_inconsistency` |
| `negative_tax_values` | tax_record | `data_inconsistency`; reversals belong in `tax_adjustments` |
| `missing_adjustment_refs` | adjustment | `missing_evidence` |
| `unreconciled_settlement_tax_deductions` | settlement | `review_required`; header GST is authoritative |
| `missing_place_of_supply` | invoice | `informational`; not modelled in this dataset |

## Readiness metric

`readiness_bps` is `satisfied applicable checks / applicable checks` expressed as an integer number of basis points using deterministic rounding. Checks marked `not_applicable` or `informational` are excluded from the applicable denominator. The controlled verifier asserted `typeof readiness_bps === integer` and that every returned status belongs to the exact set above.

## Evidence feed

`GET /api/v1/tax/intelligence/evidence` returns a paginated, authoritative evidence feed with source links across tax records, invoices, transactions, refunds and committed financial events. Evidence is cited; it is not presented as human or AI verification. Timeline entries come only from committed events.

## Controlled values

The SQL-vs-API report recorded `credit_adjustments` count `0` and total `0`, and confirmed that credit adjustments do not imply a tax effect. Reconciliation status values and data-quality status values both matched the exact allowed sets. `data/manifests/phase12_tax_verification.json` holds all `36` checks.

## Boundaries

A satisfied check is a data-consistency signal, not legal compliance. Missing place of supply, GSTIN or rate is reported honestly and never guessed. No Gemini/RAG explanation, external verification or filing is performed.
