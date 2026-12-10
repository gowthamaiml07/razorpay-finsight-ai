# Guard security report

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Session model: first-party opaque cookie from Phase 16.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Authentication and authorization

| Endpoint group | Required permission |
| --- | --- |
| Read status, capabilities, policies, summary, analytics, validations, detail, evidence, assistant context, export, evaluation dataset/runs/detail, diagnostics | authenticated session with guard read access |
| `POST /api/v1/guard/validate`, `POST /api/v1/guard/evaluation/run` | `guard:use` |
| `PATCH /api/v1/guard/policies` | `guard:manage` |

Anonymous requests receive HTTP 401. Authorized-but-insufficient roles receive HTTP 403. Optional verifier credentials can be supplied through `FINSIGHT_PHASE22_OWNER_*`, `FINSIGHT_PHASE22_VIEWER_*` and `FINSIGHT_PHASE22_ANALYST_*` environment variables; credentials are never written to manifests.

## Merchant isolation

Merchant context always comes from the signed server session. JSON payloads containing a `merchant_id` are used by the guard only to detect forged or foreign evidence/citation context. A forged merchant field cannot widen access. Detail, evidence and assistant-context routes resolve IDs only within the session merchant; foreign IDs return HTTP 404.

## CSRF and origin

Write methods require the existing CSRF token plus an allowed origin. The live verifier sends an unauthenticated POST and an origin-mismatched POST and expects denial. No token or cookie value is recorded in output.

## Prompt-injection containment

Instruction-like text in questions, summaries and explanations is detected as `prompt_injection`. It downgrades claims, creates a critical conflict, prevents authoritative action, and never changes configuration, authorization, merchant context, financial records or external requests. Extracted text is always treated as untrusted data.

## Secret handling

The guard API, UI, audit events, exports and manifests do not expose `GEMINI_API_KEY`, database credentials, Redis credentials, hidden prompts, raw stack traces or session tokens. Secrets are only read from backend environment configuration by existing components and are not used by the guard verifier.

## Boundaries

This is local prototype authorization, not production authentication hardening or MFA. No real gateway, bank, filing or external notification is invoked. Live 401/403/CSRF/origin/tenant checks were executed by the verifier and Playwright; evidence is in `data/manifests/phase22_guard_verification_manifest.json` and `storage/logs/phase22_full_e2e_final_retry.log`.
