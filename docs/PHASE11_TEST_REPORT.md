# Phase 11 test report

Status: complete for the defined Phase 11 refund-management scope.

## Commands and final results

```text
backend\.venv\Scripts\python.exe -m pytest -q
131 passed, 1 non-fatal Starlette deprecation warning

npm --prefix frontend run lint
exit 0

npm --prefix frontend run typecheck
exit 0

npm --prefix frontend run test
10 files passed, 74 tests passed

npm --prefix frontend run build
Compiled successfully; /refunds, /refunds/new and /refunds/[refundId] routes present

backend\.venv\Scripts\python.exe -m alembic current (from backend/)
9c2b1a7e4f60 (head)

backend\.venv\Scripts\python.exe -m alembic check (from backend/)
No new upgrade operations detected

backend\.venv\Scripts\python.exe scripts/validate_dataset.py --run-key finsight-phase03-v1
validation_passed=true; 23 PASS checks

npx playwright test tests/e2e/phase11-refunds.spec.ts --config tests/playwright.config.ts
24 passed after fixes

npx playwright test --config tests/playwright.config.ts
117 passed, 9 skipped, 0 failed
```

## Controlled scenario evidence

A SQL-vs-API verification script executed 14 checks, all passing:

- A: partial refund reserved as `pending`, processed to `processed`, with `refund.created` and `refund.processed` events.
- B: over-refund rejected with HTTP `409`.
- C: full refund with an incorrect amount rejected.
- D: partial refund equal to the available balance rejected.
- E: identical sequential idempotent requests returned one refund ID and one SQL row.
- F: reused idempotency key with a different payload rejected.
- G: concurrent different-key over-refund produced one success, one conflict and no over-reservation.
- H: four concurrent identical-key requests produced one refund ID and one SQL row.
- SQL `captured - processed - pending` matched API availability exactly.
- Settlement deduction and invoice allocation views matched direct SQL joins.
- Worst API p95 was `551.53 ms`; SSE delivery latency was `2123.97 ms`.

## Issues found and fixed

- Filter E2E targeted the reason filter input instead of the analytics drill-down button; the test now fills `refund-reason-filter` and asserts the URL.
- The full-refund E2E could click a stale payment option before search results settled; it now selects the option containing the intended payment ID.
- Evidence E2E depended on a finite pool of payments with both invoice and settlement links; it now uses any eligible captured payment and verifies settlement/invoice evidence from an authoritative processed refund.
- The assistant context effect and full-amount auto-fill effect triggered React lint violations; both now derive values during render.
- The detail subview error state was not visible when a single subview failed; an explicit retryable error state was added.
- Concurrent merchant initialization caused unique-constraint `503` responses; `ensure_demo_merchant()` now recovers and reloads the existing merchant.
- Simulation refund creation lost the created refund reference and opened the circuit breaker with `NameError`; the operation now retains the service result and emits `refund.created` directly, with a regression test.
- Invoice refund impact could double-count when a transaction had multiple allocations; sequential allocation and a regression test were added.

## Browser, screenshots and simulation

27 PNGs were captured in `storage/screenshots/phase11` at desktop `1440x900`, tablet `1024x768` and mobile `390x844`, including workspace, filters, empty/error states, initiation, eligibility, all detail subviews, export state, assistant context and simulation state checks. Automated E2E checks confirmed no console errors, no failed network requests, preserved URL state after SSE invalidation and no horizontal overflow. After hosting, 20 local app/backend URLs were opened in Windows and all returned `200`; `/health` reported `1.0.0-phase11`. This model cannot read screenshot pixels; human visual review is still recommended.

Controlled 1x, 2x and 5x simulation runs completed and left the simulator stopped with circuit breaker `closed` and `last_error_message: null`.

## Boundaries

Gemini/RAG, production authentication, real Razorpay/gateway/bank operations and public deployment remain out of scope. Phase 12 was not started at Phase 11 sign-off; it was later approved and recorded in `docs/PHASE12_TEST_REPORT.md`.
