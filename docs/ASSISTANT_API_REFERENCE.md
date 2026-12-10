# Assistant API reference

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). API base: `/api/v1`. Router prefix: `/assistant`.

## Authentication and authorization

All routes require a first-party opaque cookie session. Unsafe methods also require CSRF token and same-origin `Origin`/`Referer` checks. Merchant context comes from `get_merchant_context`; request bodies and query strings never select a merchant. Foreign merchant IDs and entity IDs return `404`, and forged `merchant_id` fields are ignored.

| Permission | Roles | Applied to |
| --- | --- | --- |
| `assistant:read` | Owner, Admin, Analyst, Viewer | Conversation/message reads, activity, saved, evidence, export, capabilities. |
| `assistant:converse` | Owner, Admin, Analyst | Create conversation, send/stream/regenerate message, feedback, save, cancel. |
| `assistant:manage` | Owner, Admin | Patch/archive/pin/delete conversation. |
| `assistant:diagnostics` | Owner, Admin, Analyst | Summary and diagnostics. |

Failed requests use the standardized API error envelope. A blocked provider does not mutate financial data and does not substitute local fake answers.

## Endpoints

| Method | Path | Permission | Parameters / body | Response |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/assistant/summary` | `assistant:diagnostics` | None. | `AssistantSummaryOut`: conversation/message/status/saved counts, latest conversation, cutoff, version. |
| `GET` | `/api/v1/assistant/capabilities` | `assistant:read` | None. | Version, tool names/count, persistence, streaming, cancellation, regeneration, saved/feedback flags, export formats, mutation/hidden-reasoning flags, limitations. `provider_model` is deliberately `null` here. |
| `GET` | `/api/v1/assistant/diagnostics` | `assistant:diagnostics` | None. | `AssistantDiagnosticsOut`: configured provider model, prompt version `phase21-assistant-v1`, calculation version, bounds, latency averages, counters, limitations. |
| `GET` | `/api/v1/assistant/activity` | `assistant:read` | `page=1..10000`, `page_size=1..200`, optional `action` max 80 chars. | Paginated merchant-scoped assistant audit events. |
| `GET` | `/api/v1/assistant/saved` | `assistant:read` | `page`, `page_size`. | Paginated saved review-only responses. |
| `GET` | `/api/v1/assistant/conversations` | `assistant:read` | `page`, `page_size`, optional `search` max 120 chars, `archived=false`. | `AssistantConversationListOut`. |
| `POST` | `/api/v1/assistant/conversations` | `assistant:converse` | `AssistantConversationIn`: `title` max 200, `context`. | `201` `AssistantConversationOut`. |
| `GET` | `/api/v1/assistant/conversations/{conversation_id}` | `assistant:read` | Path ID. | `AssistantConversationOut`. |
| `PATCH` | `/api/v1/assistant/conversations/{conversation_id}` | `assistant:manage` | `AssistantConversationPatch`: `title`, `pinned`, `archived`, `context`. | `AssistantConversationOut`. |
| `DELETE` | `/api/v1/assistant/conversations/{conversation_id}` | `assistant:manage` | Path ID. | Notice and deletion result. |
| `GET` | `/api/v1/assistant/conversations/{conversation_id}/messages` | `assistant:read` | `limit=1..200`, optional `cursor` max 120 chars. | `AssistantMessageListOut` with `next_cursor`. |
| `POST` | `/api/v1/assistant/conversations/{conversation_id}/messages` | `assistant:converse` | `AssistantMessageIn`. | `201` `AssistantMessageOut`; runs synchronously. |
| `POST` | `/api/v1/assistant/conversations/{conversation_id}/stream` | `assistant:converse` | `AssistantMessageIn`. | `text/event-stream` frames; see `ASSISTANT_STREAMING_ARCHITECTURE.md`. |
| `POST` | `/api/v1/assistant/requests/{request_id}/cancel` | `assistant:converse` | Path request ID. | `AssistantCancelOut`: `cancelled` or `not_running`. |
| `POST` | `/api/v1/assistant/messages/{message_id}/feedback` | `assistant:converse` | `{ helpful: boolean, note?: string|null }`, note max 1000 chars. | `AssistantFeedbackOut`. |
| `POST` | `/api/v1/assistant/messages/{message_id}/save` | `assistant:converse` | `saved=true` query flag. | `AssistantSaveOut`. |
| `POST` | `/api/v1/assistant/messages/{message_id}/regenerate` | `assistant:converse` | Path message ID. | `201` new versioned `AssistantMessageOut`. |
| `GET` | `/api/v1/assistant/messages/{message_id}/evidence` | `assistant:read` | Path message ID. | `AssistantEvidenceOut` with evidence items and total. |
| `GET` | `/api/v1/assistant/conversations/{conversation_id}/export` | `assistant:read` | `export_format=markdown|json`. | `AssistantExportOut` with filename and content. |

## Message input

`AssistantMessageIn`:

- `content`: 3–12000 characters.
- `context`: `AssistantContextIn`; all entity IDs are validated against the server merchant.
- `client_request_id`: optional idempotency key, max 80 characters; a matching assistant message is returned instead of creating a duplicate.
- `strategy`: `auto`, `exact`, `keyword`, `semantic`, or `hybrid`; default `auto`.

`AssistantContextIn` accepts `settlement_id`, `transaction_id`, `payment_id`, `invoice_id`, `refund_id`, `document_id`, `report_id`, `period_start`, `period_end`, and up to 12 `references`. References are retained only when they match a merchant-owned settlement reference, payment ID, invoice number, or refund reference.

## Response status model

Assistant message statuses are `processing`, `supported`, `partially_supported`, `insufficient_evidence`, `conflicting_evidence`, `clarification_required`, `provider_unavailable`, `validation_failed`, and `cancelled`. A response is marked verified only for `supported`; every other status remains unverified for review.

Every authoritative payload carries the exact Phase 21 notice. Structured responses add findings, integer-paise calculation traces, evidence, citations, charts, missing evidence, conflicts, follow-ups, limitations, validation metadata, retrieval/RAG IDs, provider model, and data cutoff.

## Rate limits and bounds

- 20 message requests per minute per user, enforced in process with HTTP `429 assistant_rate_limited`.
- Context memory: latest 8 non-processing, non-cancelled messages; content truncated to 600 characters; up to 8 extracted references.
- Question input is bounded by configured `gemini_max_input_chars`.
- Citations persisted per message: 12 maximum; message evidence refs: 12 maximum.
- Deterministic tool outputs: 6 maximum appended; RAG retrieval `top_k=8`.

## Verification evidence

Authoritative checks cover the six summary endpoints, exact notice, safe capabilities, streaming, review controls, SSE invalidation with preserved `?view=`, unauthenticated `401`, viewer `403`, CSRF/origin denial, tenant forgery rejection, and committed-outbox events `assistant.conversation.created` and `assistant.message.completed`.

## Accuracy caveats

- The stream wire protocol emits `event: stage` with six stage values; it does not emit a literal `assistant_stage` event or `tool`/`rag`/`model`/`persist` stage names.
- `/assistant/capabilities` returns `provider_model: null`; the configured model is exposed through diagnostics and generated response metadata when available.
- The in-memory cancellation registry is process-local and is not safe across multiple worker processes.
