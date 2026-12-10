# Phase 21 assistant conversation model

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Conversation prompt version: `phase21-assistant-v1`.

## Model

An `AIConversation` is a merchant-owned container with a stable ID, `user_id`, title, `context` JSONB, `preferences` JSONB, `pinned`, `archived`, `data_cutoff`, `last_message_at` and an optimistic `version` counter. Every read and mutation resolves the conversation by both ID and server-controlled merchant ID; a row owned by another user inside the same merchant is not returned.

`AIMessage` rows are `user` or `assistant` records tied to the conversation and merchant. Assistant rows carry the structured response, verification status, lifecycle status, retrieval request ID, financial period, model ID, usage, latency, response version, optional parent message and saved flag.

## Lifecycle

| Operation | Behavior |
| --- | --- |
| Create | Validates context anchors, writes an empty titled conversation, starts at version `1`, records audit and outbox events. |
| Read | Returns the conversation and paginated messages; history uses descending created-at cursors and returns items in chronological order. |
| Patch | Updates title, pinned, archived and context; increments the conversation version and records changed fields. |
| Delete | Removes merchant-scoped feedback, saved responses, response versions, citations, messages, conversation audit rows and the conversation itself in one transaction. |
| Ask | Commits the question and a `processing` assistant placeholder before retrieval and generation. |
| Regenerate | Locates the prior user question, creates a new assistant response with `parent_message_id` and an incremented `response_version`, and preserves the earlier response version. |

## Context anchoring

`AssistantContextIn` accepts settlement, transaction, payment, invoice, refund, document and report IDs plus an ISO period range and up to 12 free-form references. ID anchors are accepted only when the row exists for the current merchant. Free-form references are retained only when they resolve to a merchant-owned settlement reference, payment ID, invoice number or refund reference. Conversation context is merged with per-message context, and the resolved period is added before retrieval.

Period resolution uses, in order: explicit `period_start`/`period_end`; a prior bounded memory period when the question says previous or last week/month; otherwise a 30-day month-like or 7-day week-like window in Asia/Kolkata. If the current window contains no completed settlement, the latest recorded payout window is used and marked `fallback`.

## Status vocabulary

Reviewers describe answer support as `supported`, `unsupported`, `provider_unavailable` and `pending`. The implemented persisted enum is more granular: `processing`, `supported`, `partially_supported`, `insufficient_evidence`, `conflicting_evidence`, `clarification_required`, `provider_unavailable`, `validation_failed` and `cancelled`. `unsupported` and `pending` are review-level terms, not literal Phase 21 enum members: unsupported claims are rejected during citation validation, and pending work is the in-flight `processing`/stream state.

Verification status becomes `VERIFIED` only for `supported` answers with validated evidence; all other terminal states remain `UNVERIFIED`. Failures persist an explicit message and audit event instead of fabricated success.

## Interaction controls

- Streaming is the default workspace mode; single-response send is also available.
- `client_request_id` provides bounded idempotency: a repeated request returns the existing assistant message instead of duplicating work.
- `POST /requests/{request_id}/cancel` sets a process-local event; `CANCEL_EVENTS`/`CANCEL_LOCK` are not shared across workers.
- Feedback is one record per message and user; saved responses follow the same uniqueness rule.
- Markdown and JSON exports include the exact notice, message statuses, periods and evidence reference IDs.

## UI state and permissions

The workspace uses `assistant:read`, `assistant:converse`, `assistant:manage` and `assistant:diagnostics` to gate reading, asking, conversation management and diagnostics. URL state preserves `?view=` and the active conversation across SSE-driven invalidation. Viewer roles can read but cannot create conversations or use diagnostics; role failures return `403`, unauthenticated requests `401`, and foreign-tenant IDs `403`/`404`.
