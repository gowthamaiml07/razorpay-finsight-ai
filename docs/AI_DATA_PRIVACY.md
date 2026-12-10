# AI data privacy

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Secret handling

- `GEMINI_API_KEY` is backend-only and never placed in a frontend environment variable or browser bundle.
- Live verification explicitly checked API responses for the raw environment key and reported `exposed=false`.
- No API key, full prompt, uploaded document or financial record is stored by provider interaction settings in the browser.
- Diagnostics expose booleans and counters only; they do not expose credentials.

## Prompt and document exposure

| Data | Handling |
| --- | --- |
| API key | Backend process only; redacted from errors. |
| User prompt | Bounded to 12000 characters; treated as untrusted; not persisted by default beyond request metadata fingerprint. |
| Document text | Read from merchant-owned Phase 18 extraction; truncated to 12000 characters for analysis; treated as untrusted. |
| Generated text | Cached in-process for 60 seconds with merchant/role/model/prompt/evidence scoping. |
| Financial values | Passed as authoritative evidence with integer paise and source refs; generated text is numerically redacted. |

Diagnostics report `api_key_in_browser=false`, `prompts_persisted_by_default=false`, `documents_persisted_by_default=false`, `cache_contains_generated_text_only=true` and `streaming_uses_stored_provider_interaction=true`.

## Tenant isolation

Every AI table includes `merchant_id`. Requests, usage, tool executions and document candidates are queried with server-controlled merchant context. Foreign document analysis attempts are denied by document ownership checks before provider calls.

## Known boundary

This prototype does not implement public deployment, production authentication hardening or a data retention policy for a third-party provider account. The local gateway deliberately minimizes persisted prompt/document content and never writes financial records from generated output.

See `docs/AI_SECURITY_REPORT.md`, `docs/MERCHANT_ISOLATION.md` and `docs/GEMINI_CONFIGURATION.md`.
