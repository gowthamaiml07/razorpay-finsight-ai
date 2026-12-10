# Phase 18 document validation rules

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 validation runs after normalization and before matching. It emits structured findings rather than silently repairing evidence. Findings are merchant-scoped, linked to document pages/blocks/tables/fields where possible, and exposed through `/documents/{documentId}/validations`. A finding can be informational, warning or blocking, but it never authorizes a write to a financial record.

## Required finding families

| Finding | Trigger | Result |
| --- | --- | --- |
| Required-field checks | Expected field for the classified type is missing | Warning or blocking finding; field stays missing |
| Amount sanity | Negative, non-parseable or inconsistent totals/components | Finding with citing excerpt and raw value |
| Date sanity | Invalid, impossible or out-of-range dates | Finding; no silent date substitution |
| Duplicate checksum | Repeated page, block, row or whole-file checksum | Finding; duplicate evidence preserved |
| Unsupported/invalid file | Disallowed format, corrupt file, failed parse or over 20 MiB | `failed` state with `failure_code`/`failure_message` |
| OCR unavailable/low-quality | OCR cannot load, render or recognize reliable text | Finding; limited evidence clearly labeled |
| Untrusted-text directives | Text attempts to change rules, roles, merchant context, records or external requests | Recorded and ignored |
| Reconciliation differences | Extracted values differ from matched financial records | Finding with both values and evidence classification |

Required-field expectations depend on the normalized classification from `phase18-classifier-v1`. For example, an `invoice` is expected to have an invoice number, date and total; a `settlement_report` is expected to have a settlement identifier and net amount. A low-confidence classification reduces automatic expectations but does not remove the need for review.

## Deterministic checks

Amounts are compared only after `Decimal` normalization to integer paise; no float comparison is used. Date ranges are evaluated deterministically with storage in UTC and display in Asia/Kolkata. Checksums cover raw bytes, page/block text and normalized rows. Reconciliation differences use the matching rules in `phase18-matching-v1` and are reported as evidence, not corrections.

Blocking findings move a document toward `failed` when processing cannot continue safely. Non-blocking findings leave the document `completed` but review-ready. In all cases, partial outputs remain inspectable with their pipeline stage and versions.

## Safety behavior

Validation treats all extracted content as untrusted. Prompt-injection-like phrases are captured as findings and ignored by classification, field extraction, matching, chunking and assistant context. Validation cannot change configuration, authorization, merchant context, financial records or external request targets.

Final verification must exercise each finding family with synthetic documents, confirm deterministic repeat output, confirm `failure_code`/`failure_message` on terminal failures, and confirm that reconciliation differences never mutate payments, settlements, invoices, refunds, tax records or bank instructions.
