# Reports module architecture

Phase 13 adds a premium, database-backed Financial Reports workspace without changing the source-of-truth rules established in earlier phases. PostgreSQL remains authoritative. The browser never computes persisted report totals, and Gemini is not used.

> Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.

## Request flow

1. The App Router pages `/reports` and `/reports/[reportId]` render the shared shell and the report workspace components.
2. React Query reads typed APIs from `frontend/lib/api/reports.ts`; report query keys live in `frontend/lib/api/queries.ts`.
3. `POST /api/v1/reports/preview` resolves the period, builds authoritative rows from PostgreSQL, calculates summary/comparison/charts/insights/evidence coverage and returns a non-persisted preview.
4. `POST /api/v1/reports/generate` validates the template and period, applies idempotency, writes a merchant-scoped `generated_reports` row, records a committed-outbox `report.queued` event and schedules generation.
5. Generation claims the queued report, marks it `processing`, emits `report.processing`, builds an immutable snapshot, exports CSV/XLSX/PDF under `storage/reports/`, stores evidence and audit rows, commits, then emits `report.completed`. Failures commit a `failed` state, audit row and `report.failed` event.
6. The existing SSE stream delivers report lifecycle frames. The frontend event manager classifies `report.*` into one report family and batches authoritative query invalidation; the payload never supplies report figures.
7. Detail views read the immutable snapshot, records, evidence, audit, assistant context and download endpoints. `ai_status` is always `development_not_configured`.

## Backend boundaries

- `backend/app/models/reporting.py`: merchant-scoped configurations, generated reports, schedules, schedule runs, evidence and audit events.
- `backend/alembic/versions/a3f7c1e9d2b4_phase13_reports.py`: additive migration; down revision `b4e7c1d9f2a6`.
- `backend/alembic/versions/d4c8b7f6a2e9_phase13_report_evidence_bigint.py`: widens `report_evidence.recorded_value_paise` to `BIGINT`; down revision `a3f7c1e9d2b4`.
- `backend/app/schemas/reports.py`: Pydantic request/response validation.
- `backend/app/services/report_templates.py`: template catalog, `phase13-v1` calculation version and exact synthetic-data notice.
- `backend/app/services/report_periods.py`: Asia/Kolkata ranges, FY/quarter cohorts, custom dates and comparable prior periods.
- `backend/app/services/report_data.py`: authoritative row builders, summary, comparison, grouped charts, deterministic insights and evidence mapping.
- `backend/app/services/report_exports.py`: CSV/XLSX/PDF generation, formula-injection guards and checksum-ready bytes.
- `backend/app/services/reporting.py`: generation orchestration, idempotency, schedules, history, storage, retries, recovery and assistant context.
- `backend/app/api/v1/reports.py`: `/api/v1/reports/*` routes.
- `backend/app/main.py`: startup recovery for interrupted reports and a 30-second scheduler loop.

## Frontend boundaries

- `frontend/app/reports/page.tsx`: premium builder/history/schedules workspace.
- `frontend/app/reports/[reportId]/page.tsx`: generated report detail with summary, charts, records, evidence, audit and assistant context.
- `frontend/components/reports/*`: reusable report primitives, workspace tabs, builder, history, schedules, detail sections and deterministic AI panel.
- `frontend/lib/data/reports.ts`: URL state parsing/serialization, config mapping and template-aware state normalization.
- `frontend/lib/events/*`: report event classification and batched authoritative invalidation.
- `frontend/lib/api/queries.ts`: report query keys, queries, mutations and invalidation helpers.

## Persistence and storage

All report tables include `merchant_id`. Configurations and schedules are mutable; generated reports and their snapshots are immutable. Evidence rows and audit events remain queryable after completion. Generated files live only under backend-controlled `storage/reports/<merchant>/<report-id>/` and are served through an authenticated-by-server-scope download route with `Cache-Control: no-store` and an `X-Report-Checksum` header.

## Boundaries not crossed

- No real Razorpay, gateway, bank, email or GST filing operation.
- No production authentication or public deployment.
- No Gemini/RAG answer, fake verification or fabricated citation.
- No browser-supplied merchant ID; merchant context is server-controlled.
- No generated report totals from visible table rows or independent random fixtures.
