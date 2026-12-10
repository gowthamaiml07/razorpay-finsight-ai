# AI usage monitoring

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Persistence

Every completed or failed generation, stream and document analysis creates an `ai_requests` row. Usage is recorded in `ai_usage_events` with merchant ID, user ID, request ID, model, category, input/output/total tokens, duration and cost source. Streaming token counts are estimated from character counts and flagged as estimated in responses where applicable.

## APIs

- `GET /api/v1/ai/usage?days=1..365` — summary, trend, model and category breakdowns, cost availability.
- `GET /api/v1/ai/usage/trends?days=1..365` — trend and breakdown buckets only.
- `GET /api/v1/ai/requests?page=1..10000&page_size=1..200&status=&category=` — merchant request history.
- `GET /api/v1/ai/requests/{request_id}` — request plus tool executions.
- `GET /api/v1/ai/diagnostics` — live limits, rate buckets, cache, concurrency, error counts and privacy state.

## Cost boundary

`cost_estimate.available=false`, `currency=USD`, `source=null` and `effective_date=null`. No current Gemini pricing is configured, so no cost is invented.

## Live diagnostics snapshot

| Field | Value from `storage/reports/phase19_performance.json` |
| --- | --- |
| Model | `gemini-3.1-flash-lite` |
| Requests/minute/user | `20` |
| Max input chars | `12000` |
| Max output tokens | `2048` |
| Max tool calls | `4` |
| Timeout | `30.0` seconds |
| Cache entries | `10` |
| Cache hits | `7` |
| Cache misses | `30` |
| Cache hit rate | `0.1892` |
| Cache TTL | `60` seconds |
| Cache scope | `merchant_id`, `role`, `model_id`, `prompt_version`, `evidence_version` |
| Max provider calls | `4` |
| Active streams | `0` |
| Error counts | `{"timeout": 11}` |

The final measurement run reported verdict `PASS` with 12 measurements. Transient provider timeouts were retried with bounded retries by the measurement script and are surfaced in `error_counts={"timeout": 11}`; the PASS run is not error-free.

See `docs/AI_PERFORMANCE_REPORT.md`, `docs/AI_RATE_LIMITING.md` and `docs/AI_ERROR_HANDLING.md`.
