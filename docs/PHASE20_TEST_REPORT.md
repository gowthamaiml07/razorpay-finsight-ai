# Phase 20 test report

> Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Final verdict: `PHASE 20 COMPLETE — READY FOR PHASE 21.`

Application version: `1.0.0-phase20`. Migration: `e20a1b2c3d4e` (down revision `d19a1b2c3d4e`).

## Executed evidence

| Area | Actual result |
| --- | --- |
| Backend health | `status=ok`, `version=1.0.0-phase20`. |
| Migration | `alembic current` from `backend/`: `e20a1b2c3d4e (head)`. |
| Dependency consistency | `pip check` reported `No broken requirements found.` |
| Backend Pytest | `268 passed, 2 warnings in 48.36s` after final backend changes. |
| Known warnings | Starlette `anyio.abc.BlockingPortal` deprecation; duplicate operation ID `list_documents_api_v1_documents_get` from existing Phase 18 code. |
| Frontend unit tests | `27 files`, `170 tests` passed. |
| Frontend lint | Passed with zero errors and zero warnings. |
| Frontend TypeScript | Passed after nullable answer fix in `frontend/components/knowledge/knowledge-panels.tsx`. |
| Frontend production build | Passed; `/knowledge` included in the route table. |
| Financial validator | `validation_passed=true`; report `data/manifests/validation_report_phase20.json`; checksum `c29a61d673423a892aca89ec645b4a3c54ec6d2fc6d1016673405e832fe3e4db`. |
| Phase 20 live verifier | `PHASE 20 LIVE VERIFICATION PASS`, 11 checks; manifest `data/manifests/phase20_rag_verification.json`. |
| Phase 20 performance | `PHASE 20 PERFORMANCE PASS`, 16 measurements; manifest `data/manifests/phase20_rag_performance.json`. |
| Targeted Phase 20 Playwright | 12 tests: 10 passed, 2 skipped. |
| Full Playwright with `--retries=2` | 280 tests: 232 passed, 46 skipped, 2 flaky, 0 failed. |
| Screenshots | 10 PNG files under `storage/screenshots/phase20/` at desktop `1440x900`, mobile `390x844` and tablet `1024x768`. |
| Browser diagnostics | Final targeted Phase 20 run asserted zero console errors, page errors and failed requests. |
| Simulation control | Controlled `1x`, `2x` and `5x` runs exercised by legacy E2E; all merchants reported `stopped` at handoff. |
| Service handoff | Frontend port `3000`, backend port `8010`; required app/backend URLs opened in Windows. |

## Full E2E flake record

Two no-retry full Playwright runs were also executed. Each completed with `233 passed`, `46 skipped` and `1 failed`, in different legacy tests:

1. `tests/e2e/phase11-refunds.spec.ts:166` mobile refund filter/sort test timed out waiting for a stable sort button. Isolated rerun: `2 passed`.
2. `tests/e2e/phase19-gemini.spec.ts:127` desktop Gemini generation test timed out waiting on `/api/v1/ai/generate`. Isolated rerun: `1 passed`, `1 skipped`.

The final full suite was rerun with `--retries=2` and reported `0 failed`. Two Phase 05 SSE synchronization cases were marked flaky after retry: desktop refetch-count timing and mobile transient `500` from `/api/v1/transactions/explorer` under load. They passed on retry. These are recorded as transient legacy flakes, not Phase 20 failures, and are not represented as an error-free run.

## Exact notice verified

```text
Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.
```

## Browser verification

- `/knowledge` view state persisted through direct URL, refresh and committed-outbox SSE invalidation.
- Retrieval playground returned exact evidence for a seeded settlement ref and generated a grounded answer with valid citation.
- Answers panel tolerated retrieval-only requests whose answer lookup returns `available=false`.
- Viewer role read and retrieved evidence but was denied indexing, evaluation and diagnostics.
- Unauthenticated, CSRF, hostile-origin and forged-merchant controls behaved as authorized.
- Desktop, mobile and tablet layouts stayed within viewport bounds.
- Screenshot pixel inspection is unreliable in this environment; verification relied on DOM assertions and bounded-layout checks.

## Final fixes captured

- Normalized nullable RAG answers with `answer.data ?? undefined` to satisfy strict TypeScript.
- `/rag/requests/{request_id}/answer` returns an explicit wrapper instead of a browser console `404` for retrieval-only requests.
- Retrieval `source_type` defaults prevent settlement/reconciliation/document intents from hitting the wrong source family.
- Seeded settlement sources are prioritized during chunking/indexing so evaluation refs remain deterministic.
- Indexing verification waits up to 240 seconds because embedding jobs may queue behind provider retries.

## Known boundaries

- PostgreSQL has no `vector` extension; Phase 20 reports `python_cosine_fallback`, not pgvector/HNSW/IVFFlat.
- Live Gemini embedding/generation can transiently return `429` or timeout; final verifier and performance run passed after bounded retries.
- Phase 14.5 special performance optimization remains `UNVERIFIED` as an unrelated legacy follow-up.
- No official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment are implemented.
