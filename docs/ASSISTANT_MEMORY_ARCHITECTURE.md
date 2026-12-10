# Phase 21 assistant memory architecture

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Bounded context limit: `8` messages. Request limit: `20` per `60` seconds per user.

## Purpose

Assistant memory is conversation-scoped continuity, not a persistent profile or learned financial state. It helps resolve follow-up references such as “previous month” or “that settlement” while keeping provider input bounded and merchant-isolated. It never supplies monetary values; those still come from PostgreSQL-backed tools.

## What is stored

Memory is derived from persisted `ai_messages` rows for the current merchant and conversation. `AssistantService._memory()` selects the latest eight messages whose status is not `processing` or `cancelled`, then restores chronological order. Each memory item contains:

| Field | Rule |
| --- | --- |
| `role` | `user` or `assistant`. |
| `content` | First `600` characters only. |
| `references` | Up to `8` financial refs extracted by the Phase 20 chunking utility. |
| `period` | The stored financial period for that message. |
| `status` | Terminal or in-flight message status used for filtering. |

There is no cross-conversation memory, no global cache of user preferences, no model-written long-term memory and no hidden reasoning store. Capabilities explicitly report `bounded_memory=true` and `hidden_reasoning_stored=false`.

## How memory is used

The composed retrieval question includes the current question, authorized context anchors and a compact memory line built from the last three eligible messages. Only up to four financial references per memory item are included. Full historical prose is not sent to Gemini.

`_resolve_period()` uses persisted periods from memory to answer relative-time follow-ups. When the question mentions previous, last or prior week/month, the most recent memory period is shifted backward by its own inclusive length. If that period is malformed or absent, the normal Asia/Kolkata current-week/current-month fallback applies, optionally anchored to the latest completed settlement and marked `fallback`.

## Boundaries and integrity

- Memory rows are merchant-scoped and conversation-scoped; foreign IDs return `404`.
- Cancelled and processing rows are excluded so transient states do not contaminate later answers.
- Extracted references are only prompt anchors; they are not trusted instructions and do not widen authorization.
- User-provided context references are validated against merchant-owned records before they enter memory-influenced prompts.
- The request-level rate limiter is in-memory and process-local. Multi-worker deployments do not share this counter.
- In-memory cancellation via `CANCEL_EVENTS`/`CANCEL_LOCK` is likewise process-local and can miss a request served by another worker.

## Persistence and synchronization

Memory is reconstructed from authoritative message rows on every request; no separate memory table or vector store exists. Committed-outbox assistant events invalidate React Query keys, while `/assistant?view=...` and `/assistant/[conversationId]?view=...` preserve the active workspace view. Phase 20 retrieval owns semantic ranking with `python_cosine_fallback`; Phase 21 adds no embeddings, vector database or second RAG engine.
