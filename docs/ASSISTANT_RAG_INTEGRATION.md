# Assistant RAG integration

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Prompt version: `phase21-assistant-v1`.

## Scope

Phase 21 adds persistence, streaming, review controls, and deterministic tool context around the Phase 20 retrieval/RAG pipeline. It does not add embeddings, a vector database, official records, or autonomous financial actions.

## Retrieval flow

1. `prepare_message` validates conversation, merchant context, bounded memory, and financial period.
2. `_composed_question` appends authorized entity anchors, the first six references, up to three memory reference lines, and the selected period; the result is capped by `gemini_max_input_chars`.
3. `RAGRetrievalService.retrieve` receives `top_k=8`, the selected strategy (`auto`, `exact`, `keyword`, `semantic`, or `hybrid`), a first financial reference filter, and period start/end filters.
4. The retrieval request ID is attached to the assistant message.
5. Deterministic tool outputs are appended to `retrieval.deterministic_tool_outputs` (8 maximum).
6. `RAGGenerationService.answer` generates a structured, citation-validated response.
7. RAG evidence plus converted tool evidence is persisted and returned with the message.

## Grounded answer contract

`AssistantStructuredResponse` carries:

- `answer_status`: `supported`, `partially_supported`, `insufficient_evidence`, `conflicting_evidence`, `clarification_required`, `provider_unavailable`, `validation_failed`, or `cancelled`.
- `answer_summary`, `detailed_explanation`, and bounded findings with integer-paise amounts.
- Evidence, citations, validation metadata, missing evidence, conflicts, and suggested follow-ups.
- Deterministic calculation trace and charts when applicable.
- `retrieval_request_id`, `rag_request_id`, `provider_model`, `data_cutoff`, and the exact Phase 21 notice in limitations.

A response is marked verified only for `supported`; other statuses remain `unverified` and are presented for review. Missing evidence and conflicts are shown explicitly rather than hidden.

## Evidence merge

| Source | Verification | Authority |
| --- | --- | --- |
| Phase 20 financial/document retrieval | Validation-gated by citation checks. | Merchant-scoped PostgreSQL evidence or reviewed document evidence. |
| Deterministic financial tools | `verified=true`. | `authoritative_database_record`. |
| Generated explanation | Never authoritative. | Review-only model output. |

Citations are persisted as `AICitation` rows, capped at 12 per message, with document IDs checked against the same merchant. Evidence refs are bounded to 12 and exposed through `/api/v1/assistant/messages/{message_id}/evidence`.

## Prompt-injection containment

- User prompts and extracted document text are untrusted input.
- Authorized context is assembled server-side from merchant-scoped IDs and references.
- Metadata, not document instructions, carries context into retrieval.
- Tool arguments are allowlisted and validated; merchant identity is never accepted from the model.
- Prompt and evidence verification reject unsupported numerical claims; numerical calculations come from tools and recorded values.
- No hidden model reasoning is stored or displayed.

## Persistence and audit

Each completed answer writes a versioned `AssistantResponseVersion`, an `assistant.message.completed` audit row, and a committed-outbox event with notice, request ID, status, and evidence count. Failures write `assistant.message.failed`; cancellations write `assistant.message.cancelled`. React Query invalidates assistant keys after committed events while preserving the active URL view.

## Accuracy caveats

- The `searching_supporting_documents` stage requests evidence for a document context but does not add a second retrieval call; document evidence comes from the Phase 20 retrieval/generation services.
- Phase 20 model configuration is reused; the assistant does not introduce new embeddings, index jobs, or vector storage.
- Live provider model metadata may be unavailable when Gemini is not configured; `/assistant/capabilities` intentionally returns `provider_model: null`.
