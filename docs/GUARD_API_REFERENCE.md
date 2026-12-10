# Guard API reference

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Endpoint family: `/api/v1/guard`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Conventions

All endpoints require an authenticated session cookie and derive `merchant_id` from the server-controlled session. CSRF/origin checks apply to write methods. Responses never include secrets, hidden prompts or stack traces. Foreign merchant records return HTTP 404.

## Read endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/guard/status` | Version, notice, configuration and provider-integration points. |
| `GET /api/v1/guard/capabilities` | Supported sources, claim types, decision literals and limitations. |
| `GET /api/v1/guard/policies` | Active policy version and immutable rule statements. |
| `GET /api/v1/guard/summary?days=...` | Merchant-scoped rollups and range-aware trend buckets. |
| `GET /api/v1/guard/analytics?days=...` | Decisions, issue codes, claim status distribution and limitations. |
| `GET /api/v1/guard/validations?status=&decision=&source=&search=&start=&end=&page=&page_size=` | Server-side validation explorer. |
| `GET /api/v1/guard/validation/{id}` | Full validation with claims, citations, conflicts, repaired response and metrics. |
| `GET /api/v1/guard/validation/{id}/evidence` | Evidence timeline and outbox publication state. |
| `GET /api/v1/guard/validation/{id}/assistant-context` | Bounded assistant-ready context with citations and the notice. |
| `GET /api/v1/guard/validations/export.csv?...` | CSV export; headers and rows include the notice. |
| `GET /api/v1/guard/evaluation/dataset?category=&limit=&offset=` | Dataset metadata or deterministic cases with checksum. |
| `GET /api/v1/guard/evaluation/runs?provider_mode=&limit=&offset=` | Persisted evaluation history. |
| `GET /api/v1/guard/evaluation/run/{id}` | Evaluation run including checkpoint metrics and per-case results. |
| `GET /api/v1/guard/diagnostics` | Guard version, policy version, synthetic notice, route surface and limitation statements. |

## Write endpoints

| Endpoint | Permission | Purpose |
| --- | --- | --- |
| `POST /api/v1/guard/validate` | `guard:use` | Validate structured output without calling Gemini. |
| `POST /api/v1/guard/evaluation/run` | `guard:use` | Run a bounded deterministic evaluation using stored cases or supplied cases. |
| `PATCH /api/v1/guard/policies` | `guard:manage` | Create a new active policy version with bounded limit changes. |

`source` may be `assistant`, `rag`, `ai`, `ai_stream` or `manual`. `provider_mode` may be `deterministic` or `gemini`; `gemini` is recorded as a demonstration label and does not call Gemini from this endpoint family.

## Response shape

`GuardValidationOutput` includes `validation_id`, `answer_status`, `decision`, `evidence_coverage_bps`, `claims`, `citations`, `conflicts`, `issue_codes`, `limitations`, `repaired_response`, `metrics` and the exact notice. `GuardValidationRunOut` adds merchant-scoped persisted metadata and optional question/summary fields.

## Export

CSV columns are `validation_id`, `created_at`, `source`, `answer_status`, `decision`, `coverage_bps`, `amounts_checked`, `citations_checked`, `unsupported_claims_removed`, `conflicts_detected`, `critical_failure`, `issue_codes`, `notice`. The `notice` column repeats the exact Phase 22 notice on every row.

## Boundaries

The API does not implement official filings, real gateway/bank operations, production authentication hardening, embeddings, vector retrieval, a second RAG engine or public deployment.
