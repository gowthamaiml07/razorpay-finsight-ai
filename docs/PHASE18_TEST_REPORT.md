# Phase 18 test report

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Status: `COMPLETE — VERIFIED`.

Final verdict: `PHASE 18 COMPLETE — READY FOR PHASE 19 (requires explicit approval)`.

## Executed evidence

| Area | Actual result |
| --- | --- |
| Backend health | `status=ok`, `version=1.0.0-phase18`. |
| Migration | `alembic current` from `backend/`: `c18d1e2f3a4b (head)`. |
| Backend Pytest | `247 passed`, `0 failed`, `2 warnings`. |
| Backend compile check | `python -m compileall -q app` passed. |
| Frontend unit tests | `22 test files`, `151 tests passed`. |
| Frontend lint | Passed with zero errors and zero warnings after moving the extraction normalization into `useMemo`. |
| Production build | Passed; routes include `/documents` and `/documents/[documentId]`. |
| Frontend TypeScript | `tsc --noEmit` passed after the production build. |
| Financial validator | `validation_passed=true`; all 23 checks passed, including `documents:checksums` and `isolation:merchant_fk`. |
| Phase 18 verifier | `PHASE 18 VERIFICATION: PASS`, `checks=124 failures=0 notice_failures=0 financial_urls=26`; manifest `data/manifests/phase18_documents_verification.json`. |
| Phase 18 performance | `PHASE 18 PERFORMANCE: PASS`, `api_samples=10 detail_samples=7 exports=3 simulator_stopped=True`; manifest `data/manifests/phase18_documents_performance.json`. |
| Targeted Playwright | `5 passed`, `3 skipped`, `0 failed`; diagnostics for every executed Phase 18 test were `consoleErrors=0`, `pageErrors=0`, `failedRequests=0`. |
| Full Playwright | `258 tests`, `216 passed`, `42 skipped`, `0 failed` (`23.3m`). Skips are structural project/desktop-only gates. |
| Phase 18 screenshots | 23 PNG files in `storage/screenshots/phase18/`, including desktop `1440x900`, mobile `390x844` and tablet `1024x768`. Automated no-horizontal-overflow checks passed. |
| Simulation control | Controlled `1x`, `2x`, `5x` runs reported `running`; final state reported `stopped`. |
| Service handoff | Frontend `http://localhost:3000/documents?view=library` and backend `http://localhost:8010/health` returned `200`. Port `8000` was not touched. |

The exact notice verified on document surfaces is:

```text
Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.
```

## Browser and SSE verification

- Desktop workspace verified authoritative views, exports and SSE view-preserving invalidation.
- Detail page verified direct URL load, all eight tabs, evidence, assistant context, review write and detail `?tab=` preservation after SSE invalidation.
- Viewer role verified read-only access with no sample-generation control.
- Responsive screenshots and no-horizontal-overflow checks passed at desktop, mobile and tablet widths.
- The shared event stream remained the only browser SSE connection; document events invalidate React Query state without losing URL filters, page or tab.
- No console errors, page errors or unexpected failed network requests were observed in executed Phase 18 browser tests.

## Ingestion and evidence verification

- Settlement PDF text path, scanned settlement PDF through `rapidocr-onnxruntime`, GST CSV, payout XLSX, TXT/MD and synthetic templates were exercised.
- Extracted values are normalized to integer paise; no floating-point money arithmetic was introduced.
- Read-only financial matching prefers exact identifiers and cannot mutate transactions, settlements, invoices, refunds, tax records or reports.
- Directive-like untrusted document text becomes a validation finding and cannot change configuration, authorization, merchant context, external requests or financial records.
- Evidence chunks are capped at 900 characters; citations carry source/page/block/table/row/column/excerpt/checksum context.

## OCR compatibility and limitations

- Real local `rapidocr-onnxruntime` ONNX models performed the scanned-document OCR path.
- Windows Application Control policy blocked the Shapely DLL, so a minimal in-process `Polygon` geometry shim is used before import.
- The shim replaces only the geometry helper required during RapidOCR import; it does not implement OCR, download models, transmit document bytes, execute extracted text, alter recognition results, weaken validation or change authorization.
- Low-confidence, empty or unreadable OCR output produces a finding rather than an invented value. OCR output is not more authoritative than a clear PDF text layer.

## Commands executed

Run from the repository root unless a line states otherwise.

```powershell
# Connectivity and migration
& .\backend\.venv\Scripts\python.exe scripts\check_backend.py
# from backend/:
Remove-Item Env:FINSIGHT_MIGRATION_DATABASE_URL -ErrorAction SilentlyContinue
& .\.venv\Scripts\python.exe -m alembic current

# Backend suite
& .\backend\.venv\Scripts\python.exe -m pytest -q --tb=short

# Frontend suite and quality gates
npm test
npm run lint
npm run typecheck
npm run build

# Financial validator and Phase 18 scripts
& .\backend\.venv\Scripts\python.exe scripts\validate_dataset.py
& .\backend\.venv\Scripts\python.exe scripts\verify_phase18_documents.py
& .\backend\.venv\Scripts\python.exe scripts\measure_phase18_documents.py

# Targeted and full Playwright E2E
npm run test:e2e -- tests/e2e/phase18-documents.spec.ts
npm run test:e2e
```

## Known non-blockers

- A duplicate `list_documents_api_v1_documents_get` operation ID warning remains in `backend/app/api/v1/financial.py`; it is non-blocking and preserved from earlier phases.
- Phase 14.5 special performance optimization remains `UNVERIFIED` as a separate legacy follow-up and is not a Phase 18 requirement or blocker.
- Human visual review of captured screenshots is still recommended; this report records automated Playwright dimensions, overflow and diagnostics evidence only.
