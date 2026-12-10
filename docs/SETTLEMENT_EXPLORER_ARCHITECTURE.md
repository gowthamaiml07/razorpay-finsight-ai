# Settlement Explorer architecture

Phase 08 turns `/settlements` into one authoritative payout investigation workspace and `/settlements/[settlementId]` into a direct-linkable payout detail route. PostgreSQL remains the only source of financial truth. The browser never derives totals from visible table rows and never trusts a merchant ID.

## Request flow

1. The shell opens exactly one SSE connection through the shared `EventStreamManager`.
2. The explorer URL state is read from search parameters: `range`, `start_date`, `end_date`, `date_basis`, `status`, `reconciliation`, `discrepancy`, `scheduled`, `search`, `min_amount`, `max_amount`, `page`, `page_size`, `sort_by` and `sort_order`.
3. React Query fetches summary, trends and explorer rows from the versioned settlement APIs using those exact parameters.
4. The trend chart and distribution categories write filter patches back to the URL instead of applying client-side financial aggregation.
5. Financial SSE frames mark the summary, trend and explorer queries stale through one 300 ms debounced invalidation path; refetched API responses remain authoritative.
6. Payout detail fetches detail, breakdown and subview queries by server-controlled settlement ID. Detail subviews do not poll while SSE is healthy; fallback polling refetches every 15 seconds only after stream failure.

## Backend boundaries

- `backend/app/api/v1/settlement_explorer.py` exposes versioned read routes and CSV downloads.
- `backend/app/services/settlement_explorer.py` owns SQL aggregation, IST day boundaries, reconciliation classification, evidence lookup, timeline construction and CSV formatting.
- `backend/app/schemas/settlement_explorer.py` defines Pydantic request/response contracts with integer paise and integer bps.
- The explorer router is mounted before the legacy settlement router so specific `/summary`, `/trends` and `/explorer` paths are not captured by `/{settlement_id}`.
- No migration was added; Phase 08 reads the existing Phase 02/03/05 schema.

## Frontend boundaries

- `frontend/lib/data/settlements.ts` owns URL parsing, Zod validation, date-bucket helpers and query options.
- `frontend/lib/api/client.ts` owns typed request functions and blob CSV downloads.
- `frontend/components/settlements/` contains the filter bar, KPI grid, analytics cards, explorer table and detail sections.
- `frontend/lib/events/query-invalidation.ts` expands all settlement query families for payment/anomaly and settlement events.
- The explorer table is server-side paginated/sorted; the analytics charts provide filter controls, not computed financial totals.

## State and authority

- URL state survives refresh, browser back/forward and direct links.
- SSE payloads are change signals only; no event payload is displayed as a settlement total.
- Simulated records and evidence remain labelled `Synthetic data` or `Development · stopped` in the shell and page headers.
- Error and empty states are rendered from request state; failed requests are never replaced with fake success data.
