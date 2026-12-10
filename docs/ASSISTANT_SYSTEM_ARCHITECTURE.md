# Phase 21 assistant system architecture

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Assistant prompt version: `phase21-assistant-v1`. Calculation version: `phase19-ai-tools-v1`. Live verification manifest: `data/manifests/phase21_assistant_verification.json` (`PASS`).

## Scope

Phase 21 adds persistent, evidence-grounded financial conversations to the existing AI estate. PostgreSQL remains the source of truth for every financial value; integer-paise calculations remain authoritative. Gemini output is review-only and never changes payments, refunds, settlements, invoices, documents, settings or merchant context.

## Backend modules

| Area | Implementation |
| --- | --- |
| Service and orchestration | `backend/app/services/assistant.py` |
| REST and SSE APIs | `backend/app/api/v1/assistant.py` |
| Schemas and exact notice | `backend/app/schemas/assistant.py` |
| Persistence models | `backend/app/models/ai.py` |
| Authorization | `backend/app/core/permissions.py` |
| Migration | `backend/alembic/versions/f21a1b2c3d4e_phase21_assistant.py` |
| Live verifier | `scripts/verify_phase21_assistant.py` |

## Request lifecycle

1. `prepare_message()` validates the merchant-scoped conversation and context anchors, applies the per-user rate limit, records bounded memory and resolves the financial period.
2. User and assistant rows are committed first. The assistant row starts as `processing` with an `UNVERIFIED` verification status.
3. Retrieval delegates to the Phase 20 `RAGRetrievalService`; generation delegates to the Phase 20 `RAGGenerationService`, which uses the Phase 19 backend-only Gemini gateway.
4. Deterministic tools from the Phase 19 allowlist execute for settlement, refund, document, payment-summary and fee questions. Their integer-paise outputs are the only source for calculation traces and financial charts.
5. Citation validation, evidence merging, response serialization, audit rows, outbox events and the final message commit happen in one authoritative database transaction.
6. Streaming emits stable `assistant_stage` progress frames: `understanding_question`, `retrieving_financial_records`, `searching_supporting_documents`, `calculating_financial_results`, `validating_evidence`, `preparing_response`, followed by `completed`, `cancelled` or `error`.

Phase 21 does not add a second RAG engine, embedding model, vector database or vector extension. It reuses Phase 20 retrieval and generation; the current PostgreSQL deployment has no vector extension and reports `vector_backend=python_cosine_fallback`.

## Financial authority

- `AssistantCalculationTraceOut.authority` is always `PostgreSQL`.
- All trace entries, residuals, findings and chart values use integer paise; no floating-point money arithmetic is introduced.
- Deterministic tool traces are versioned and carry explicit formulas, source references and limitations.
- Generated prose never supplies monetary values that are absent from retrieved evidence or deterministic tool output.
- Unverified, unsupported or provider-failed answers are labelled explicitly; no fake verified answer is substituted.

## Authorization and tenant isolation

Permissions are `ASSISTANT_READ` (`assistant:read`), `ASSISTANT_CONVERSE` (`assistant:converse`), `ASSISTANT_MANAGE` (`assistant:manage`) and `ASSISTANT_DIAGNOSTICS` (`assistant:diagnostics`). Owner and admin receive all four; analyst receives read, converse and diagnostics; viewer receives read only. Unsafe methods require the Phase 16 first-party session, CSRF token and origin checks. Merchant ID is server-controlled, and every persisted assistant row is merchant-scoped.

## Frontend

`/assistant` and `/assistant/[conversationId]` host a URL-synchronized workspace with `?view=` values `conversation`, `activity`, `saved` and `diagnostics`. Chat is the conversation pane, history is the conversation list and feedback is a per-message review control rather than a separate URL view. Desktop shows a three-column workspace at wide widths; tablet keeps the conversation list and collapses details; mobile moves the history and details panes into sheets. React Query invalidates authoritative assistant keys after committed-outbox SSE events without resetting the active URL state. The legacy `/assistant` Financial Q&A panel is preserved under `data-testid="legacy-assistant-playground"`.

## Cancellation and events

Cancellation uses process-local `CANCEL_EVENTS` and `CANCEL_LOCK`, registered per request and cleared in `finally`. Browser abort plus `POST /requests/{request_id}/cancel` signals the in-flight thread before retrieval, calculation and generation boundaries. This is not durable across multiple workers: a cancellation routed to another worker can return `not_running`. Committed-outbox events such as `assistant.conversation.created` and `assistant.message.completed` are recorded after the database transaction and drive SSE invalidation.

## Boundaries

Phase 21 does not implement official filings, real payments or bank operations, production authentication hardening, credential exposure or public deployment. It does not implement real notifications, MFA, new embeddings, vector retrieval or a second RAG stack. All Phase 05–20 behavior is preserved. Phase 14.5 remains an unrelated `UNVERIFIED` legacy follow-up.
