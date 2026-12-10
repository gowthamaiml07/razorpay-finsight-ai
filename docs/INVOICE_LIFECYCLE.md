# Invoice lifecycle

Phase 10 persists the invoice lifecycle in PostgreSQL through the versioned invoice API. The merchant is server-controlled from `settings.demo_merchant_id`.

```text
draft -> issued/sent -> paid
```

Overdue is derived by due date. Cancelled is terminal.

## Statuses

| Status | Meaning |
| --- | --- |
| `draft` | Draft invoice. |
| `issued` | Issued invoice. |
| `sent` | Sent invoice. |
| `paid` | Paid invoice. |
| `overdue` | Derived by due date for unpaid/partial invoices past due; paid/cancelled invoices are excluded. |
| `cancelled` | Terminal cancelled invoice. |

## Committed events

| Action | Event |
| --- | --- |
| Create | `invoice.created` |
| Update | `invoice.updated` |
| Issue | `invoice.issued` |
| Cancel | `invoice.cancelled` |
| Simulated allocation | `invoice.payment_allocated` |
| Reminder | `invoice.reminder_created` |
| Credit adjustment | `invoice.credit_adjusted` |

Events are committed after the database transaction and published through the existing outbox/SSE path.

## Live invalidation

The frontend uses one `EventSource`. Invoice events invalidate summary, trends, aging, customers, explorer, detail and subview React Query families while preserving URL filters. SSE payloads are change signals only.

## Direct routes

- Explorer: `/invoices`
- New invoice: `/invoices/new`
- Detail: `/invoices/[invoiceId]`
- Edit: `/invoices/[invoiceId]/edit`

## Boundaries

- No gateway integration.
- Reminders are recorded locally only; no email or SMS is sent.
- No full tax compliance.
- No Gemini or RAG.
- No production authentication.
- No public deployment.
