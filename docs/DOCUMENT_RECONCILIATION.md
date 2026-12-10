# Phase 18 document reconciliation intelligence

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 document reconciliation compares extracted evidence with authoritative financial records and with Phase 17 reconciliation context. It is a review aid, not a correction engine. It does not create or edit payments, settlements, invoices, refunds, tax records or bank instructions, and it does not produce official filings or accounting advice.

## Comparison model

The matching stage (`phase18-matching-v1`) proposes candidates using exact identifiers first, then amount/date/reference candidates. Reconciliation then compares normalized fields from `phase18-document-extraction-v1` against the matched record values. Money is compared as integer paise; dates are stored in UTC and displayed in Asia/Kolkata. Differences are deterministic and are exposed as findings with both values, source citations and an evidence classification.

| Comparison | Example | Outcome |
| --- | --- | --- |
| Gross amount | Document gross vs settlement gross | Difference finding with both values |
| Net amount | Document net vs payout net | Difference finding and review flag |
| Taxes | Invoice CGST/SGST/IGST vs stored components | Component-level difference finding |
| Fees | Fee note vs processing fee deduction | Difference finding with evidence |
| Refund | Refund advice vs refund record | Difference or missing-evidence finding |
| Identifiers | Document reference vs record reference | Exact match, candidate or mismatch |

Missing evidence is preserved explicitly. If a document claims a value that cannot be tied to an authoritative record, the result is `missing_evidence`, not an inferred match. If a value comes from an existing record, it is `recorded_financial_value`. If it comes from a versioned calculation, it is `deterministically_calculated_value`. Historical, statistical and explicit-assumption classifications are used only with visible labels and never promoted to recorded values.

## Relationship to Phase 17

Phase 17 reconciliation remains authoritative for reconciliation runs and discrepancy rules. Phase 18 only links document evidence to those outputs. A document can explain a Phase 17 discrepancy, but it cannot close, alter or reopen it automatically. Review notes remain local to the document workflow and audit trail.

## Review and export

Differences appear in the document detail reconciliation/financial-matches views, validation findings, evidence records and deterministic assistant context. CSV, XLSX and PDF exports include only persisted values and citations; they do not generate new conclusions. Committed-outbox events invalidate document queries while preserving `/documents?view=...` and detail `?tab=...`.

All document text is untrusted. Directive-like phrases in extracted content are recorded as findings and ignored. Final verification must confirm that reconciliation differences are stable across repeat processing, that every difference has a citation and evidence classification, and that no financial record is mutated by upload, processing, matching, review or export.
