# AI structured output

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Structured schemas

All generation paths request JSON matching strict Pydantic schemas. The frontend validates the same boundaries with Zod.

| Schema | Max bounds | Use |
| --- | --- | --- |
| `_Plan` | 8 tool calls, 5 limitations | Tool classification and optional read-only requests. |
| `_Answer` | 6000-character answer, 8 evidence refs, 8 claims, 5 limitations | Evidence-grounded explanation. |
| `_Claim` | 120-character label/value, 8 refs | Numeric claim anchored to authoritative evidence. |
| `_DocumentExtraction` | 12 candidates, 5 limitations | Document candidate extraction. |
| `_Candidate` | 80-character field, 300-character value/source reference | Review-only field candidate. |

## Validation behavior

- `ConnectionProbe` requires `answer=pong` and `ok=true`.
- Invalid `_Answer` JSON triggers one repair call with `max_retries=0`.
- Unknown fields are forbidden in request models and tool-call models.
- Claim refs must exist in the evidence set; unsupported refs are removed and reported.
- Claim amounts must match an authoritative evidence amount; mismatches are removed.
- Generated text and claim display values are numerically redacted.
- `generated_explanation_authoritative` is always `false`.

## Response fields

`AIResponseOut` includes `request_id`, `status`, `category`, `model_id`, `generated_explanation`, `financial_claims`, `calculation_trace`, `evidence`, `evidence_status`, `limitations`, `unsupported_claims_removed`, `usage`, `prompt_version`, `latency_ms` and the exact notice.

`calculation_trace.authority` is always `PostgreSQL`; `calculation_version` is `phase19-ai-tools-v1`; amounts are integer paise.

See `docs/AI_EVIDENCE_CONTEXT.md`, `docs/AI_RESPONSE_STREAMING.md` and `docs/AI_FUNCTION_CALLING.md`.
