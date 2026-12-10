# AI security report

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Controls

| Control | Evidence |
| --- | --- |
| First-party sessions | Existing opaque cookie session is required for AI APIs; anonymous `/ai/status` returned `401`. |
| CSRF | Unsafe requests require matching `X-CSRF-Token`; invalid token returned `403`. |
| Origin checks | Unsafe requests require matching Origin or Referer; hostile origin returned `403`. |
| Role authorization | Viewer `POST /ai/generate` returned `403`; analyst generation succeeded; owner configuration and diagnostics succeeded. |
| Tenant isolation | Foreign document analysis was denied; all persistence is merchant-scoped. |
| Secret isolation | `GEMINI_API_KEY` stays backend-only; live responses did not contain the raw key. |
| Prompt injection | Instruction-like prompts restrict tool planning; unsupported claims are removed and reported. |
| Tool allowlist | 15 read-only tools; forbidden arguments and unknown names are rejected. |
| Financial authority | Generated text is never authoritative; integer-paise traces come from PostgreSQL reads. |
| Output sanitization | Provider errors and generated numeric text are redacted. |

## Threat model boundary

Gemini output is untrusted. Document text is untrusted. User prompts are untrusted. None can change configuration, authorization, merchant context, financial records, external requests or simulator state. The gateway exposes no arbitrary SQL, shell, filesystem or HTTP tool.

## Verification result

`scripts/verify_phase19_gemini.py` passed all displayed checks, including `security_controls` and `secret_non_disclosure`. Frontend assistant UI hides generation controls when the role lacks `ai:generate` or Gemini status is unavailable.

## Non-goals

No MFA, production authentication hardening, real gateway/bank operation, official filing, public deployment or autonomous financial action is implemented. AI status exposes `mfa_available=false`.

See `docs/AI_DATA_PRIVACY.md`, `docs/AI_FINANCIAL_TOOL_REGISTRY.md`, `docs/GEMINI_LIVE_VERIFICATION.md` and `docs/ROLE_PERMISSION_MATRIX.md`.
