# Phase 21 assistant financial visualizations

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Chart schema: `AssistantChartOut`. Rendering: `frontend/components/assistant/assistant-chart-card.tsx`.

## Purpose

Assistant visualizations explain deterministic financial results already present in PostgreSQL. They are generated from allowlisted tool output, not from Gemini prose, and always travel with the authoritative calculation trace and evidence. Integer paise remains the unit of record; formatting to rupees happens only at display time.

## Chart schema

| Field | Contract |
| --- | --- |
| `kind` | `payment_trend`, `payout_comparison`, `settlement_status`, `payment_method`, `refund_trend`, `invoice_aging` or `deduction_waterfall`. |
| `title` | Deterministic title, including the settlement reference when available. |
| `labels` | Component or record labels in stable order. |
| `series` | Named numeric series aligned to `labels`. |
| `table_headers`, `table_rows` | Text table mirroring the plotted values for accessible review. |
| `limitations` | Explicit scope notes such as pending-settlement and correlation limitations. |

Phase 21 currently produces two kinds: `deduction_waterfall` for settlement breakdown and payout-variance questions, and `invoice_aging` for overdue-invoice questions. The remaining schema kinds are reserved for existing deterministic financial visualizations and are validated on the client.

## Generated visualizations

**Settlement payout breakdown.** The latest or context-anchored settlement is read through `get_settlement_breakdown`. The trace and chart show gross allocated amount, negative refund deductions, processing fees, GST on fees, signed adjustments, expected payout, actual payout and discrepancy. Pending settlements are not treated as discrepancies.

**Payout variance.** Completed settlements in the resolved period are compared with the immediately preceding equal-length window. The chart shows component deltas for gross, refunds, fees, GST, signed adjustments, expected payout and actual payout, plus an unexplained remainder. Counts and any fallback anchor are disclosed; correlation is never presented as causation.

**Overdue invoice aging.** Sent or overdue invoices past their due date are read with authoritative allocations. The chart shows invoice number, days overdue and outstanding paise calculated as total invoice amount minus recorded allocations, floored at zero.

## Rendering and accessibility

`AssistantChartCard` uses Recharts with a responsive bar chart, stable semantic labels and a bordered table beneath the plot. The workspace **Charts** tab renders all charts attached to the latest assistant response, and the message card renders the paired integer-paise breakdown inline. The legacy Phase 19 `FinancialBreakdown` remains available in the preserved Financial Q&A panel.

Money is formatted with the shared `formatPaise` helper using signed tabular numbers. The application does not perform floating-point money arithmetic; chart input values originate from integer `value_paise` entries in the authoritative trace or tool output.

## Integrity controls

- Charts are deterministic for the same merchant-scoped records, periods and calculation version.
- Gemini cannot choose chart data, introduce amounts or suppress residual values.
- Every chart carries limitations, and supported answers must also carry validated evidence.
- Missing or unavailable series produce an explicit empty state rather than a synthetic replacement chart.

## Boundaries

Visualizations are review aids only. They do not represent confirmed fraud, financial loss, official filings, tax returns or accounting advice, and they do not execute payments, refunds, settlements or exports. Phase 20 retrieval and the Phase 19 Gemini gateway remain the only serving paths; Phase 21 adds no second RAG engine, embeddings, vector database or public deployment.
