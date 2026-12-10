# Gemini live verification

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`. Script: `scripts/verify_phase19_gemini.py`. Manifest: `data/manifests/phase19_gemini_verification.json`.

## Result

`PHASE 19 LIVE VERIFICATION PASS`. The verifier uses real local owner, analyst, viewer and foreign-merchant sessions against the running backend and frontend.

## Checked areas

| Check | Result |
| --- | --- |
| `authoritative_ai_endpoints` | PASS |
| `provider_connection` | PASS |
| `financial_generation` | PASS |
| `payout_explanation` | PASS |
| `prompt_injection_containment` | PASS |
| `document_candidates` | PASS |
| `structured_streaming` | PASS |
| `usage_and_diagnostics` | PASS |
| `configuration_write` | PASS |
| `security_controls` | PASS |
| `analyst_generation` | PASS |
| `secret_non_disclosure` | PASS |
| `backend_health` | PASS |

## Assertions

- Every checked AI response carries the exact notice.
- Financial responses contain integer-paise values and `generated_explanation_authoritative=false`.
- Payout explanations carry calculation version `phase19-ai-tools-v1` and PostgreSQL authority.
- Prompt-injection output contains no raw provider key and reports unsupported claims.
- Document analysis returns candidate records with valid review states and `review_required=true`.
- Streaming emits `started`, one or more `delta` and `completed` frames with one request ID and the exact notice.
- Usage and diagnostics record request counts and expose privacy/rate-limit fields.
- Configuration write is idempotent and reports `effective_source=database`.
- Viewer generation, anonymous status, invalid CSRF, hostile origin and foreign document access are denied.
- Analyst generation succeeds.
- The raw `GEMINI_API_KEY` value does not appear in serialized API responses.
- Backend health reports `1.0.0-phase19`.

## Artifact note

`verify_phase19_gemini.py` prints JSON check records to stdout and does not persist a standalone JSON report. The manifest records the reported checks and pass result without inventing timestamps or request IDs.

See `docs/PHASE19_TEST_REPORT.md`, `docs/AI_SECURITY_REPORT.md` and `docs/AI_GATEWAY_ARCHITECTURE.md`.
