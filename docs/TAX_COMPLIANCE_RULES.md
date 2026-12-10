# Tax compliance rules

Phase 12 compliance views are readiness indicators derived from persisted records and deterministic rules. They are not AI verification, legal review, GST filing or tax advice.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Legacy deterministic anomalies

All legacy anomalies use `severity = warning` and `source = deterministic_rule`. The API returns at most 200 items while retaining the uncapped `total`.

- `missing_source`: tax record has no linked transaction or invoice. Further checks are skipped for that record.
- `tax_period_inconsistent`: source capture/issue period differs from `tax_records.tax_period`.
- `gst_variance`: `adjusted_tax_paise` differs from the deterministic expected tax benchmark.
- `tax_period_inconsistent` on adjustments: signed adjustment period differs from its tax record's period.
- `missing_tax_record`: a captured, partially refunded or refunded transaction in the cohort lacks fee/sale tax records, or an in-window invoice lacks an invoice tax record.

## Legacy reconciliation and filing checklist

- Reconciliation produces one row per requested reference type with declared, expected, signed-adjusted and difference values.
- Status is `missing`, `matched`, `variance` or `no_records`; overall priority is `missing`, `variance`, `no_records`, `matched`.
- Filing checklist items are `tax_records_present`, `source_links`, `reconciliation`, `anomaly_review`, `period_consistency`, `gstin_capture`, `event_continuity` and `filing_submission`.
- `filing_submission` is always `unavailable`; this prototype does not prepare or submit GST returns.

## Reconciliation v2

`GET /reconciliation-v2` uses exact statuses `matched`, `difference_detected`, `missing_evidence`, `not_applicable` and `requires_review`. Checks cover invoice header versus item tax, recorded rate versus expected tax, processing-fee GST versus settlement-item GST, settlement header versus item GST, processed refunds without signed adjustments, duplicate tax references, invalid components/totals and missing source links. Overall status priority is `missing_evidence`, `difference_detected`, `requires_review`, otherwise `matched`.

## Data quality

`GET /data-quality` uses exact statuses `informational`, `data_inconsistency`, `missing_evidence`, `review_required`, `satisfied` and `not_applicable`. Checks include missing GSTIN, missing invoice rate basis points, missing taxable amounts, missing component breakdown, duplicate invoice numbers, inconsistent invoice tax totals, negative tax values, missing adjustment references, unreconciled settlement tax deductions and the informational missing place-of-supply limitation. `readiness_bps` is an integer basis-point ratio of satisfied applicable checks.

## Deterministic insights

Insights compare current and previous windows and produce stable rule IDs, severity, descriptions, integer paise/basis-point changes, evidence strings, suggested internal actions and source paths. They are rule outputs, not generated explanations or AI claims.

## Accountant review workflow

Migration `c7f0a9d4e1b8` added merchant-scoped `tax_review_notes` and `tax_review_reminders`. Notes use statuses `not_reviewed`, `under_review`, `reviewed_internally` and `additional_evidence_required`; reminders track title, FY, optional period, due date and completion. These records support internal review only and are not statutory filings.

## Evidence boundaries

- Evidence links cite persisted tax records, linked transactions/invoices, refunds, settlements and committed financial events.
- Timeline entries are committed events, not inferred activity.
- Simulated records are labelled and never presented as verified filings or live merchant data.
- No Gemini/RAG, external GST service, production authentication, official e-invoice/e-waybill or public filing integration is used.
