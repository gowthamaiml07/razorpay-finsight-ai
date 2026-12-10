# AI error handling

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Standardized errors

Errors use the existing API error envelope through `app.core.errors.APIError`. Provider details are sanitized by `sanitize_provider_error()` before being returned.

| Category | HTTP | Behavior |
| --- | --- | --- |
| `gemini_not_configured` | 503 | Local deterministic features remain available. |
| `ai_disabled` | 422 | Merchant disabled Gemini in configuration. |
| `streaming_disabled` | 422 | Environment or merchant streaming flag is disabled. |
| `ai_rate_limited` | 429 | Includes `retry_after_seconds`. |
| `ai_busy` | 503 | Provider concurrency slots are exhausted. |
| `invalid_request`, `invalid_response`, `model_unavailable` | 422 | Provider/schema issue surfaced without internals. |
| `auth_failed` | 503 | Credential/provider authorization failed; no key is exposed. |
| `rate_limited`, `timeout`, `provider_unavailable`, `provider_error` | 429/503 | Classified provider failure. |
| `ai_gateway_failed` | 500 | Unexpected gateway failure; no internal trace returned. |

## Sanitization

The provider client redacts Google API key patterns and refuses free-form error text containing `api_key`, `authorization`, `bearer`, `password` or `secret`. Remaining text is truncated to 400 characters.

## Failure persistence

Failed requests are stored with error category, zero or estimated usage, duration and completion time. `ai.request.failed` is recorded in the committed outbox. Failed provider calls increment sanitized error counters in diagnostics.

## UI behavior

The assistant panel surfaces failed requests as errors, keeps deterministic evidence visible when available and disables generation when the backend status is unavailable. It never substitutes a fake successful answer.

See `docs/GEMINI_API_REFERENCE.md`, `docs/AI_USAGE_MONITORING.md` and `docs/PHASE19_TEST_REPORT.md`.
