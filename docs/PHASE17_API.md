# Phase 17 API

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

Base path: `/api/v1/reconciliation`. All endpoints require a real first-party session and server-controlled merchant context.

```text
GET  /summary
GET  /trends
GET  /settlements
GET  /transactions
GET  /refunds
GET  /invoices
GET  /fees
GET  /tax
GET  /discrepancies
GET  /payout-analysis
GET  /payout-explanation
POST /run
GET  /executions
GET  /executions/{execution_id}
GET  /results/{result_id}
GET  /results/{result_id}/evidence
GET  /results/{result_id}/calculation
GET  /results/{result_id}/relationships
GET  /results/{result_id}/assistant-context
POST /results/{result_id}/review
POST /results/{result_id}/notes
GET  /export
```

Query ranges are `today`, `7d`, `30d`, `90d`, `12m` and `custom`, evaluated in Asia/Kolkata and stored in UTC. Export formats are CSV, XLSX and PDF. Unauthenticated requests return `401`; insufficient roles return `403`.
