# Phase 23 interaction audit

Phase 23 reviewed the interaction language of the existing local product. The goal was consistency and reliability, not new business workflows.

## Interaction standards

- Navigation state is visible in the sidebar and header.
- Primary, secondary, ghost and destructive actions are visually distinct.
- Filters, tabs, sorting, pagination and date ranges do not unexpectedly discard URL state.
- Detail navigation preserves the context needed to return to an explorer.
- Dialogs and drawers trap attention, present a clear title and expose a clear cancel path.
- Loading, empty, error and permission-denied states are explicit.
- Financial actions remain synthetic and retain their existing confirmation, eligibility and backend validation behavior.
- SSE invalidation updates authoritative queries without replacing a user's active view.

## Audited interactions

| Interaction area | Checks | Evidence |
| --- | --- | --- |
| Shell navigation | Sidebar/header links, active state, account context, simulation and backend status remain visible | UI audit across all surfaces |
| Login | Local demo credentials, exact login notice, responsive presentation | UI audit login test; Phase 16 E2E |
| Dashboard | Range selector, KPI cards, trend/breakdown panels and insights render without overflow | UI audit; Phase 07 E2E |
| Transactions | Server filters, sorting, pagination, detail navigation and local formatting | Full E2E; Phase 09 specs |
| Settlements | Explorer filters, payout detail, evidence and export controls | Full E2E; Phase 08 specs |
| Invoices | Explorer, create/edit forms, line items, payments, credits, reminders and PDFs | Full E2E; Phase 10 specs |
| Refunds | Eligibility lookup, partial/full initiation, lifecycle, failure and impact views | Targeted Phase 12/refund checks; Phase 11 E2E |
| Tax | FY/quarter range state, explorer, exports, detail evidence and adjustments | Phase 12 targeted `20 passed`; UI audit |
| Reports | Template preview, generation, history, detail and downloads | Full E2E; Phase 13 specs |
| Alerts | Rule/test/restore, lifecycle, notifications, notes, evidence and CSV export | Full E2E; Phase 14 specs |
| Reconciliation | Run lifecycle, discrepancy review, detail evidence and exports | Full E2E; Phase 17 specs |
| Documents | Upload, processing, review, evidence and export views | Full E2E; Phase 18 specs |
| Knowledge/RAG | Retrieval, answers, evaluation and diagnostics views | Targeted Phase 20 run after backend restart: `10 passed, 2 skipped` |
| Assistant | Conversation navigation, streamed response, evidence, feedback, export and regeneration | Full E2E; targeted Phase 19 retry |
| Guard | Validation explorer, detail tabs, policies, evaluation and CSV export | Full E2E; Phase 22 specs |
| Settings | Preference writes, exports, health, diagnostics, model state and simulation scenarios | Targeted settings retry; UI audit |
| Simulation control | Start, pause, resume, stop, scenario confirmation and cancellation | Full and targeted E2E; simulator `stopped` at handoff |
| SSE invalidation | Filtered/page URL state remains intact after committed events | Preserved Phase 05-22 E2E coverage |

## Fixes made during Phase 23 verification

- A settings scenario-cancel interaction could click after a fast scenario had already completed, producing a conflict toast. The test now uses the `Settlement delay` scenario and cancels immediately while waiting for the documented `/cancel` response.
- Tax processed-refund tests selected transactions that the backend correctly rejects when they are already refunded. The test helper now filters on serialized `Captured` and `Partially Refunded` statuses.
- The UI audit waits for visible headings and exact notices before capturing, reducing false screenshots from partially rendered pages.

## Transient interaction failures

The final full Playwright run produced two environment-level transients:

1. A Phase 14 assertion observed the Next.js proxy return `500` for `/health` once.
2. A Phase 19 assistant generation assertion timed out waiting for the provider-backed response.

Both targeted retries passed. The proxy-backed frontend and backend were restarted together before later browser work. Full details and logs are recorded in `docs/PHASE23_TEST_REPORT.md`.

## Boundaries

- The audit does not simulate production concurrency or multi-worker assistant cancellation.
- No real external email, bank, gateway, tax-authority or notification action is triggered.
- The simulator was stopped at handoff.
- Phase 24 interaction work was not started.
