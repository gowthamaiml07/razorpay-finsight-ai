# Phase 18 document review workflow

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 review is a human-in-the-loop workflow over deterministic extraction evidence. It is available through `/documents/review` and `/documents/[documentId]`, with URL state preserved through committed-outbox SSE invalidation. A review decision changes document review state, notes and audit records only. It never creates or edits payments, settlements, invoices, refunds, tax records, bank instructions or accounting conclusions.

## Review states and queue

Documents begin at `uploaded`, then move through `queued`, `classifying`, `extracting_text`, `extracting_tables`, `extracting_fields`, `normalizing`, `validating`, `matching`, `chunking`, `indexing` and `completed`. Terminal failures use `failed` with `failure_code` and `failure_message`. Completed documents with validation findings, ambiguous match candidates or low-confidence classification are prioritized for review. The library, processing and review views use server-side filtering, sorting and pagination; URL state is authoritative.

Access is controlled by the real first-party session established in earlier phases. Merchant context is server-controlled. Insufficient roles receive `403`; cross-tenant identifiers receive not-found responses and are audited. Reviewers can inspect pages, extracted text, tables, fields, validations, evidence, chunks, timeline and financial matches before deciding.

## Review actions

| Action | Effect | Boundary |
| --- | --- | --- |
| Mark reviewed | Records reviewer, timestamp, decision and version context | No financial writes |
| Add note | Stores merchant-scoped review note with audit link | Text is not executed |
| Request reprocess | Starts a new bounded job with recorded versions | Prior evidence remains inspectable |
| Export | Produces CSV/XLSX/PDF from persisted evidence | No new financial conclusion |
| Download | Resolves database-controlled storage key only | No browser-supplied path |

Reprocessing is deterministic for the same bytes and versions. If versions change, old and new outputs remain distinguishable so reviewers can compare them. Partial failed output is labeled and never silently replaced by an assumed value.

## Evidence presentation

The detail view links each field and finding to page/block/table-cell citations. Match candidates show rule name, score, evidence classification and the authoritative record summary. Assistant context is deterministic evidence and calculations only; no Gemini-generated answer is present. Prompt-injection-like text is shown as a finding and ignored.

Committed-outbox events are `document.uploaded`, `document.processing.started`, `document.processing.completed`, `document.processing.failed`, `document.reviewed` and `document.samples.generated`. They invalidate document React Query keys while preserving `/documents?view=...` and `/documents/[documentId]?tab=...`.

Final verification must prove role enforcement, tenant isolation, audit completeness, URL preservation after SSE events, no financial mutation from review actions, and exact synthetic-notice rendering on every document surface.
