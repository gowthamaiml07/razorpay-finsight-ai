# Invoice module architecture

Phase 10 implemented authoritative database-backed invoice management and payment tracking. PostgreSQL is the only source of financial truth. The merchant is server-controlled from `settings.demo_merchant_id`; the browser never supplies a merchant ID and never derives authoritative totals from visible rows.

## Request flow

1. The shell uses one `EventSource` through the shared event manager.
2. Invoice URL state is read from search parameters: `range`, `start_date`, `end_date`, `date_basis`, `search`, `customer_reference`, `invoice_number`, `status`, `min_amount_paise`, `max_amount_paise`, `page`, `page_size`, `sort_by`, `sort_order` and `granularity`.
3. React Query fetches summary, trends, aging, customers, explorer and detail/subview data from `/api/v1/invoices` using those exact parameters.
4. Filters, sorting, pagination, date basis and chart granularity write patches back to the URL; the API response remains authoritative.
5. Invoice SSE events invalidate summary, trends, aging, customers, explorer, detail and subview React Query families while preserving URL filters.
6. Detail, edit, line-item, payment, timeline, evidence, reminder and PDF views are scoped by server-controlled invoice ID.

## Backend boundaries

- `backend/app/api/v1/invoices.py`: versioned `/api/v1/invoices` routes.
- `backend/app/schemas/invoice_intelligence.py`: typed invoice request and response contracts.
- `backend/app/services/invoice_intelligence.py`: database-backed invoice intelligence service.
- `backend/app/models/invoice.py`: invoice persistence model.
- `backend/app/models/transaction.py`: linked transaction persistence model.
- `backend/alembic/versions/7b3d9e1c5f42_phase10_invoice_intelligence.py`: Phase 10 invoice migration.
- `backend/app/core/enums.py`: invoice lifecycle and status enums.
- `backend/app/schemas/events.py`: committed event schemas.

## Frontend boundaries

- `frontend/app/invoices/page.tsx`: invoice explorer route.
- `frontend/app/invoices/new/page.tsx`: new-invoice route.
- `frontend/app/invoices/[invoiceId]/page.tsx`: invoice detail route.
- `frontend/app/invoices/[invoiceId]/edit/page.tsx`: invoice edit route.
- `frontend/components/invoices/*`: invoice filters, tables, detail sections and dialogs.
- `frontend/lib/api/invoices.ts`: typed invoice API requests.
- `frontend/lib/data/invoices.ts`: URL state and React query options.
- `frontend/lib/invoice-math.ts`: local deterministic invoice math helpers; authoritative values remain API-derived.

## State and authority

- URL state survives refresh, browser back/forward and direct links.
- SSE payloads are change signals only; no event payload is displayed as an invoice total.
- CSV export is a snapshot of the exact filtered explorer query with attachment headers.
- Evidence view shows linked records and honest limitations.
- Failed requests surface errors; no fake success data is substituted.

## Controlled demo scenarios

Created on 2026-11-26:

| Scenario | State | Invoice ID | Invoice number | Linked record |
| --- | --- | --- | --- | --- |
| A | draft | `b9c3a737-aa5c-495d-b0fc-bf3e770b80a0` | `INV-P10B-170204-A` | — |
| B | overdue partial | `e9d58f74-8664-45ad-9312-4eb6ce0bb84c` | `INV-P10B-170204-B` | — |
| C | paid | `5ac40506-354a-4c46-b8ae-9817588c47ee` | `INV-P10B-170204-C` | — |
| D | paid with processed refund | `1836d47d-334f-4d7e-ba42-81ad6544a0cc` | `INV-P10B-170204-D` | transaction `0d07808f-744a-4e07-877d-e51501eaf473` |

## Boundaries not implemented

- No gateway integration.
- No email or SMS delivery.
- No full tax compliance.
- No Gemini or RAG.
- No production authentication.
- No public deployment.
