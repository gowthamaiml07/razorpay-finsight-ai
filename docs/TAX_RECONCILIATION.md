# Tax reconciliation

Phase 12 has two reconciliation layers: the legacy tax-record benchmark view and a new SQL-backed `reconciliation-v2` workspace. Both are deterministic readiness views over PostgreSQL; neither prepares or submits a GST return.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Legacy benchmark reconciliation

`GET /api/v1/tax/intelligence/reconciliation` emits one row per reference type:

- Declared tax is `sum(total_tax_paise)` for the cohort.
- Expected tax is the deterministic benchmark from linked transaction or invoice fields.
- Difference is `declared_tax_paise + signed_adjustment_paise - expected_tax_paise`.
- Status is `matched`, `variance`, `missing` or `no_records`; overall priority is `missing`, `variance`, `no_records`, `matched`.

This view is retained for backwards compatibility. The filing-checklist endpoint remains the documented legacy bottleneck.

## Reconciliation v2

`GET /api/v1/tax/intelligence/reconciliation-v2` performs SQL-backed deterministic checks over persisted evidence. Exact statuses are `matched`, `difference_detected`, `missing_evidence`, `not_applicable` and `requires_review`.

| Check | Comparison | Meaning of a non-match |
| --- | --- | --- |
| `invoice_tax_header_vs_item_sum` | `invoices.tax_amount_paise` vs sum of invoice item tax | `difference_detected` |
| `recorded_rate_expected_tax_vs_recorded_tax` | Integer half-up expected tax from rate basis points vs recorded item tax | `difference_detected` |
| `fee_gst_vs_settlement_item_gst` | Processing-fee tax record vs allocated settlement item GST evidence | `difference_detected` |
| `settlement_header_gst_vs_item_gst` | `settlements.gst_amount_paise` vs item GST evidence | `requires_review`; header remains authoritative |
| `refund_processed_without_signed_tax_adjustment` | Processed refunds vs signed tax adjustment rows | `missing_evidence` |
| `duplicate_tax_reference` | Merchant/reference type/reference ID uniqueness | `difference_detected` |
| `invalid_gst_components_or_tax_totals` | Component signs and component sum | `difference_detected` |
| `tax_record_without_linked_source` | Tax record reference vs transaction or invoice | `missing_evidence` |

Overall status priority is `missing_evidence`, then `difference_detected`, then `requires_review`, otherwise `matched`. Each row includes `record_count`, `recorded_paise`, `expected_paise`, `difference_paise`, evidence description, sample record IDs, a note and a source path.

## Controlled verification

The SQL-vs-API script confirmed the exact v2 status set and integer readiness reporting. Controlled 365-day values included:

- Legacy declared tax `905257452` paise, adjusted tax `905235780` paise.
- Processing-fee GST `2517776` paise against `10003` records.
- Invoice GST `60112935` paise against `1229` eligible invoices.
- Settlement count `907`, settlement header GST `3133255` paise; header never double-counted with item GST.
- Refund signed total `-21672` paise with `24` unique allocation keys.
- Credit adjustments `0`, with `tax_effect_inferred: false`.

## Boundaries

Differences are review signals, not proof of a filing error. No external GST service, official reconciliation, legal determination or tax advice is involved.
