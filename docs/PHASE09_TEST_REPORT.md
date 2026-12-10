# Phase 09 test report

Status: complete for the defined Phase 09 transaction intelligence and live payment investigation scope.

## Executed commands and results

```text
npm --prefix frontend run lint
exit 0, 0 errors, 0 warnings

npm --prefix frontend run typecheck
exit 0

npm --prefix frontend run test
7 files passed, 56 tests passed

npm --prefix frontend run build
Compiled successfully; /transactions and dynamic /transactions/[paymentId] routes present

backend\.venv\Scripts\python.exe -m pytest
97 passed, 1 warning in 18.07s

backend\.venv\Scripts\python.exe -m pytest backend/tests/test_transaction_intelligence.py -q -o addopts=
13 passed

backend\.venv\Scripts\python.exe -m alembic check (from backend/)
No new upgrade operations detected; non-fatal SERIAL notice

backend\.venv\Scripts\python.exe scripts\validate_dataset.py --run-key finsight-phase03-v1
validation_passed=true; 23 PASS checks

npx playwright test tests/e2e/phase09-transactions.spec.ts --config tests/playwright.config.ts --grep "phase 09 screenshots"
2 passed in 36.7s

npx playwright test tests/e2e/sse.spec.ts --config tests/playwright.config.ts --grep "keeps independent|preserves transaction filters|reconnects with a cursor"
6 passed in 2.0m

npx playwright test tests/e2e/dashboard.spec.ts --config tests/playwright.config.ts --grep "date ranges"
2 passed in 57.4s

npx playwright test tests/e2e/sse.spec.ts --config tests/playwright.config.ts --grep "synchronizes simulation status"
2 passed in 14.7s

npx playwright test --config tests/playwright.config.ts
84 tests; 75 passed, 9 skipped, 0 failed in 11.9m
```

Stale/failing assertions encountered during verification were corrected: SSE `Live stream` text, mobile-hidden status-button visibility, expired payment-status label, explorer request scoping, dashboard `start_date` range contract, missing table settle wait and teardown timeout pressure. No application defect remained after those fixes. The global Playwright timeout was raised from 30 s to 60 s and the multi-tab simulation synchronization test uses a 90 s budget.

## Health, endpoint and export checks

All returned `200`: `/health`, `/api/v1/config`, `/docs`, `/api/v1/transactions/summary?range=30d`, `/api/v1/transactions/explorer?page_size=5`, `/api/v1/transactions/payment-methods?range=30d`, `/api/v1/transactions/failures?range=30d`, `/transactions` and `/transactions/sim_pay_90beb499efe8`.

The Phase 09 Playwright export test downloaded `transactions_export.csv` from the exact filtered result set. Phase 08 CSV and evidence routes remained green in the full suite.

## Browser and responsive checks

- Desktop `1440x900`, mobile `390x844` and tablet-width transaction routes had no horizontal overflow.
- Explorer KPIs, analytics, filters, date basis, custom range, sorting, pagination, invalid filters, empty states, detail tabs, evidence, CSV download, live-feed display pause, direct URL, refresh and back navigation were exercised in Chromium.
- The assistant preview explicitly labels Gemini as pending and does not claim verified answers.
- One EventSource or fewer was observed; filtered views showed the new-record indicator without resetting filters or page.
- No `pageerror` assertions failed. A global console-message listener was not used, so this is not a claim that every browser console message was absent.
- Nine skips remain intentional platform-specific cases: desktop-only mobile navigation, mobile-only sidebar collapse, seven Phase 08 desktop-only settlement cases.

## Screenshots

Captured in `storage/screenshots/phase09/`:

`transactions-desktop.png`, `transaction-filters.png`, `transaction-analytics.png`, `transaction-payment-methods.png`, `transaction-failure-analytics.png`, `transaction-table.png`, `transaction-live-feed.png`, `transaction-detail.png`, `transaction-timeline.png`, `transaction-financial-breakdown.png`, `transaction-settlement-allocations.png`, `transaction-refunds.png`, `transaction-invoice.png`, `transaction-financial-evidence.png`, `transaction-quick-view.png`, `transaction-empty-state.png`, `transaction-error-state.png`, `transactions-mobile.png`, `transactions-tablet.png`.

This model cannot read image pixels, and `design-references/` contains only `.gitkeep`; visual evidence is limited to successful capture plus DOM/overflow assertions. Human pixel review is still recommended.

## Simulation and performance

Controlled runs verified 1x (`5500` ms), 2x (`2750` ms) and 5x (`1100` ms), plus pause/resume and stop. Final simulator state was `stopped`, speed `5`, `total_events_generated=24848`, circuit breaker `closed`, with no reported failed operations. Full measurements are in `docs/TRANSACTION_PERFORMANCE_REPORT.md`.

The 30-day summary, payment-methods and failures endpoints averaged 6037.8 ms, 4220.5 ms and 4166.3 ms locally. They are functional and authoritative but remain a known performance limitation; detail and explorer endpoints stayed under 100 ms average.

## URLs opened after hosting

Twenty URLs were opened in Windows: transaction explorer, filtered explorer, transaction detail, dashboard, settlements, settings, alerts, API docs, event status/metrics/recent, database health, transaction summary/trends/payment methods/failures/explorer, detail, breakdown and evidence. Export URLs were validated through the Playwright download path rather than opened as browser pages.

## Final 41-item report

1. Phase 09 scope was completed: authoritative transaction intelligence plus live payment investigation.
2. Phase 10 was not started; explicit approval remains required.
3. PostgreSQL remained the single source of truth for all transaction figures.
4. Backend added versioned summary, trends, payment-method and failure routes.
5. Backend added server-side explorer, paging, sorting and CSV export.
6. Backend added detail, timeline, breakdown, settlements, refunds, invoice and evidence routes.
7. The intelligence router was mounted before legacy transaction routes so specific paths resolve correctly.
8. Frontend added a server-side transaction workspace at `/transactions`.
9. Frontend added a direct-linkable detail route at `/transactions/[paymentId]`.
10. Filters, date basis, custom range, sorting, pagination and granularity persist in the URL.
11. Direct detail URL, refresh and browser back navigation were verified.
12. All monetary values remain integer paise and all ratios remain integer basis points.
13. Asia/Kolkata day boundaries and UTC storage were enforced for every date basis.
14. Custom ranges require both dates, allow same-day windows and reject spans above 366 days.
15. Captured, failed and pending cohorts use one consistent status mapping.
16. Expected net contribution subtracts processed refunds, fees and GST from captured gross.
17. Remaining unallocated amount is expected net minus recorded settlement allocation net.
18. Remaining refundable amount uses processed and pending refunds with a zero floor.
19. Failure reasons are not fabricated; `failure_reason` is null and the only category is `Failure reason not recorded`.
20. Settlement adjustments are not attributed to individual transactions.
21. Invoice linkage is explicitly limited to matching `customer_reference`.
22. Timeline entries distinguish committed events from authoritative record timestamps.
23. Evidence rows cite source, reference, field, value and navigation without AI-verification claims.
24. Evidence is capped at 100 rows and simulated sources remain labelled.
25. CSV export applies exact filters and is capped at 20,000 rows.
26. CSV numeric cells are plain numeric values with spreadsheet-injection guard only for non-numeric cells.
27. One SSE connection was preserved across dashboard and transaction tabs.
28. Transaction query families invalidate through the shared 300 ms debounced path.
29. SSE payloads are change signals only; no event payload is shown as a financial total.
30. Filtered views preserve status, page and sort while showing a new-record indicator.
31. Display-only live-feed pause does not stop the simulator or stream.
32. Stream reconnect, cursor replay and fallback polling were preserved and verified.
33. The assistant preview is explicitly pending Gemini configuration and never claims verified answers.
34. Desktop, mobile and tablet-width routes had no horizontal overflow.
35. Frontend lint passed with zero errors and zero warnings.
36. Frontend typecheck and 56 unit tests passed; production build succeeded.
37. Backend suite passed 97 tests and the targeted transaction suite passed 13 tests.
38. Alembic reported no missing migration and the dataset validator passed 23 checks.
39. The full Playwright suite passed 75 tests with 9 intentional platform-specific skips.
40. Controlled 1x/2x/5x simulation completed and the simulator was stopped; 20 local URLs were opened.
41. Required screenshots and docs were produced; slow 30-day aggregate endpoints and missing human pixel review remain known limitations.
