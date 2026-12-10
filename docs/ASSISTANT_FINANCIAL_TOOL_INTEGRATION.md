# Assistant financial tool integration

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Calculation version: `phase19-ai-tools-v1`.

## Design

The advanced assistant reuses the Phase 19 read-only tool registry. Gemini explains; it does not calculate, mutate, or select a merchant. Every tool receives the server-controlled merchant ID and rejects forbidden arguments such as `merchant_id`, `user_id`, `session_id`, `sql`, `query`, `payload`, `headers`, and `url`.

`/api/v1/assistant/capabilities` advertises `tool_count=15`, `mutation_tools=false`, and `hidden_reasoning_stored=false`.

## Advertised allowlist

| Tool | Purpose |
| --- | --- |
| `get_dashboard_summary` | Authoritative payment, refund, and settlement totals. |
| `get_transaction_details` | Merchant-scoped transaction by transaction or payment ID. |
| `get_settlement_details` | Merchant-scoped settlement record. |
| `get_settlement_breakdown` | Settlement waterfall in integer paise. |
| `get_refund_details` | Merchant-scoped refund record. |
| `get_invoice_details` | Merchant-scoped invoice record. |
| `get_processing_fee_summary` | Processing fee and GST totals. |
| `get_tax_summary` | GST component totals. |
| `get_reconciliation_result` | Merchant-scoped reconciliation result. |
| `compare_payout_periods` | Deterministic payout comparison. |
| `explain_payout_variance` | Deterministic payout variance components. |
| `get_financial_calculation_trace` | Authoritative calculation components. |
| `get_financial_evidence` | Bounded evidence records for an entity. |
| `get_document_metadata` | Synthetic document metadata. |
| `get_document_evidence` | Bounded document evidence and citations. |

All tools report `permission=ai:generate`, `mutates_financial_records=false`, and `accepts_merchant_id=false`.

## Assistant tool selection

The assistant's deterministic layer chooses tools from the validated question context:

- Settlement, payout, deduction, or settlement reference context: `get_settlement_breakdown`.
- Refund context or refund question: `get_refund_details`.
- Document context: `get_document_evidence`.
- Payment, revenue, performance, or success-rate question: `get_dashboard_summary`.
- Fee or GST question: `get_processing_fee_summary`.
- Payout variance question: a deterministic current-versus-previous completed-payout comparison.
- Overdue/aging question: deterministic merchant-scoped invoice aging evidence.

Outputs are capped at 6 per message, deduplicated as evidence, and appended to retrieval's deterministic tool outputs up to 8 entries. Tool evidence is labelled `verified=true`, `source_authority=authoritative_database_record`, `untrusted=false`, and score `1.0`.

## Integer-paise traces

Settlement and payout-variance answers produce an `AssistantCalculationTraceOut` with `authority="PostgreSQL"` and `calculation_version=phase19-ai-tools-v1`. Entries carry `label`, signed `value_paise`, a deterministic calculation description, and source refs. Residual paise is disclosed; pending settlements are not treated as discrepancies; correlation is not presented as causation.

The UI renders traces with tabular numbers, source formulas, residual rows, and the statement that Gemini output never performs the calculation.

## Deterministic charts

| Chart kind | Trigger |
| --- | --- |
| `deduction_waterfall` | Settlement breakdown or payout variance. |
| `invoice_aging` | Overdue invoice and aging questions. |

Other chart kinds are retained in the schema for compatibility but are not fabricated by the assistant. Charts include labels, deterministic series, tabular values, and limitations.

## Injection containment

- Prompt and document text are untrusted.
- Entity IDs are validated against merchant-owned records before tools run.
- Tool argument keys and value lengths are validated.
- RAG evidence verification gates generated claims; unsupported or conflicting answers are not marked verified.
- Document-derived evidence remains review-only until a human reviews it.
- No tool can call external URLs, execute SQL from user input, change configuration, or create financial records.

## Accuracy caveats

- The assistant currently calls a subset of the 15 advertised tools directly through `execute_tool`; the allowlist is not a promise that every tool is invoked for every question.
- `compare_payout_periods` and `get_overdue_invoices` are deterministic read-only outputs built in the assistant service; they are not new mutation capabilities and do not expand the Phase 19 tool registry.
- Tool evidence is authoritative for recorded values, but generated explanations remain review-only.
