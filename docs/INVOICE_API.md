# Invoice API

Base path: `/api/v1/invoices`. All data is merchant-scoped on the server from `settings.demo_merchant_id`.

## Shared query parameters

| Parameter | Values | Notes |
| --- | --- | --- |
| `range` | `today`, `yesterday`, `7d`, `30d`, `90d`, `365d`, `12m`, `this_month`, `last_month`, `custom` | Named or custom range. |
| `start_date`, `end_date` | `YYYY-MM-DD` | `custom` requires both values. Custom day boundaries are Asia/Kolkata; storage is UTC. |
| `date_basis` | `issued_at`, `due_at`, `updated_at` | Date field used for range filtering. |
| `search` | string | Invoice search value. |
| `customer_reference` | string | Filter by customer reference. |
| `invoice_number` | string | Filter by invoice number. |
| `status` | `draft`, `issued`, `sent`, `paid`, `overdue`, `cancelled` | Invoice status filter. |
| `min_amount_paise`, `max_amount_paise` | integers | Amount range in paise. |
| `page`, `page_size` | integers | `page_size` is capped at 200. |
| `sort_by`, `sort_order` | sort key and direction | Server-side sorting. |
| `granularity` | trend bucket granularity | Trend route and chart only. |

There is no `collection_status` filter, no `min_outstanding_paise` filter and no `overdue=yes|no|all` filter.

## Routes

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/summary` | Summary KPIs and metrics. |
| `GET` | `/trends` | Trend data for the current range. |
| `GET` | `/aging` | Receivables aging data. |
| `GET` | `/customers` | Customer-level invoice data. |
| `GET` | `/explorer` | Filtered, sorted, paginated invoice rows. |
| `GET` | `/export` | CSV snapshot of the exact filtered explorer query with attachment headers. |
| `GET` | `/{invoice_id}/detail` | Authoritative invoice detail. |
| `GET` | `/{invoice_id}/line-items` | Invoice line items. |
| `GET` | `/{invoice_id}/payments` | Linked payment records. |
| `GET` | `/{invoice_id}/timeline` | Invoice timeline. |
| `GET` | `/{invoice_id}/evidence` | Linked evidence records and limitations. |
| `GET` | `/{invoice_id}/reminders` | Locally recorded reminders. |
| `GET` | `/{invoice_id}/pdf` | Deterministic development PDF. |
| `POST` | `/` | Create a draft invoice. |
| `PATCH` | `/{invoice_id}` | Update an invoice. |
| `POST` | `/{invoice_id}/issue` | Issue an invoice. |
| `POST` | `/{invoice_id}/cancel` | Cancel an invoice. |
| `POST` | `/{invoice_id}/reminders` | Record a reminder locally. |
| `POST` | `/{invoice_id}/simulate-payment` | Simulate a payment allocation. |

## Response guarantees

Summary KPI keys:

```text
total_invoices
billed_paise
collected_paise
outstanding_paise
overdue_paise
```

Metric keys:

```text
paid_invoices
issued_invoices
overdue_invoices
cancelled_invoices
collection_rate_bps
average_invoice_paise
```

- Money is integer paise; ratios are integer basis points; no float money math is used.
- Derived collection uses linked payment allocations net of linked processed refunds and credit adjustments.
- Evidence view shows linked records and honest limitations.
- GST calculation: item net = `quantity*unit_price_paise - discount_paise`; tax = `round_half_up(net*tax_rate_bps/10000)`; line total = `net + tax`; invoice billed = sum line totals.
- Aging buckets are based on the Asia/Kolkata due date; overdue covers only unpaid/partial invoices past due and excludes paid/cancelled invoices.
- CSV export is a snapshot of the exact filtered explorer query with attachment headers.
- PDF rendering is deterministic development output using `reportlab==4.4.4`; it is labelled synthetic/demo and is not a tax invoice or legally compliant document.
- Reminders are recorded locally only; no email or SMS is sent.
- All merchant-owned records remain scoped by the server-controlled merchant ID.
