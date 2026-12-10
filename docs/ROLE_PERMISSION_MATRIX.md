# Role permission matrix

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

This document is the cross-cutting Phase 18 role summary for document surfaces plus the Phase 19 AI permission summary. It complements the Phase 16 deny-by-default authorization model and does not replace the detailed phase matrices in `docs/PHASE16_RBAC_MATRIX.md` and `docs/PHASE17_PERMISSIONS.md`.

## Document permissions

| Permission | Owner | Admin | Analyst | Viewer |
| --- | --- | --- | --- | --- |
| `document:read` | Allowed | Allowed | Allowed | Allowed |
| `document:download` | Allowed | Allowed | Allowed | Allowed |
| `document:upload` | Allowed | Allowed | Allowed | Denied |
| `document:process` | Allowed | Allowed | Allowed | Denied |
| `document:review` | Allowed | Allowed | Allowed | Denied |
| `document:generate_samples` | Allowed | Allowed | Allowed | Denied |
| `document:manage` | Allowed | Allowed | Denied | Denied |

Unknown roles resolve to an empty permission set. Unauthenticated callers receive `401`; insufficient roles receive `403`. All unsafe methods require the first-party CSRF token and origin checks from Phase 16.

## `/api/v1/documents` resolution

| Request family | Required permission |
| --- | --- |
| Safe reads other than export/download/assistant context | `document:read` |
| `/export`, `/download` and `/assistant-context` | `document:download` |
| `POST /upload` | `document:upload` |
| `POST /samples/generate` | `document:generate_samples` |
| `POST /{documentId}/review` and `/notes` | `document:review` |
| `POST /{documentId}/process` and `/reprocess` | `document:process` |
| Other unsafe document methods | `document:manage` |

Browser routes use the same backend authorization boundary. Hiding a control in the UI is not the security control; the API resolves the permission before execution.

## Phase 19 AI permissions

| Permission | Owner | Admin | Analyst | Viewer |
| --- | --- | --- | --- | --- |
| `ai:read` | Allowed | Allowed | Allowed | Allowed |
| `ai:generate` | Allowed | Allowed | Allowed | Denied |
| `ai:analyze_documents` | Allowed | Allowed | Allowed | Denied |
| `ai:usage` | Allowed | Allowed | Allowed | Denied |
| `ai:configure` | Allowed | Allowed | Denied | Denied |
| `ai:manage` | Allowed | Allowed | Denied | Denied |

| Request family | Required permission |
| --- | --- |
| Safe status, models, capabilities, config and tools reads | `ai:read` |
| `PATCH /ai/config` | `ai:configure` |
| `POST /ai/test-connection`, `/ai/generate`, `/ai/stream` and `/ai/requests/{id}/cancel` | `ai:generate` |
| `POST /ai/documents/{documentId}/analyze` | `ai:analyze_documents` |
| Request history, detail, usage and diagnostics | `ai:usage` |

Unknown roles resolve to an empty permission set. Streaming also repeats the unsafe-request session, CSRF and origin checks in a detached context before the response starts.

## Phase 20 knowledge/RAG permissions

| Permission | Owner | Admin | Analyst | Viewer |
| --- | --- | --- | --- | --- |
| `knowledge:read` | Allowed | Allowed | Allowed | Allowed |
| `knowledge:retrieve` | Allowed | Allowed | Allowed | Allowed |
| `knowledge:index` | Allowed | Allowed | Allowed | Denied |
| `knowledge:evaluate` | Allowed | Allowed | Allowed | Denied |
| `knowledge:manage` | Allowed | Allowed | Denied | Denied |
| `knowledge:diagnostics` | Allowed | Allowed | Denied | Denied |

Safe knowledge summaries, source/chunk reads, retrieval requests, answer generation, request history and retrieval evidence are available to roles with read/retrieve grants. Indexing and evaluation mutations require the corresponding write grants. Diagnostics and source exclusion/management are limited to owner and admin. Verified live statuses were viewer read `200`, viewer retrieve `200`, viewer index/evaluation/diagnostics `403`, unauthenticated `401`, invalid CSRF `403`, hostile origin `403` and forged merchant `404`.

## Phase 21 assistant permissions

| Permission | Owner | Admin | Analyst | Viewer |
| --- | --- | --- | --- | --- |
| `assistant:read` | Allowed | Allowed | Allowed | Allowed |
| `assistant:converse` | Allowed | Allowed | Allowed | Denied |
| `assistant:manage` | Allowed | Allowed | Denied | Denied |
| `assistant:diagnostics` | Allowed | Allowed | Allowed | Denied |

Conversations, messages, evidence, activity, saved responses and export require `assistant:read`. Send, stream, cancel, feedback, save and regenerate require `assistant:converse`. Conversation patch/archive/pin/delete require `assistant:manage`; summary and diagnostics require `assistant:diagnostics`. Verified live statuses were viewer read `200`, viewer summary/diagnostics/mutations `403`, anonymous `401`, invalid CSRF `403`, hostile origin `403` and foreign conversation `404`.

## Verification status

Phase 18 permission behavior is finalized in `docs/PHASE18_TEST_REPORT.md`. Phase 19 live verification confirmed owner/analyst generation, viewer `403`, anonymous `401`, invalid CSRF `403`, hostile origin `403`, foreign document denial and secret non-disclosure. Phase 20 live verification confirmed viewer read/retrieve, viewer write denial, anonymous `401`, CSRF/origin/tenant denial and secret non-disclosure. Phase 21 live verification confirmed viewer read `200`, viewer summary/diagnostics/mutations `403`, anonymous `401`, CSRF/origin denial, foreign conversation `404` and secret non-disclosure. All unsafe methods require the first-party CSRF token and origin checks from Phase 16.

## Boundaries

Document review can change review state, notes, audit rows and committed-outbox events only. Gemini can create review-only document candidates and metadata rows; it cannot mutate payments, settlements, refunds, invoices, tax records, configuration, authorization or merchant context. Phase 20 indexing and RAG can persist knowledge/index/request/answer/evaluation metadata and committed-outbox events only; retrieved evidence and generated answers never mutate authoritative financial records. Phase 21 can persist assistant conversation, message, citation, feedback, saved response and audit metadata plus committed-outbox assistant events only; generated explanations never mutate authoritative financial records. No MFA, production authentication hardening, real gateway/bank operation or public deployment is implemented.
