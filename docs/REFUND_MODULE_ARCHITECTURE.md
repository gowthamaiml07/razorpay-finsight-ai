# Refund module architecture

Phase 11 adds an authoritative refund-management module on top of the Phase 05–10 PostgreSQL, SSE and React Query platform. PostgreSQL remains the source of truth; all merchant-owned rows are scoped by `merchant_id`.

## Backend layers

- `backend/app/api/v1/refund_intelligence.py` exposes versioned summary, analytics, explorer, export, eligibility, CRUD and detail sub-resource routes under `/api/v1/refunds`.
- `backend/app/services/refund_intelligence.py` resolves ranges and filters, computes deterministic KPIs, allocations, aging, reason/failure analytics, CSV exports and SSE payloads.
- `backend/app/services/financial.py` owns `RefundService`, integer-paise validation, lifecycle transitions, idempotency checks, reservations and committed outbox events.
- `backend/app/services/simulation/operations.py` emits synthetic refund operations using the same service, with `refund.created` published at creation and `refund.processed` or `refund.failed` after the lifecycle transition.
- `backend/alembic/versions/9c2b1a7e4f60_phase11_refund_intelligence.py` adds refund type, idempotency, request hash, status timestamp and supporting indexes without rewriting historical records.

## Frontend layers

- `frontend/app/refunds/page.tsx` owns URL-persisted filter, range, sort, pagination and analytics state.
- `frontend/app/refunds/new/page.tsx` and `frontend/components/refunds/refund-initiation-form.tsx` provide eligibility search, amount validation, confirmation, process/fail actions and deterministic preview.
- `frontend/app/refunds/[refundId]/page.tsx` and `frontend/components/refunds/refund-detail-sections.tsx` expose overview, timeline, payment, impact, settlements, invoice and evidence views.
- `frontend/components/assistant/assistant-panel.tsx` consumes `refund_id` and `reference` query parameters as context while still labelling Gemini as development/not configured.

## Data flow

1. Browser writes filter state to the URL and React Query requests authoritative API data.
2. FastAPI validates inputs with Pydantic and resolves the server-controlled merchant.
3. Services read integer-paise rows from PostgreSQL and derive all displayed figures.
4. State changes commit in one DB transaction; `EventService` writes outbox rows in that transaction.
5. The dispatcher publishes committed financial events over the existing single SSE stream.
6. The frontend deduplicates events, preserves URL state and invalidates matching React Query keys.

No real gateway, bank, Razorpay or Gemini operation is performed. All generated refunds are labelled synthetic.
