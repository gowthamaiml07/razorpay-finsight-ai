# Phase 18 document processing architecture

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 adds database-backed document ingestion and evidence extraction to FinSight AI. Application version is `1.0.0-phase18`; the migration is `c18d1e2f3a4b` with down revision `b17c1d2e3f4a`. Processing is identified by extraction version `phase18-document-extraction-v1`, classifier version `phase18-classifier-v1` and matching version `phase18-matching-v1`. These versions are persisted with outputs so that a review can tell which deterministic rules produced a value.

PostgreSQL remains the source of truth. Every document, page, block, table, field, finding, match, evidence chunk, review note and audit entry is merchant-scoped with server-controlled `merchant_id`. Uploaded bytes are never parsed as instructions: extracted text is untrusted evidence only. It cannot change configuration, authorization, merchant context, financial records or external requests. Prompt-injection-like phrases are recorded as validation findings and ignored.

## Processing lifecycle

| Stage | Meaning | Typical output |
| --- | --- | --- |
| `uploaded` | Request validated and file persisted | Document row, sanitized storage key |
| `queued` | Work accepted by the local job layer | Job record and retry metadata |
| `classifying` | Deterministic keyword scoring runs | Normalized document type and score |
| `extracting_text` | PDF/text/OCR path produces page text | Pages, blocks, checksums |
| `extracting_tables` | CSV/XLSX or PDF text tables parsed | Tables, rows, cells |
| `extracting_fields` | Labels and cells mapped to financial fields | Field values with provenance |
| `normalizing` | Values converted to canonical types | Integer paise, UTC timestamps |
| `validating` | Required, sanity, duplicate and trust checks | Validation findings |
| `matching` | Extracted values compared to financial records | Candidates and evidence classification |
| `chunking` | Evidence split into bounded chunks | Chunks of at most 900 characters |
| `indexing` | Citation and assistant context assembled | Queryable evidence index |
| `completed` | All stages finished without terminal failure | Review-ready document |

Failures terminate at `failed` with `failure_code` and `failure_message`; partial outputs remain visible for diagnosis and must not be silently treated as successful.

## Data flow

Uploads are limited to 20 MiB and restricted to PDF, PNG/JPG/JPEG/WEBP, CSV, XLSX and TXT/MD. Files are stored only under `storage/uploads/{merchant_id}/{document_id}/` using sanitized names. Downloads resolve database-controlled storage keys only; browser-provided paths are never accepted.

The API exposes capabilities, templates, analytics, upload/library, processing, review, evidence, chunks, timeline, matches, assistant context, audit, jobs and exports. Frontend routes are `/documents`, `/documents/upload`, `/documents/library`, `/documents/processing`, `/documents/review`, `/documents/templates`, `/documents/evidence`, `/documents/history` and `/documents/[documentId]`.

Committed-outbox events are `document.uploaded`, `document.processing.started`, `document.processing.completed`, `document.processing.failed`, `document.reviewed` and `document.samples.generated`. They invalidate document React Query keys while preserving `/documents?view=...` and detail `?tab=...`. Phases 05–17 behavior, SSE semantics and financial integrity rules remain unchanged. No Gemini, embeddings, vector retrieval, RAG, AI-generated answers, real bank/Razorpay integration, production authentication or public deployment is included.
