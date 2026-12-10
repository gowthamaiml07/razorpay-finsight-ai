# Tax report generation

Phase 12 report generation exports authoritative SQL-backed workspace sections as CSV or PDF. Reports are accountant-review artifacts and are never filed with a tax authority.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Endpoint

`GET /api/v1/tax/intelligence/reports/export` requires:

- `report`: one of `invoice_gst`, `processing_fees`, `settlement_deductions`, `refund_adjustments`, `credit_adjustments`, `reconciliation`, `missing_evidence`, `period_summary`, `accountant_review`.
- `format`: `csv` or `pdf`, default `csv`.
- Shared tax compliance query parameters such as `range`, `start_date`, `end_date`, `date_basis`, `financial_year`, `quarter`, `reference_type`, filters and pagination.

Unsupported reports return `400 invalid_report`; unsupported formats return `400 invalid_format`. The export service forces `page=1` and `page_size=200`, so a report is a bounded snapshot of the selected section, not an unbounded database dump.

A hidden compatibility alias is available at `/api/v1/tax/compliance/reports/export`.

## CSV behavior

- `text/csv` response with `Content-Disposition: attachment`.
- Column names are the sorted union of keys in the exported rows; an empty cohort emits a single `No records in scope` row.
- Spreadsheet formula characters are escaped by the shared CSV cell helper.
- Files are also written under `storage/exports/phase12/`, for example `tax_processing_fees_2026-11.csv`.

## PDF behavior

- Deterministic A4 PDF generated with `reportlab==4.4.4`.
- Title, cohort label, disclaimer, and up to the first eight keys and forty rows.
- Files are written under `storage/exports/phase12/`, for example `tax_period_summary_2026-11.pdf`.
- If the PDF dependency is unavailable, the API returns a standardized `500 pdf_dependency_missing` error rather than a fake report.

## Accountant review workflow

The `/tax/compliance` workspace supports persisted internal review notes and reminders:

- `GET` and `PUT /api/v1/tax/intelligence/review-note` keyed by `financial_year` and optional `tax_period`.
- `GET` and `POST /api/v1/tax/intelligence/review-reminders`, plus `PATCH /review-reminders/{id}`.
- Note statuses: `not_reviewed`, `under_review`, `reviewed_internally`, `additional_evidence_required`.
- Migration `c7f0a9d4e1b8` created merchant-scoped `tax_review_notes` and `tax_review_reminders`; it upgraded non-destructively from `b4e7c1d9f2a6`.

E2E covered accountant review note/reminder flow, CSV and PDF downloads, period/FY/quarter state and SSE invalidation preserving URL state.

## Boundaries

Generated files contain synthetic readiness evidence only. They are not official GST returns, e-invoices, e-waybills, tax assessments or tax advice; no filing or submission endpoint exists.
