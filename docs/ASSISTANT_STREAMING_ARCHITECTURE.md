# Assistant streaming architecture

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Streaming endpoint: `POST /api/v1/assistant/conversations/{conversation_id}/stream`.

## Purpose

Streaming exposes progress for a long-running, evidence-grounded answer while PostgreSQL remains the source of truth. The first `started` frame assigns a request ID and message ID; the terminal `completed`, `cancelled`, or `error` frame carries the authoritative persisted result or a sanitized error category.

## Transport

| Header | Value |
| --- | --- |
| `Content-Type` | `application/json` |
| `Accept` | `text/event-stream` |
| `X-Requested-With` | `XMLHttpRequest` |
| `X-CSRF-Token` | Session CSRF token |
| Cookie | First-party opaque session cookie |

Response headers: `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`, media type `text/event-stream`.

Each frame contains an event line and a JSON `data:` payload validated by `AssistantStreamEventOut`. Frames include the exact Phase 21 notice, `request_id`, and `message_id`.

## Event sequence

| Event | When | Payload |
| --- | --- | --- |
| `started` | Immediately after the authenticated request prepares the user and assistant messages. | Request and message IDs. |
| `stage` | Before each major pipeline step. | `stage` name plus request/message IDs. |
| `completed` | After the assistant response is committed. | Full `AssistantMessageOut`. |
| `cancelled` | When cancellation is observed before retrieval or during calculation. | Full `AssistantMessageOut` with `status=cancelled`. |
| `error` | On a sanitized `APIError` or unexpected exception. | `error_category`; provider internals are not leaked. |

Idle frames emit `: keep-alive\n\n` while the worker remains active. The server stops after the first terminal frame and cleans up the request-local cancellation event in a `finally` block.

## Stage names

The six named stages are emitted in order:

1. `understanding_question`
2. `retrieving_financial_records`
3. `searching_supporting_documents`
4. `calculating_financial_results`
5. `validating_evidence`
6. `preparing_response`

The browser renders them with underscores replaced by spaces in the live status indicator. These names are also recorded in message latency metadata.

## Server execution model

`prepare_message` validates the conversation and merchant-scoped context, applies the per-user rate limit, builds bounded conversation memory, resolves the financial period in Asia/Kolkata, persists the user and `processing` assistant messages, commits, and registers a cancellation event. A `threading.Thread` performs retrieval, tool execution, RAG generation, citation validation, and persistence. A bounded `queue.Queue` forwards stage and terminal frames to the response generator.

The non-stream `POST .../messages` route uses the same `prepare_message` and `complete_message` pipeline without frame forwarding.

## Cancellation

`POST /api/v1/assistant/requests/{request_id}/cancel` verifies that the request ID belongs to a merchant-owned `AIMessage`, then sets a `threading.Event`. The worker checks cancellation before retrieval and after calculation. The browser also aborts its `fetch` via `AbortController`.

Cancellation writes a `cancelled` message, an `assistant.message.cancelled` audit row, and a committed-outbox event before returning. If no process-local event is registered, the endpoint returns `not_running`.

## Authoritative synchronization

Token-level frames are progress only. Authoritative React Query refetches are driven by committed-outbox events through the shared SSE manager:

- Event family: `assistant`.
- Event types: `assistant.conversation.created`, `assistant.conversation.updated`, `assistant.conversation.deleted`, `assistant.message.completed`, `assistant.message.failed`, `assistant.message.cancelled`.
- Invalidated keys: assistant root, conversations, individual conversation, messages, evidence, summary, diagnostics, activity, saved responses, and live simulation events.
- The active `?view=...` URL is not changed by invalidation.

## Failure handling

Provider, validation, and unexpected errors persist a safe message such as “The assistant could not complete this response. Authoritative financial records were not modified.”, emit `assistant.message.failed`, and return a sanitized `error_category`. Errors are surfaced as toasts; no fake success response is substituted.

## Accuracy caveats

- The implementation does not define a literal `assistant_stage` SSE event or statuses named `started`, `tool`, `rag`, `model`, `persist`, `completed`, `error`, and `cancelled` as stage values. `started`/`completed`/`error`/`cancelled` are event names; the six stage values are listed above.
- Cancellation is process-local and in-memory; it is not coordinated across multiple backend workers or restarts.
- SSE outbox invalidation is authoritative; the `stage` frames themselves do not update financial totals.
