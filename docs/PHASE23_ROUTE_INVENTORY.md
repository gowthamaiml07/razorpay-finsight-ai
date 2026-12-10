# Phase 23 route inventory

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (head, down `f21a1b2c3d4e`). Phase 23 adds no migration and no route family.

The final Next.js production build enumerated 40 route entries. Twelve are dynamic routes marked `ƒ`; the build completed all 29 prerender steps listed by Next.js.

## Route map

| Area | Routes |
| --- | --- |
| Root and diagnostics | `/`, `/_not-found`, `/dev/design-system` |
| Authentication | `/login` |
| Dashboard | `/dashboard` |
| Transactions | `/transactions`, `/transactions/[paymentId]` |
| Settlements | `/settlements`, `/settlements/[settlementId]` |
| Invoices | `/invoices`, `/invoices/new`, `/invoices/[invoiceId]`, `/invoices/[invoiceId]/edit` |
| Refunds | `/refunds`, `/refunds/new`, `/refunds/[refundId]` |
| Tax | `/tax`, `/tax/overview`, `/tax/processing-fees`, `/tax/invoice-gst`, `/tax/adjustments`, `/tax/reconciliation`, `/tax/compliance`, `/tax/reports`, `/tax/evidence`, `/tax/[recordId]` |
| Reports | `/reports`, `/reports/[reportId]` |
| Alerts | `/alerts`, `/alerts/[alertId]` |
| Reconciliation | `/reconciliation`, `/reconciliation/[reconciliationId]` |
| Documents | `/documents`, `/documents/[documentId]` |
| Knowledge | `/knowledge` |
| Assistant | `/assistant`, `/assistant/[conversationId]` |
| Guard | `/guard`, `/guard/[validationId]` |
| Settings | `/settings` |

## Dynamic routes

`/alerts/[alertId]`, `/assistant/[conversationId]`, `/documents/[documentId]`, `/guard/[validationId]`, `/invoices/[invoiceId]`, `/invoices/[invoiceId]/edit`, `/reconciliation/[reconciliationId]`, `/refunds/[refundId]`, `/reports/[reportId]`, `/settlements/[settlementId]`, `/tax/[recordId]` and `/transactions/[paymentId]`.

## Phase 23 visual audit coverage

The dedicated UI audit captures 14 authenticated surfaces and the login surface at seven viewports.

| Audited surface | URL |
| --- | --- |
| Dashboard | `/dashboard` |
| Transactions | `/transactions` |
| Settlements | `/settlements` |
| Refunds | `/refunds` |
| Invoices | `/invoices` |
| Tax | `/tax/overview` |
| Reports | `/reports?view=history` |
| Alerts | `/alerts?view=overview` |
| Reconciliation | `/reconciliation?view=overview` |
| Documents | `/documents?view=library` |
| Knowledge | `/knowledge?view=overview` |
| Assistant | `/assistant?view=conversation` |
| Guard | `/guard?view=overview` |
| Settings | `/settings?view=overview` |
| Login | `/login` |

Viewports: `1920x1080`, `1440x900`, `1280x800`, `1024x768`, `768x1024`, `390x844` and `360x800`.

## Route-state conventions

- Workspace views use `?view=` where the product has multiple tabs.
- Financial ranges, filters, sorting and pagination remain in the URL on their authoritative explorers.
- Detail routes keep their own tab or view state where implemented.
- SSE invalidation refreshes authoritative data without discarding the active URL state.
- Merchant context remains server-controlled and is never taken from a browser-supplied route or query parameter.

## Preservation

All Phase 05-22 route families remain present. Phase 23 changes visual tokens, shell consistency, component presentation, responsive behavior, semantics and notice rendering only; it does not remove routes, financial records, exports, role checks or SSE behavior.
