# Tax module architecture

Phase 12 expands the tax area into two layers: retained tax-intelligence endpoints for backwards compatibility and a new SQL-backed tax/compliance workspace. All figures come from PostgreSQL through versioned APIs, with server-controlled merchant scope and integer-paise money.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Routes

The frontend exposes:

- `/tax` — legacy-compatible authoritative overview.
- `/tax/overview` — range/period-aware KPI and trend view.
- `/tax/processing-fees` — fee and GST cohort analysis.
- `/tax/invoice-gst` — eligible invoice GST analysis.
- `/tax/adjustments` — settlement deductions, refund adjustments and credit adjustments.
- `/tax/reconciliation` — reconstruction and reconciliation v2 views.
- `/tax/compliance` — compliance readiness, data quality, insights and review workflow.
- `/tax/reports` — CSV/PDF report generation and downloads.
- `/tax/evidence` — evidence feed and citation paths.
- `/tax/[recordId]` — authoritative detail, breakup, source, timeline, evidence and adjustments.

The production build generated 25 static pages including all eight `/tax` section routes.

## Request flow

1. The shell opens exactly one shared `/api/v1/events/stream` connection.
2. URL state is validated with Zod in `frontend/lib/data/tax.ts`; cache keys are built in `frontend/lib/api/tax.ts`.
3. React Query fetches SQL-backed endpoints under `/api/v1/tax/intelligence/*` and retained intelligence endpoints in parallel where needed.
4. `history.replaceState` persists period, financial year, quarter, range, custom dates, date basis, granularity, reference/source filters, sorting and pagination.
5. Committed payment, refund, settlement, adjustment, invoice, alert and anomaly events invalidate only relevant tax query families through the shared debounced path. SSE payloads are change signals; all financial values are refetched from authoritative APIs.
6. Filtered SSE invalidation was verified to preserve FY/quarter URL state.

## Backend boundaries

- New router: `backend/app/api/v1/tax_compliance.py`, mounted under `/api/v1/tax/intelligence`; hidden alias prefix `/api/v1/tax/compliance/...` is excluded from OpenAPI.
- New service: `backend/app/services/tax_compliance.py`.
- New schemas: `backend/app/schemas/tax_compliance.py`.
- New models: `backend/app/models/tax_review.py` (`tax_review_notes`, `tax_review_reminders`).
- New tests: `backend/tests/test_tax_compliance.py`.
- Retained router/service/schemas: `tax_intelligence.py` files and `backend/app/models/tax_adjustments.py`.
- Migration head: `c7f0a9d4e1b8 (head)`, down revision `b4e7c1d9f2a6`, non-destructively adding review notes and reminders.
- Verifier: `scripts/verify_phase12_tax.py`; performance probe: `scripts/measure_phase12_tax.py`.
- Reports: `data/manifests/phase12_tax_verification.json`, `data/manifests/phase12_tax_performance.json`.

## Financial model

Monetary values are integer paise; rates and readiness are integer basis points. Financial years run April–March in Asia/Kolkata, with Q1 April–June through Q4 January–March. Processing fees, invoice GST, component splits, settlement deductions, refund reversals and credit adjustments use distinct authoritative sources and are never double-counted. Signed refund adjustments are unique per `(merchant_id, refund_id, tax_record_id, allocation_sequence)`.

## Verification summary

Backend Pytest passed `149` tests; frontend lint, typecheck, `89` unit tests and production build passed; full Playwright passed `143` tests with `15` intentional skips; the dataset validator passed `23` checks; SQL-vs-API verification passed `36` checks. See `docs/PHASE12_TEST_REPORT.md` and `docs/PHASE12_COMPLETION_AUDIT.md`.

## Honest limitations

- `data_mode` is `synthetic`; no filing, official e-invoice/e-waybill, legal or tax advice is offered.
- Anomalies, reconciliation and data-quality checks are deterministic rules, not AI or human verification.
- Place of supply is not modelled; missing GSTIN or rate is reported, not inferred.
- Legacy filing checklist remains the local performance bottleneck; see `docs/TAX_PERFORMANCE_REPORT.md`.
- Gemini/RAG, production authentication, real gateway/bank operations and public deployment remain out of scope. Phase 13 was not started.
