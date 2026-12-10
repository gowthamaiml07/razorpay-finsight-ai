# Gemini configuration

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Backend-only environment

Gemini credentials stay in the backend process. The frontend never receives `GEMINI_API_KEY`, database credentials or Redis credentials.

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Server-side Google Gen AI credential. | `None`; application runs with Gemini disabled when absent. |
| `GEMINI_MODEL` | Preferred generation model. | `gemini-3.8-flash`. |
| `GEMINI_EMBEDDING_MODEL` | Reported embedding model name only; no embedding pipeline is implemented. | `gemini-embedding-001`. |

`python-dotenv` loads backend environment values into `Settings` only. No key is added to `frontend/.env*`, API responses, diagnostics or manifests.

## Runtime defaults

| Setting | Value |
| --- | --- |
| Provider timeout | `30.0` seconds |
| Maximum output tokens | `2048` |
| Maximum input characters | `12000` |
| Maximum tool calls | `4` |
| Maximum retries | `2` |
| Streaming | enabled |
| Cache TTL | `60` seconds |
| Concurrency | `4` provider calls |

## Merchant configuration

The additive migration `d19a1b2c3d4e` creates one `ai_configurations` row per merchant and audit rows in `ai_configuration_audits`.

Editable fields: `enabled`, `model_id`, `temperature`, `max_output_tokens`, `evidence_limit`, `tools_enabled`, `document_analysis_enabled`, `streaming_enabled` and `prompt_version`.

Validation rules:

- `temperature` must be between `0` and `1`.
- `max_output_tokens` must be between `128` and `32768`.
- `evidence_limit` must be between `1` and `20`.
- `model_id` is validated against live provider discovery before it is persisted.
- Unknown fields are rejected with strict Pydantic/Zod validation.
- Each successful update writes an audit row and a committed `ai.configuration.updated` event.

Live verification reported `model_id=gemini-3.1-flash-lite`, `prompt_version=phase19-v1` and `effective_source=database`. When no merchant row exists, configuration falls back to environment defaults and reports `effective_source=environment`.

## Operational note

Model discovery found 28 models in the local verification run. The configured `gemini-3.1-flash-lite` model completed the structured generation, streaming and document candidate checks. `gemini-3.8-flash` can hang or return 503 responses in this environment; do not change the environment to that model based on name alone. Validate any model with `POST /api/v1/ai/test-connection` before selecting it.

See `docs/GEMINI_MODEL_REGISTRY.md`, `docs/GEMINI_API_REFERENCE.md` and `docs/AI_SECURITY_REPORT.md`.
