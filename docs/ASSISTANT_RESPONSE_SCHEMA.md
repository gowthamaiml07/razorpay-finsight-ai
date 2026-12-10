# Phase 21 assistant response schema

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Structured prompt version: `phase21-assistant-v1`. Calculation version: `phase19-ai-tools-v1`.

## Outer message

Every assistant API output carries `notice` with the exact Phase 21 statement. `AssistantMessageOut` returns `id`, `conversation_id`, `role`, `content`, `status`, `structured_response`, `evidence`, `retrieval_request_id`, `financial_period`, `data_cutoff`, `model_id`, `usage`, `latency`, `response_version`, `parent_message_id`, `saved` and `created_at`. Zod schemas in `frontend/lib/api/assistant.ts` mirror the Pydantic contracts and reject malformed payloads.

## Structured response

`AssistantStructuredResponse` contains:

| Field | Meaning |
| --- | --- |
| `answer_status` | Terminal evidence/provider status. |
| `answer_summary`, `detailed_explanation` | Review-only Gemini prose. |
| `findings` | Claims with optional integer `amount_paise`, financial reference and evidence IDs. |
| `monetary_values` | Deterministic values extracted from tool output, never invented by the model. |
| `financial_period` | Resolved range, label and fallback marker. |
| `evidence`, `citations` | Phase 20 evidence plus validated citation objects. |
| `calculation_trace` | Versioned integer-paise calculation or `null`. |
| `charts` | Deterministic chart payloads. |
| `missing_evidence`, `conflicts` | Explicit evidence gaps and contradictions. |
| `suggested_followups`, `limitations` | Review aids and disclosure text. |
| `validation` | Citation validity, removed claims, tool count and usage metadata. |
| `retrieval_request_id`, `rag_request_id`, `provider_model`, `data_cutoff` | Audit lineage. |

## Support and lifecycle values

Reviewers describe answer support with `supported`, `unsupported`, `provider_unavailable` and `pending`. Accuracy note: the implemented enum uses `processing`, `supported`, `partially_supported`, `insufficient_evidence`, `conflicting_evidence`, `clarification_required`, `provider_unavailable`, `validation_failed` and `cancelled`. `unsupported` and `pending` are not literal API values: unsupported claims are removed or downgraded during validation, while pending work is represented by `processing` or an in-flight stream.

`supported` answers require valid citations; unsupported claims are removed, amounts absent from deterministic evidence are cleared, and conflicts can adjust status to `conflicting_evidence`. Provider or schema failures return `provider_unavailable` or `validation_failed` rather than a fabricated answer.

## Deterministic calculation trace

`AssistantCalculationTraceOut.authority` is the literal `PostgreSQL`. Each entry carries `label`, integer `value_paise`, a textual `calculation` and `source_refs`. `residual_paise` is integer or `null`, and `limitations` discloses pending-settlement and comparison rules. Settlement answers show gross amount, refund deductions, processing fees, GST on fees, signed adjustments, expected and actual payout, and discrepancy. Payout-variance answers show component deltas and an unexplained remainder rather than implying causation.

## Charts

`AssistantChartOut.kind` may be `payment_trend`, `payout_comparison`, `settlement_status`, `payment_method`, `refund_trend`, `invoice_aging` or `deduction_waterfall`. Phase 21 currently generates `deduction_waterfall` for settlement and variance explanations and `invoice_aging` for overdue-invoice questions. Charts include `labels`, `series`, `table_headers`, `table_rows` and `limitations`; the table mirrors the plotted authoritative values.

## Streaming contract

`AssistantStreamEventOut` emits stable `assistant_stage` progress frames with `event="stage"` and stage values `understanding_question`, `retrieving_financial_records`, `searching_supporting_documents`, `calculating_financial_results`, `validating_evidence` and `preparing_response`. Terminal frames are `started`, `completed`, `cancelled` and `error`; error frames expose a sanitized `error_category` only. Each frame carries `request_id` and `message_id`, and completed frames carry the same persisted `AssistantMessageOut` returned by the non-streaming endpoint.

## Boundaries

No hidden reasoning or chain-of-thought field is persisted or returned. The live verifier explicitly checks that assistant payloads contain the notice, PostgreSQL-authoritative integer-paise traces and no secret material. Generated explanations are review-only and never replace authoritative calculations.
