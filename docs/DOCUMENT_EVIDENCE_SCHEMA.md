# Phase 18 document evidence schema

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Phase 18 evidence records connect an extracted value, validation finding or match candidate to its source and to authoritative financial context. They are stored in PostgreSQL, merchant-scoped with server-controlled `merchant_id`, and exposed through `/documents/{documentId}/evidence` and the deterministic assistant context endpoint. Evidence is not advice and is not an AI-generated answer.

## Evidence record fields

| Field | Purpose |
| --- | --- |
| `document_id`, `merchant_id` | Ownership and isolation |
| `evidence_id` | Stable identifier for citations and relationships |
| `source` | Document key, page/block or table source |
| `page_number`, `block_id`, `table_id`, `row`, `column` | Precise location where applicable |
| `excerpt` | Verbatim extracted text or cell value |
| `checksum` | Deterministic checksum over the source excerpt/raw bytes |
| `classification` | Phase 17 evidence classification |
| `label`, `value`, `unit` | Normalized field or calculation result |
| `explanation` | Deterministic rule explanation |
| `rule/version` | Extractor, classifier or matcher version |
| `related_record` | Optional read-only financial record reference |

The full citation object is `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`. Fields that do not apply are null rather than fabricated. Monetary values are integer paise; timestamps are UTC internally and Asia/Kolkata for display.

## Classification reuse

Evidence classifications are reused exactly from Phase 17:

- `recorded_financial_value`
- `deterministically_calculated_value`
- `historical_comparison`
- `statistical_estimate`
- `missing_evidence`
- `explicit_assumption`

`recorded_financial_value` is used only for values actually stored in authoritative records. `deterministically_calculated_value` is used for versioned calculations. `historical_comparison`, `statistical_estimate` and `explicit_assumption` always remain visibly labeled. `missing_evidence` is preserved when a required value or link is absent; the system does not fill the gap silently.

## Trust and lifecycle

All document-derived evidence is untrusted input. Directive-like text is recorded as a validation finding and ignored; it cannot change configuration, authorization, merchant context, financial records or external requests. Evidence generation is deterministic for fixed bytes and versions, and evidence chunks are capped at 900 characters with preserved citation metadata.

Evidence is created during indexing, updated only through reprocessing with new version context, and linked to timeline and audit entries. Exports include persisted evidence and citations; assistant context exposes the same structured evidence without generated financial advice. Phase 18 final verification is recorded in `docs/PHASE18_TEST_REPORT.md`.

## Phase 19 AI candidate records

`ai_document_candidates` extends the evidence model with review-only model output. Each row stores merchant ID, document ID, request ID, field name, candidate value, original extraction text, confidence, optional page/source reference, model ID, validation status (`supported`/`conflict`) and review status (`unreviewed` initially). AI candidate evidence is marked unverified, requires human review and cannot overwrite Phase 18 extracted fields or any authoritative financial record. See `docs/AI_MULTIMODAL_DOCUMENT_ANALYSIS.md`.
