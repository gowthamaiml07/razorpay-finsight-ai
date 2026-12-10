# Gemini model registry

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Live registry

The verifier discovered 28 provider models through `google-genai==3.6.1`. Model discovery is cached in-process for 300 seconds to avoid repeated provider calls.

| Field | Live value |
| --- | --- |
| Provider | Google Gemini |
| SDK | `google-genai==3.6.1` |
| Configured model | `gemini-3.1-flash-lite` |
| Effective source | `database` |
| Prompt version | `phase19-v1` |
| Embedding model name | `gemini-embedding-001` |
| Model availability | `true` |

## Selection rules

`backend/app/ai/gemini.py` normalizes `models/` prefixes, validates requested IDs against discovered models and falls back to the configured model. If the configured model is unavailable, the registry considers a compatible `gemini-3.8-flash` or `gemini-4-*` model before the first sorted available model.

`PATCH /api/v1/ai/config` allows only a validated provider model. `POST /api/v1/ai/test-connection` accepts an optional model query parameter and performs a harmless structured `pong` probe.

## Reported capabilities

`GET /api/v1/ai/models` returns each discovered model's ID, display name, input/output token limits, inferred capabilities and availability. The separate capability registry reports:

- enabled: `text`, `structured_output`, `streaming`, `function_calling`, `multimodal_documents`
- disabled: `embeddings`, `full_rag`, `official_tax_filing`, `real_payment_execution`

## Operational findings

- `gemini-3.1-flash-lite` completed generation, payout explanation, prompt-injection containment, document candidate analysis and structured streaming checks.
- `gemini-3.8-flash` may hang or return 503 during live generation on this host. This is a provider behavior note, not a reason to expose secrets or bypass validation.
- No API key, full prompt or document text is returned by registry endpoints.

See `docs/GEMINI_CONFIGURATION.md` and `docs/GEMINI_LIVE_VERIFICATION.md`.
