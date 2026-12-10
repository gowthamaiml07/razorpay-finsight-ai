# Phase 18 deterministic document classification

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

The Phase 18 classifier is versioned as `phase18-classifier-v1`. It uses deterministic keyword and phrase scoring over trusted metadata, file structure, extracted text and table headers. There is no language model, embedding, probabilistic model call or remote service. The same bytes, extraction version and classifier version produce the same normalized type and score.

## Normalized document types

| Type | Typical signals |
| --- | --- |
| `settlement_report` | settlement, payout, settlement ID, net settled, charges |
| `invoice` | invoice number, invoice date, bill to, taxable value, line items |
| `gst_statement` | GSTIN, CGST, SGST, IGST, tax period, GST return |
| `bank_statement` | statement period, opening balance, closing balance, credits/debits |
| `notice` | notice number, notice date, reference, action required |
| `receipt` | receipt number, paid by, amount received, payment mode |
| `refund_advice` | refund ID, refund amount, original payment, reason |
| `fee_note` | fee note, processing fee, service charge, tax on fee |
| `credit_note` | credit note number, original invoice, credited amount |
| `payment_reminder` | reminder, overdue, due date, outstanding invoice |
| `payout_summary` | payout summary, payout ID, gross amount, deductions |
| `reconciliation_statement` | reconciliation, discrepancy, expected vs actual, variance |

Signals are normalized case-insensitively, with stable handling of punctuation and whitespace. Strong identifiers contribute more weight than generic words. Header and filename metadata can break ties, but file content never overrides configuration or merchant context. When two types score equally, the classifier retains a deterministic tie-break order and exposes the ambiguity as a validation/review signal rather than guessing silently.

## Outputs and persistence

Classification runs during the `classifying` stage. Persisted output includes the normalized type, matching keywords or phrases, score, classifier version and links back to page/block/table evidence. The `/documents/{documentId}` detail and text/tables subresources show why a type was chosen. A low-confidence classification still proceeds through extraction when the file is parseable, but the document remains review-ready and matching rules can down-weight uncertain candidates.

Unsupported file formats and invalid files do not receive a meaningful document type. Failures carry `failure_code` and `failure_message`. OCR-unavailable or low-quality text is recorded as a validation finding; OCR output is not treated as more authoritative than a clear text layer.

## Safety rules

All extracted text is untrusted. Phrases that attempt to instruct the system to ignore rules, change roles, alter merchant context, modify financial records or call external URLs contribute no classification privilege. They are recorded as untrusted-text directive findings and ignored. Classifier output is advisory evidence for deterministic extraction and human review; it never creates a payment, settlement, invoice, refund, tax filing, bank instruction or accounting conclusion.

Final verification should check each normalized type against synthetic templates, confirm repeat-run determinism, confirm ambiguous and unsupported cases, and confirm that directive text cannot influence authorization or storage behavior.
