# Gemini API reference

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Base path: `/api/v1/ai`. Application version: `1.0.0-phase19`.

## Endpoints

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/ai/status` | `ai:read` | Provider readiness, model, SDK, streaming/tool flags, MFA availability. |
| GET | `/api/v1/ai/models` | `ai:read` | Discovered provider model registry. |
| GET | `/api/v1/ai/capabilities` | `ai:read` | Supported and explicitly unsupported capabilities. |
| GET | `/api/v1/ai/config` | `ai:read` | Merchant configuration and effective source. |
| PATCH | `/api/v1/ai/config` | `ai:configure` | Validated configuration update with audit and SSE event. |
| POST | `/api/v1/ai/test-connection` | `ai:generate` | Harmless structured provider probe. |
| GET | `/api/v1/ai/tools` | `ai:read` | Read-only tool allowlist and calculation version. |
| POST | `/api/v1/ai/generate` | `ai:generate` | Evidence-grounded structured explanation. |
| POST | `/api/v1/ai/stream` | `ai:generate` | SSE response stream containing sanitized text deltas. |
| POST | `/api/v1/ai/requests/{request_id}/cancel` | `ai:generate` | Marks an active stream as cancelled. |
| GET | `/api/v1/ai/requests` | `ai:usage` | Paginated merchant request history with status/category filters. |
| GET | `/api/v1/ai/requests/{request_id}` | `ai:usage` | Request detail and tool executions. |
| GET | `/api/v1/ai/usage?days=1..365` | `ai:usage` | Usage summary, trend, model/category breakdown and cost availability. |
| GET | `/api/v1/ai/usage/trends?days=1..365` | `ai:usage` | Trend, model and category buckets only. |
| GET | `/api/v1/ai/diagnostics` | `ai:usage` | Limits, cache, concurrency, error counts and privacy fields. |
| POST | `/api/v1/ai/documents/{document_id}/analyze` | `ai:analyze_documents` | Review-only document candidate extraction. |

## Common contract

Every response carries `synthetic_data_notice` with the exact Phase 19 notice. Generated explanations carry `generated_explanation_authoritative=false`, a PostgreSQL-authoritative `calculation_trace`, bounded `evidence` refs, `evidence_status`, `limitations`, `unsupported_claims_removed`, token usage and `prompt_version`.

Unsafe methods require the session CSRF token and matching Origin/Referer. Merchant context is built from the signed session; no browser merchant ID is accepted.

## Error categories

`gemini_not_configured` (503), `ai_disabled` (422), `streaming_disabled` (422), `ai_rate_limited` (429), `ai_busy` (503), `timeout`, `provider_unavailable`, `rate_limited`, `auth_failed`, `model_unavailable`, `invalid_request`, `invalid_response`, `provider_error` and `ai_gateway_failed`.

Provider errors are sanitized and truncated; API keys, bearer tokens, passwords and secrets are never echoed.

## Streaming frames

`POST /api/v1/ai/stream` emits `started`, `delta`, `completed` and `error` frames. All frames carry the notice and one request ID. Numeric characters are stripped from deltas; authoritative amounts stay in the separate deterministic breakdown.

See `docs/AI_RESPONSE_STREAMING.md`, `docs/AI_USAGE_MONITORING.md` and `docs/AI_ERROR_HANDLING.md`.
