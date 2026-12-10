# Phase 18 document API

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Base path: `/api/v1/documents`. All document endpoints require a real first-party session; merchant context comes from the session and never from a query parameter or request body. Reads are merchant-scoped, and exports/download responses are generated only from database-controlled storage keys and persisted evidence. Unauthenticated callers receive `401`; insufficient roles receive `403`; unknown or cross-tenant identifiers receive `404` rather than revealing existence. Invalid file types, malformed files and uploads above 20 MiB receive standardized validation errors such as `413` or `422` without leaking filesystem paths or internals.

## Endpoint inventory

```text
GET  /api/v1/documents/capabilities
GET  /api/v1/documents/templates
GET  /api/v1/documents/analytics
GET  /api/v1/documents/
POST /api/v1/documents/upload
POST /api/v1/documents/samples/generate
GET  /api/v1/documents/{documentId}
POST /api/v1/documents/{documentId}/process
POST /api/v1/documents/{documentId}/reprocess
POST /api/v1/documents/{documentId}/review
GET  /api/v1/documents/{documentId}/download
GET  /api/v1/documents/export
GET  /api/v1/documents/{documentId}/export
GET  /api/v1/documents/{documentId}/pages
GET  /api/v1/documents/{documentId}/text
GET  /api/v1/documents/{documentId}/tables
GET  /api/v1/documents/{documentId}/fields
GET  /api/v1/documents/{documentId}/validations
GET  /api/v1/documents/{documentId}/evidence
GET  /api/v1/documents/{documentId}/chunks
GET  /api/v1/documents/{documentId}/timeline
GET  /api/v1/documents/{documentId}/financial-matches
GET  /api/v1/documents/{documentId}/assistant-context
GET  /api/v1/documents/audit
GET  /api/v1/documents/jobs
GET  /api/v1/documents/export
```

The repeated `/export` entry represents the collection-level export surface; `/{documentId}/export` is the single-document export surface. Export formats cover CSV, XLSX and PDF as supported by the relevant endpoint. Binary downloads use sanitized, database-controlled storage keys: user-supplied filenames, URLs, relative paths and path traversal sequences are never resolved.

## Request and response conventions

Collection reads use the shared Phase 02+ collection contract: server-side filtering, sorting and pagination, with deterministic ordering. Date ranges and display times follow Asia/Kolkata while storage remains UTC. Amounts returned by the API are integer paise; no monetary value is represented as a floating-point number. Processing and reprocessing return the current job/document state and do not block the request for long-running extraction.

`capabilities` reports supported formats, the 20 MiB limit, installed extraction libraries and local OCR availability. `templates` and `samples/generate` expose the deterministic synthetic document dataset. `analytics` summarizes counts by status, type, validation finding and review state. Detail subresources expose pages, text, tables, fields, validations, evidence, chunks, timeline, financial matches and deterministic assistant context.

Review writes create audit records and committed-outbox events. They never update payments, settlements, invoices, refunds, tax records, bank instructions or configuration. Extraction text is untrusted: directives embedded in a document are handled as validation findings and ignored.

## Real-time behavior

Committed-outbox events are `document.uploaded`, `document.processing.started`, `document.processing.completed`, `document.processing.failed`, `document.reviewed` and `document.samples.generated`. The frontend event manager invalidates document keys while preserving `/documents?view=...` and `/documents/[documentId]?tab=...`. No Gemini answer generation, embeddings, vector retrieval or external notification is part of this API.
