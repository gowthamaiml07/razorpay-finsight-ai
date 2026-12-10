# Reconciliation evidence model

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

This is the cross-cutting evidence summary for Phase 17 reconciliation and Phase 18 document processing. Phase 17 details remain in `docs/PHASE17_EVIDENCE_MODEL.md`; document citation details remain in `docs/DOCUMENT_EVIDENCE_SCHEMA.md`.

## Phase 17 reconciliation evidence

Each reconciliation result links payments, settlements, refunds, invoices, fees, tax records and adjustments through a merchant-scoped evidence graph. Evidence endpoints expose source titles, deterministic explanations, calculation traces and relationship paths. Missing links remain `missing_evidence` rather than being silently filled. Assistant context exposes structured evidence and deterministic calculations only; Gemini-generated answers are unavailable.

## Phase 18 document evidence

Document evidence connects an extracted value, validation finding or read-only match candidate to a precise source location in PostgreSQL. The full citation object is `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`; inapplicable fields are null. Evidence chunks are capped at 900 characters with provenance preserved. Deterministic block, cell and checksum identifiers are derived from fixed bytes and versioned rules.

## Shared classification vocabulary

Phase 18 reuses the six Phase 17 classifications exactly:

- `recorded_financial_value`
- `deterministically_calculated_value`
- `historical_comparison`
- `statistical_estimate`
- `missing_evidence`
- `explicit_assumption`

`recorded_financial_value` is used only for values actually stored in authoritative records. `deterministically_calculated_value` is used for versioned calculations. Historical comparisons, statistical estimates and explicit assumptions remain visibly labelled. Missing evidence is never converted into a confident value.

## Trust and mutation boundary

Documents are untrusted evidence. Matching prefers exact identifiers before amount/date/reference candidates and remains read-only. Extracted text and OCR output cannot mutate reconciliation results, financial records, configuration, authorization, merchant context or external requests. A document match candidate is not a confirmed financial correction.

## Verification status

Smoke evidence recorded a `settlement_report` PDF text path, a scanned `settlement_report` through `rapidocr-onnxruntime`, a `gst_statement` CSV and a `payout_summary` XLSX processed with the exact Phase 18 notice. Citation completeness, classification coverage, checksum stability, tenant isolation, zero financial mutations and committed-outbox SSE preservation remain part of the final verification still being run.
