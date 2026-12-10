# Gemini integration architecture

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`. Migration: `d19a1b2c3d4e` (down revision `c18d1e2f3a4b`).

## Scope

Phase 19 adds a backend-only Google Gemini gateway to the existing evidence-first financial prototype. PostgreSQL remains authoritative for all money, calculations and merchant records. Gemini produces explanations only. It never creates payments, refunds, settlements, filings, notifications or accounting records.

Exact notice:

```text
Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.
```

## Components

| Layer | Files | Responsibility |
| --- | --- | --- |
| Provider client | `backend/app/ai/gemini.py` | SDK client, model discovery, structured generation, streaming, usage extraction, bounded calls, error classification and sanitization. |
| Read-only tools | `backend/app/ai/tools.py` | Allowlisted financial/document reads, argument validation, evidence refs and integer-paise calculation traces. |
| Gateway service | `backend/app/services/ai.py` | Rate limits, prompt-injection containment, evidence preparation, claim verification, cache, usage, diagnostics and committed-outbox events. |
| REST/SSE API | `backend/app/api/v1/ai.py` | Versioned `/api/v1/ai/*` endpoints and detached authenticated streaming context. |
| Schemas/models | `backend/app/schemas/ai.py`, `backend/app/models/ai.py` | Pydantic contracts and merchant-scoped persistence for configuration, requests, usage, tools, candidates and audit. |
| Frontend | `frontend/lib/api/ai.ts`, `frontend/lib/ai/queries.ts`, `frontend/components/assistant/assistant-panel.tsx`, `frontend/components/settings/panels/ai-panels.tsx` | Zod-validated client, React Query state, assistant surface and settings control center. |

## Request lifecycle

1. The browser calls a `/api/v1/ai/*` endpoint with the existing opaque session cookie. Merchant context is resolved server-side; browser-supplied merchant IDs are rejected.
2. Unsafe requests require CSRF token plus matching Origin/Referer. Permissions are deny-by-default via `ai:read`, `ai:generate`, `ai:analyze_documents`, `ai:usage`, `ai:configure` and `ai:manage`.
3. The gateway enforces 20 requests per minute per merchant/user for generation and 10 for document analysis, bounded concurrency of 4 provider calls and a 30-second provider timeout.
4. Instruction-like prompts are flagged; model-controlled tool calls are restricted. Tool calls are validated against the 15-name allowlist and executed with the server merchant ID only.
5. Authoritative evidence and a deterministic integer-paise calculation trace are assembled from PostgreSQL. Generated text is redacted for numeric amounts.
6. Unsupported claims and unresolved evidence refs are removed and reported. Response status, usage and errors are persisted.
7. Committed-outbox events are recorded after transaction commit: `ai.request.completed`, `ai.request.failed`, `ai.usage.updated`, `ai.configuration.updated` and `ai.document.candidate.created`.
8. A single browser event manager invalidates authoritative React Query state; token-level provider output is not broadcast over the application SSE channel.

## Capability boundary

Supported: text explanations, structured output, streaming, read-only tool calling and review-only document candidate extraction.

Not implemented: `embeddings`, `full_rag`, `official_tax_filing`, `real_payment_execution`, real gateway/bank operations, production authentication hardening, MFA, public deployment and Gemini-driven financial calculation.

## Verification evidence

- Backend Pytest: `tests/test_ai.py` passed with 7 tests.
- Frontend unit tests: 23 passed in the targeted file and 156 passed in the suite.
- Live verifier: all 13 displayed checks passed with no secret disclosure.
- Performance: `storage/reports/phase19_performance.json` verdict `PASS`, 12 measurements.
- Browser: full Playwright suite reported 268 tests, 224 passed, 44 skipped, 0 failed; targeted Phase 19 suite reported 8 passed and 2 skipped.
- Screenshots: 35 PNGs in `storage/screenshots/phase19`.

See `docs/GEMINI_LIVE_VERIFICATION.md`, `docs/PHASE19_TEST_REPORT.md`, `docs/AI_PERFORMANCE_REPORT.md` and `docs/PHASE19_COMPLETION_AUDIT.md`.
