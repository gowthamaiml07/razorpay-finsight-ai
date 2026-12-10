# Transactions module architecture

Phase 09 turns `/transactions` into one authoritative payment investigation workspace and `/transactions/[paymentId]` into a direct-linkable transaction detail route. PostgreSQL remains the only source of financial truth. The browser never derives totals from visible rows and never trusts a merchant ID.

## Request flow

1. The shell opens exactly one SSE connection through the shared `EventStreamManager`.
2. The explorer URL state is read from search parameters: `range`, `start_date`, `end_date`, `date_basis`, `status`, `payment_method`, `refund_status`, `settlement_status`, `search`, `min_amount`, `max_amount`, `failure_category`, `discrepancy`, `payment_id`, `order_id`, `customer_reference`, `invoice_reference`, `settlement_reference`, `page`, `page_size`, `sort_by`, `sort_order` and `granularity`.
3. React Query fetches summary, trends, payment methods, failures and explorer rows from versioned transaction APIs using those exact parameters.
4. Filters, sorting, pagination, date basis and chart category clicks write patches back to the URL; the API response remains authoritative.
5. Financial SSE frames mark all transaction intelligence query families stale through one 300 ms debounced invalidation path. Event payloads are never rendered as totals.
6. Detail fetches detail, breakdown, settlement allocations, refunds, invoice and evidence by server-controlled payment ID. Evidence rows carry citation-style source metadata and never imply AI verification.

## Backend boundaries

- `backend/app/api/v1/transaction_intelligence.py` exposes versioned read routes and CSV downloads.
- `backend/app/services/transaction_intelligence.py` owns SQL aggregation, IST day boundaries, status classification, breakdown formulas, evidence lookup, timeline construction and CSV formatting.
- `backend/app/schemas/transaction_intelligence.py` defines Pydantic request/response contracts with integer paise and integer bps.
- The intelligence router is mounted before the legacy transaction router so `/summary`, `/trends`, `/explorer` and `/{payment_id}/...` paths are not captured by the legacy detail route.
- No migration was added; Phase 09 reads the existing Phase 02/03/05 schema.

## Frontend boundaries

- `frontend/lib/data/transactions.ts` owns URL parsing, Zod-compatible validation, IST range helpers, rupee-to-paise parsing and query options.
- `frontend/lib/api/client.ts` owns typed request functions and blob CSV downloads.
- `frontend/components/transactions/` contains the filter bar, KPI grid, analytics cards, explorer table, live feed and detail sections.
- `frontend/lib/events/query-invalidation.ts` expands transaction query families for payment, refund, settlement, adjustment and anomaly events.
- The explorer table is server-side paginated and sorted; analytics charts provide filter controls, not computed financial totals.

## State and authority

- URL state survives refresh, browser back/forward and direct links.
- SSE payloads are change signals only; no event payload is displayed as a transaction total.
- Simulated records and evidence remain labelled `Synthetic data` or `Sandbox` in the shell and page headers.
- Error and empty states are rendered from request state; failed requests are never replaced with fake success data.
- The assistant preview remains explicitly pending Gemini configuration and never claims verified answers.

## Boundaries not implemented

- No payment initiation, refund initiation, settlement execution or bank transfer.
- No full invoice management, document extraction, RAG pipeline or production authentication.
- No browser-side derived financial totals and no merchant ID from browser input.
