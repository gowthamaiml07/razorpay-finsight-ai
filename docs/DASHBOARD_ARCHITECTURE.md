# Dashboard architecture

## Scope

Phase 07 turns `/dashboard` into a single authoritative financial intelligence workspace. It uses PostgreSQL as the only source of financial truth, the existing committed-outbox SSE stream for change signals, and one backend aggregation endpoint for every range-dependent dashboard figure. The dashboard does not generate independent random totals and does not read simulation memory for financial values.

## Request flow

1. `frontend/app/dashboard/page.tsx` resolves range state from the URL (`range`, `start_date`, `end_date`, `granularity`, `series`, `insight_category`).
2. `frontend/lib/api/client.ts` validates the request with Zod and calls `GET /api/v1/dashboard/overview`.
3. `backend/app/api/v1/dashboard.py` parses and validates query parameters, then calls `DashboardService.overview`.
4. `backend/app/services/dashboard.py` applies the server-controlled demo merchant filter and executes grouped SQL for KPIs, trend, breakdowns, deductions, insights, health, recent transactions and upcoming settlements.
5. The endpoint returns integer paise, integer basis points, UTC timestamps and `data_mode: synthetic`.
6. React Query caches the response by exact parameter key per card. Failed requests surface an error card; loading states show skeletons.
7. Financial SSE events invalidate the overview key through the existing 300ms debounced manager. The browser refetches the authoritative endpoint; event payloads are not used as new financial totals.

## Backend components

- `backend/app/api/v1/dashboard.py`: overview route plus preserved legacy summary/activity routes.
- `backend/app/services/dashboard.py`: range resolution, SQL aggregation, deterministic insights and financial health checks.
- `backend/app/schemas/financial.py`: typed overview response models.
- `backend/tests/test_dashboard_overview.py`: range validation, arithmetic, zero-denominator, insight and health tests.

All merchant-owned queries include `merchant_id == settings.demo_merchant_id`. Naive datetimes are interpreted as Asia/Kolkata and normalized to UTC. Named ranges cannot be combined with custom dates; custom ranges require both dates and a maximum 366-day span.

## Frontend components

- `frontend/app/dashboard/page.tsx`: workspace composition, URL state, per-card query states and assistant placeholder.
- `frontend/components/dashboard/dashboard-date-range-control.tsx`: named/custom selector with accessible label `Select date range`.
- `frontend/components/dashboard/trend-chart-card.tsx`: sales/net/refunds series and granularity control.
- `frontend/components/dashboard/payment-method-breakdown.tsx` and `settlement-breakdown-chart.tsx`: existing charts adapted to the overview contract.
- `frontend/components/dashboard/deductions-card.tsx`: gross-to-net deduction waterfall.
- `frontend/components/dashboard/recent-transactions-card.tsx` and `upcoming-settlements-card.tsx`: authoritative record lists.
- `frontend/components/dashboard/insights-card.tsx`: deterministic insight filters, evidence and impact.
- `frontend/components/dashboard/financial-health-card.tsx`: reconciliation/freshness/publication checks.
- `frontend/components/dashboard/live-activity-feed.tsx`: filtered, display-only Pause/Resume; the SSE connection remains active.

`frontend/lib/api/queries.ts` and `frontend/lib/events/query-invalidation.ts` keep one shared stream and one authoritative refetch path. The dashboard persists filter state in the URL so a reload or shared link reproduces the same query.

## Financial integrity

- Money is stored and returned as integer paise.
- Ratios and changes are integer basis points.
- Percentages are derived with integer floor division and zero denominators return `0`.
- Comparison windows are the immediately preceding equal-duration period, inclusive of resolved boundaries.
- Trend buckets are generated in Asia/Kolkata, zero-filled and converted to UTC timestamps for transport.
- Auto granularity is hour for spans up to 1 day, day up to 31 days, week up to 120 days, otherwise month; coarse granularity is escalated automatically to stay under 400 points.
- Deterministic insights are labelled as deterministic rule output; no generated or unverified Gemini answer is shown.

## Boundaries

Phase 07 does not add Gemini/RAG, production authentication, Razorpay integration, new migrations or a second SSE connection. Legacy dashboard endpoints remain for compatibility, but the dashboard UI no longer calls them. `design-references/` only contains `.gitkeep`, so layout verification is DOM/responsive-overflow based and screenshots are artifacts for human review rather than pixel-diff references.
