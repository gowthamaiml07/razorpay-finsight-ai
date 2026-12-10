# Phase 21 live Gemini verification

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Application version: `1.0.0-phase21`.

Final result: `PHASE 21 LIVE VERIFICATION PASS`.

Script: `scripts/verify_phase21_assistant.py`. Manifest: `data/manifests/phase21_assistant_verification.json`. The manifest records 12 passing checks and `issues: []`.

## Grounded answer evidence

| Field | Recorded value |
| --- | --- |
| `answer_status` | `supported` |
| `evidence_count` | `10` |
| `trace_entries` | `8` |
| `provider_model` | `gemini-3.1-flash-lite` |
| `calculation_version` | `phase19-ai-tools-v1` |
| `tool_count` | `15` |
| `response_version` after regeneration | `2` |
| Export formats | `markdown`, `json` |

The answer was generated after six streamed stages: `understanding_question`, `retrieving_financial_records`, `searching_supporting_documents`, `calculating_financial_results`, `validating_evidence` and `preparing_response`. The persisted structured response carried citations, validated evidence, a PostgreSQL-authoritative integer-paise calculation trace, financial period, usage, latency, data cutoff and model ID. No `chain_of_thought` or `hidden_reasoning` field was exposed.

## Persistence and review workflow

The verifier created a persistent conversation, confirmed it started empty, submitted an authoritative payout-variance question, and confirmed the resulting message could be saved, marked helpful, exported in both formats and regenerated into a newer response version. Saved responses and audit activity were returned by authoritative endpoints. The exact Phase 21 notice was asserted on summary, capabilities, diagnostics, activity, saved, conversations, conversation detail, message list, message evidence, feedback, save, exports and regeneration.

Committed outbox events observed after the run:

```json
{"assistant.conversation.created":"e0ce69b4-ce4f-4269-b1f5-bb1636e71a8b","assistant.message.completed":"71e49204-e606-4ecc-aed7-e6f623175f50"}
```

Browser E2E additionally proved that a committed assistant conversation event invalidates `/assistant/diagnostics` while preserving `?view=diagnostics`.

## Required local URLs

All required URLs returned `200`: `/assistant`, `/assistant?view=activity`, `/assistant?view=saved`, `/assistant?view=diagnostics`, `/knowledge`, `/dashboard`, `/settings`, `/login`, backend `/docs` and backend `/health`. Backend health reported `version=1.0.0-phase21`; simulation status was `stopped`.

## Preservation checks

- Legacy refund navigation context remains accepted by authoritative assistant surfaces and the Phase 11 E2E suite passed in the final full run.
- Phase 16 assistant constraints remain enforced by cookie session, role permissions, CSRF/origin checks and server-controlled merchant context.
- Phase 19 structured evidence, citation validation, read-only tool registry and hidden-reasoning exclusion remain intact.
- The exact Phase 20 notice remains on Phase 20/RAG surfaces; Phase 21 assistant surfaces carry the notice quoted at the top of this document.

The verifier retries only explicit transient provider markers such as timeout, `provider_unavailable`, `503` and `504`; the final manifest contains no issue entry.

## Boundaries and known limitations

No official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment are implemented. Phase 21 adds no embeddings or vector database. Phase 14.5 remains `UNVERIFIED` as an unrelated legacy follow-up. Cancellation is process-local and in-memory. Screenshot pixel inspection is not reliable in this environment; DOM assertions and bounded-layout checks were used. Swagger CSP warnings are non-blocking.
