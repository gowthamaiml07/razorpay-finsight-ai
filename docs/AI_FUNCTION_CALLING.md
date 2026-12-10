# AI function calling

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Call lifecycle

1. Default evidence is selected deterministically by category: dashboard for financial questions, settlement breakdown plus dashboard for payout explanations, and document metadata/evidence when a document ID is present.
2. Gemini may request additional tools through structured `_Plan` output when tools are enabled and the prompt is not flagged as instruction-like.
3. `validate_call()` rejects unknown tools, forbidden arguments, unknown keys, invalid value types and missing entity identifiers.
4. `execute_tool()` runs each valid call with the server-controlled merchant ID.
5. Results are deduplicated, bounded, persisted as `ai_tool_executions` and converted to evidence refs.
6. Invalid or rejected calls add warnings and do not execute.

## Call limits

- At most 4 calls are executed from any plan.
- Duplicate name/argument pairs are skipped.
- A plan response of more than 8 requested tools is rejected by the schema.
- Prompt-injection flags disable model-controlled tool requests.
- Disabled merchant tools return no evidence; the assistant remains available for deterministic display but cannot generate a provider answer.

## Safety boundary

There is no arbitrary SQL, shell, filesystem, HTTP, configuration write or financial mutation tool. IDs cannot be invented into authoritative values: missing records produce empty tools and insufficient evidence rather than generated amounts.

See `docs/AI_FINANCIAL_TOOL_REGISTRY.md`, `docs/AI_SYSTEM_PROMPTS.md` and `docs/AI_SECURITY_REPORT.md`.
