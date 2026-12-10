# Phase 12 test report

Status: complete for the expanded Phase 12 tax and compliance intelligence scope. Phase 13 was not started.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Phase 11 readiness

```text
backend refund tests:                28 passed in 8.58s
Playwright phase11 desktop tests:    12 passed in 57.5s
```

## Migration and database

```text
from backend/: backend\.venv\Scripts\python.exe -m alembic current
c7f0a9d4e1b8 (head)

migration: c7f0a9d4e1b8_phase12_tax_compliance.py
down revision: b4e7c1d9f2a6
result: non-destructive upgrade applied
```

Revision `c7f0a9d4e1b8` adds merchant-scoped `tax_review_notes` and `tax_review_reminders`. PostgreSQL on port `5432` was reachable throughout; the development `finsight_ai` database was not reset or dropped.

## Backend, frontend and validator

```text
from backend/: & .\.venv\Scripts\python.exe -m pytest --tb=no --disable-warnings
149 passed, 1 warning in 23.50s

frontend npm run lint
passed

frontend npm run typecheck
passed

frontend npm run test
12 files passed, 89 tests passed

frontend npm run build
passed; compiled and generated 25 static pages including all eight /tax section routes

backend\.venv\Scripts\python.exe scripts/validate_dataset.py --output data/manifests/validation_report.json
validation_passed=true; 23 PASS checks

npx playwright test --config tests/playwright.config.ts --reporter=line
143 passed, 15 skipped (13.0m)
```

The 15 skips are the intentional platform-width cases inherited from earlier phases. Failed requests were surfaced; no fake success response was substituted.

## Controlled SQL-vs-API verification

Command: `backend\.venv\Scripts\python.exe scripts/verify_phase12_tax.py`  
Result: `36 checks PASS` in `data/manifests/phase12_tax_verification.json`.

Exact verified values:

| Area | Verified values |
| --- | --- |
| Legacy cohort | record count `20815`; taxable `5028687503`; CGST `452626180`; SGST `452631272`; IGST `0`; total tax `905257452`; adjusted tax `905235780` |
| Processing fees | records `10003`; fees `14014837`; fee GST `2517776` |
| Invoice GST | eligible invoices `1229`; taxable `333935750`; GST `60112935` |
| Components | CGST `429368296`; SGST `429373134`; IGST `0`; total `858741430` |
| Settlements | `907` records; header GST `3133255`; header not double-counted with item GST |
| Refund adjustments | signed total `-21672`; unique allocation keys `24`; no positive signed adjustment |
| Credits | count `0`; total `0`; `tax_effect_inferred = false` |
| Periods | FY/Q4 April–March boundaries verified in IST |
| Statuses | exact reconciliation and data-quality status sets; `readiness_bps` integer |

SQL and API agreed exactly for each cohort. Unique allocation keys prove no duplicate multi-allocation reversals in the controlled data.

## Performance

Command: `backend\.venv\Scripts\python.exe -u scripts/measure_phase12_tax.py`  
Report: `data/manifests/phase12_tax_performance.json`.

Legacy p95 values were summary `5097.06 ms`, trends_month `5453.09 ms`, breakdown `5135.58 ms`, reconciliation `5403.16 ms`, filing_checklist `11573.57 ms`, explorer `5062.83 ms` and detail `2612.58 ms`. New SQL-backed p95 values were processing_fees `2912.93 ms`, invoice_gst `2156.32 ms`, gst_components `2176.46 ms`, gst_rates `2096.43 ms`, settlement_deductions `2113.39 ms`, refund_adjustments `2113.58 ms`, credit_adjustments `2066.28 ms`, reconciliation_v2 `2481.76 ms`, data_quality `2183.62 ms`, insights `2109.86 ms` and evidence_feed `2160.96 ms`. The local FastAPI baseline includes about `2s` of request overhead; legacy filing_checklist remains the documented bottleneck and is retained for backwards compatibility. See `docs/TAX_PERFORMANCE_REPORT.md`.

## Controlled browser verification

E2E covered:

- Synthetic partial, full, multiple, failed, settlement and invoice refunds.
- Signed tax adjustments with no duplicate multi-allocation reversals.
- Invoice GST source links, settlement deduction links and refund links.
- Report CSV and PDF downloads and accountant review note/reminder flow.
- Filtered SSE invalidation preserving FY/quarter URL state.
- Controlled 1x/2x/5x simulation, with the simulator stopped afterward.
- Browser console and failed network request checks.

`46` PNGs were captured in `storage/screenshots/phase12/`, including all `27` required names, at desktop `1440x900`, tablet `1024x768` and mobile `390x844`. Exports were saved under `storage/exports/phase12/`, for example `tax_period_summary_2026-11.pdf` and `tax_processing_fees_2026-11.csv`. Human visual review is still recommended; screenshot pixels were not read by this model.

## Service handoff

- Frontend port `3000`: running.
- Backend port `8010`: running.
- PostgreSQL port `5432`: reachable.
- Port `8000`: untouched.
- Simulator: stopped at handoff.

## Boundaries

No GST filing/submission, official e-invoice/e-waybill, legal or tax advice, credential exposure, production authentication, Gemini/RAG, public deployment or real gateway/bank operations occurred. Phase 13 was not started.
