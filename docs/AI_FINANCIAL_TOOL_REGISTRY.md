# AI financial tool registry

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`. Calculation version: `phase19-ai-tools-v1`.

## Allowlist

| Tool | Purpose |
| --- | --- |
| `get_dashboard_summary` | Authoritative payment, refund and settlement totals. |
| `get_transaction_details` | Merchant-scoped transaction details by transaction or payment ID. |
| `get_settlement_details` | Merchant-scoped settlement record. |
| `get_settlement_breakdown` | Settlement waterfall in integer paise. |
| `get_refund_details` | Merchant-scoped refund record. |
| `get_invoice_details` | Merchant-scoped invoice record. |
| `get_processing_fee_summary` | Authoritative processing fee and GST totals. |
| `get_tax_summary` | Authoritative GST component totals. |
| `get_reconciliation_result` | Merchant-scoped reconciliation result. |
| `compare_payout_periods` | Deterministic payout comparison. |
| `explain_payout_variance` | Deterministic payout variance components. |
| `get_financial_calculation_trace` | Authoritative calculation components. |
| `get_financial_evidence` | Bounded evidence records for an entity. |
| `get_document_metadata` | Merchant-scoped synthetic document metadata. |
| `get_document_evidence` | Bounded document evidence and citations. |

Every tool reports `permission=ai:generate`, `mutates_financial_records=false` and `accepts_merchant_id=false`.

## Execution rules

- Arguments must be JSON objects with only documented keys.
- Values must be non-empty strings of at most 80 characters.
- Entity tools require at least one documented entity identifier.
- `merchant_id`, `user_id`, `session_id`, `sql`, `query`, `payload`, `headers` and `url` are forbidden.
- Every database query combines the entity identifier with the server merchant ID.
- Evidence is deduplicated and capped at 8 entries.
- Tool executions persist status, duration, result size, evidence refs and error code.
- Rejected calls become warning rows; they never mutate records.

## Calculation trace

Settlement and dashboard tools return integer-paise values with `source_path` and evidence refs. The gateway builds the trace from recorded values only and labels each entry as `PostgreSQL recorded value; no Gemini arithmetic used`.

See `docs/AI_FUNCTION_CALLING.md`, `docs/FINANCIAL_INTEGRITY_RULES.md` and `docs/AI_SECURITY_REPORT.md`.
