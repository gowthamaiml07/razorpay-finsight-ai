# AI rate limiting

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Gateway limits

| Limit | Value | Enforcement |
| --- | --- | --- |
| Generation requests | 20 per 60 seconds | `ai:generate` keyed by merchant ID and user ID. |
| Document analysis | 10 per 60 seconds | Document endpoint keyed by merchant ID and user ID. |
| Provider concurrency | 4 | `BoundedSemaphore` around provider calls. |
| Active streams | tracked in diagnostics | In-process registry with cancellation events. |
| Cache | 128 entries, 60-second TTL | In-process ordered dictionary. |

When a limit is exceeded, the API returns standardized `429 ai_rate_limited` with `retry_after_seconds`. Busy provider slots return `503 ai_busy`.

## Provider retry behavior

`google-genai` calls use bounded execution with a 30-second deadline. Structured generation retries only `timeout`, `provider_unavailable` and `rate_limited` failures, up to 2 configured retries with capped exponential backoff. Invalid requests, auth failures and validation failures are not retried.

## Diagnostics

`GET /api/v1/ai/diagnostics` reports request limits, per-key 60-second counts, cache hits/misses/hit rate, concurrency slots, active streams and sanitized error counts. Live diagnostics were captured in `storage/reports/phase19_performance.json`.

## Persistence

Rate-limit events are in-process only; request outcomes and usage are persisted in PostgreSQL. Restarting the backend clears in-memory buckets and cache without changing financial records.

See `docs/AI_USAGE_MONITORING.md` and `docs/AI_PERFORMANCE_REPORT.md`.
