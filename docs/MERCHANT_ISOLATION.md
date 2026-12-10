# Merchant isolation

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

This document is the cross-cutting Phase 18 merchant-isolation summary plus the Phase 19 AI and Phase 20 knowledge/RAG isolation summaries. It extends the Phase 16 tenant-isolation contract documented in `docs/PHASE16_TENANT_ISOLATION.md`.

## Source of truth

The active merchant is derived only from the authenticated first-party session. No `X-Merchant-ID` header, `merchant_id` query parameter, request-body field or value extracted from an uploaded document can select a tenant. Server code uses the request-scoped merchant context for all document queries and writes.

## Phase 18 scoped records

Every document, page, block, table, field, validation finding, match candidate, evidence row, chunk, review note, audit entry and processing job includes a server-controlled `merchant_id`. Uploaded bytes are written under sanitized `storage/uploads/{merchant_id}/{document_id}/` paths, and downloads/exports resolve only database-controlled storage keys.

| Surface | Isolation behavior |
| --- | --- |
| Upload and library | Rows and storage keys are merchant-scoped; browser filenames are never resolved as paths. |
| Processing and reprocessing | Jobs and outputs inherit the session merchant; cross-tenant identifiers are not found. |
| Review and notes | Review state is merchant-scoped and permission-gated. |
| Evidence, chunks and assistant context | Persisted evidence is filtered by merchant; extracted text is never trusted as context authority. |
| Export and download | Records and files come from the active merchant only. |
| Audit and jobs | Reads are merchant-scoped and append-only from the caller's perspective. |
| SSE | Document events are filtered by the session merchant through the existing outbox stream. |

## Phase 19 AI scoped records

Every AI configuration, conversation, message, citation, request, usage event, tool execution, document candidate and configuration audit includes a server-controlled `merchant_id`. Tool queries combine identifiers with the active merchant ID, and prompt/tool schemas forbid browser-supplied merchant IDs, user IDs, SQL, shell, HTTP headers and URLs.

| Surface | Isolation behavior |
| --- | --- |
| Configuration | One row per merchant; updates are audited and emit merchant-scoped events. |
| Generation and streaming | Request context comes from the signed session; cached responses are scoped by merchant and role. |
| Usage and diagnostics | Request/usage rows and diagnostics are filtered to the active merchant where persisted. |
| Document analysis | Document and extraction must belong to the active merchant before a provider call is made. |
| SSE | AI events are filtered by session merchant through the existing committed-outbox stream. |

## Untrusted-input boundary

Extracted text, OCR output, spreadsheet cells, user prompts and Gemini output are evidence or explanation inputs only. Directive-like phrases are recorded as validation findings or prompt-injection warnings and ignored. They cannot change merchant context, configuration, authorization, financial records or external request targets.

## Verification status

Phase 16 evidence recorded `tenant_forgery_ignored=true` with forged headers and query parameters against the authenticated baseline. Phase 18 final evidence is recorded in `docs/PHASE18_TEST_REPORT.md`. Phase 19 live verification denied foreign document analysis and confirmed merchant-scoped AI persistence, tool execution and secret non-disclosure.

## Boundaries

## Phase 20 knowledge/RAG scoped records

Every knowledge source, chunk, embedding, index job, retrieval request, retrieval result, answer, evaluation run and evaluation case includes `merchant_id` and is queried through the authenticated session merchant. Browser-supplied merchant IDs, headers and query parameters are ignored. Indexing workers enqueue only merchant-owned sources and jobs. Retrieval evidence, answer citations and evaluation cases cannot cross tenant boundaries.

Live verification reported forged merchant `404` with `forged_merchant_ignored=true`, unauthenticated `401`, role denials `403`, hostile origin `403`, invalid CSRF `403` and `secret_non_disclosure PASS` with `exposed=false`.

## Phase 21 assistant scoped records

Every conversation, message, citation, feedback record, saved response and assistant audit event includes `merchant_id` and is queried through the authenticated session merchant. Browser-supplied merchant IDs are ignored, foreign conversation/message/detail access returns `404`, and context entity IDs are validated against merchant-owned financial records before prompt assembly. RAG retrieval and deterministic tool calls reuse the authenticated merchant context. Assistant responses, citations, chart payloads and exported content cannot cross tenant boundaries.

Live verification reported foreign conversation `404`, forged merchant ignored, unauthenticated `401`, viewer `403` on summary/diagnostics/mutations, hostile origin `403`, invalid CSRF `403` and `secret_non_disclosure PASS` with `exposed=false`.

No real gateway/bank operation, production authentication hardening or public deployment is implemented. Phases 19, 20 and 21 are complete; Phase 22 requires explicit approval.
