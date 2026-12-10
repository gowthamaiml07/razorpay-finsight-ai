# Phase 17 module architecture

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

- Application version: `1.0.0-phase17`; migration: `b17c1d2e3f4a` (down `a16b1c2d3e4f`); calculation version: `phase17-reconciliation-v1`; matching version: `phase17-matching-v1`.
- Backend modules: `backend/app/models/reconciliation.py`, `backend/app/schemas/reconciliation.py`, `backend/app/services/reconciliation.py`, `backend/app/api/v1/reconciliation.py`.
- Frontend routes: `/reconciliation` and `/reconciliation/[reconciliationId]`; URL state is authoritative for view, range, filters, sort and page.
- PostgreSQL remains the source of truth. All merchant-owned records include `merchant_id`; all amounts are integer paise.
- Deterministic runs persist executions, results, evidence records, calculation traces, relationships, notes, snapshots and committed outbox events.
- SSE invalidation uses the shared Phase 05 event manager and React Query synchronization; filtered URLs survive reconciliation lifecycle events.
- Dashboard and report templates consume reconciliation summaries without introducing independent totals.
- Phase 18 was not started and requires explicit approval.
