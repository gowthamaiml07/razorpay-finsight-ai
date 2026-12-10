# AI gateway architecture

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Design principles

1. PostgreSQL is the only authority for financial values.
2. Gemini is an explanation generator, not a calculator or actor.
3. Tool access is allowlisted, read-only and merchant-scoped.
4. Document text and user prompts are untrusted.
5. Secrets stay backend-only; provider errors are sanitized.
6. Committed-outbox events notify the browser after DB commit; token-level provider output is not published as authoritative SSE.

## Gateway flow

```text
Browser request
  -> authenticated merchant context + CSRF/origin checks
  -> rate limit and merchant configuration
  -> prompt classification and injection detection
  -> default deterministic evidence tools
  -> optional validated Gemini tool plan
  -> structured answer with numeric redaction
  -> claim/evidence verification and integer-paise trace
  -> response persistence, usage event and committed-outbox event
  -> authoritative React Query invalidation
```

## Bounds

| Control | Value |
| --- | --- |
| Generation rate limit | 20 requests/minute per merchant/user |
| Document analysis rate limit | 10 requests/minute per merchant/user |
| Provider concurrency | 4 simultaneous calls |
| Request timeout | 30 seconds |
| Prompt limit | 12000 characters |
| Generated answer limit | 6000 characters |
| Evidence refs in answer | 8 maximum |
| Evidence returned to UI | 12 maximum |
| Tool calls | 4 maximum |
| Cache entries | 128 maximum, 60-second TTL |

## Tool security

`backend/app/ai/tools.py` rejects unknown names, unknown arguments and forbidden keys including `merchant_id`, `user_id`, `session_id`, `sql`, `query`, `payload`, `headers` and `url`. Every query uses the server merchant ID. Document-derived evidence is labelled `verified=false` and `untrusted=true`.

## Caching and invalidation

The in-process cache key includes merchant ID, role, model ID, prompt version, prompt fingerprint and evidence version. It stores generated response payloads only. Configuration changes are audited and emit `ai.configuration.updated`; request lifecycle events emit `ai.request.completed` or `ai.request.failed`; document candidates emit `ai.document.candidate.created`.

See `docs/AI_FINANCIAL_TOOL_REGISTRY.md`, `docs/AI_FUNCTION_CALLING.md`, `docs/AI_RATE_LIMITING.md` and `docs/FRONTEND_SYNCHRONIZATION.md`.
