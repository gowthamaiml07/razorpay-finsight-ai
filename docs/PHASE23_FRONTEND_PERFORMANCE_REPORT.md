# Phase 23 frontend performance report

This report records build and browser-audit timing only. It is not a Lighthouse, bundle-size or production load-test report.

## Build

```text
Next.js 16.4.6 (Turbopack)
Compiled successfully in 3.0s
TypeScript finished in 6.6s
Static generation completed 29/29 steps in 1395ms
40 route entries listed
```

Evidence: `storage/logs/phase23_frontend_build_final_after_eligibility_clean.log`.

A first final build attempt ran concurrently with backend Pytest and failed with a Node zone-allocation out-of-memory error. The serial rerun above completed successfully. This was local resource contention, not a TypeScript, lint or route-generation failure.

## Static verification

```text
npm run lint       passed
npm run typecheck  passed
npm test -- --run  32 files, 196 tests passed
npm run build      passed
```

Evidence:

- `storage/logs/phase23_frontend_lint_final_after_eligibility.log`
- `storage/logs/phase23_frontend_typecheck_final_after_eligibility.log`
- `storage/logs/phase23_frontend_unit_final_after_eligibility.log`
- `storage/logs/phase23_frontend_build_final_after_eligibility_clean.log`

## Browser audit timing

```text
Phase 23 UI audit: 4 passed (7.7m)
desktop route matrix: 3.4m
desktop login: 7.7s
mobile route matrix: 3.9m
mobile login: 9.4s
```

The matrix captures 210 final screenshots. Much of the duration is intentional page settling, exact-notice assertions and screenshot I/O, not application response time.

Evidence: `storage/logs/phase23_ui_audit_final.log`.

## Regression suite duration

The final full Playwright run completed 312 tests in `37.2m` with 258 passed, 52 skipped and 2 environment-level transient failures. Both transient cases passed on targeted retry. Details are in `docs/PHASE23_TEST_REPORT.md`.

## Observations

- The final build listed all expected existing route families plus the Phase 23 audit spec.
- No new frontend dependency was added for the design audit.
- The frontend production server was restarted against the final build and `/dashboard` returned HTTP `200`.
- No API latency benchmark was introduced in Phase 23; endpoint timing ownership remains with the existing Phase 07-22 performance reports.

## Boundaries

- No Lighthouse score is claimed.
- No first-load bundle budget was established in this phase.
- No multi-user or production network throttling test was performed.
- Local Windows resource pressure can make concurrent builds and full test runs unreliable; final verification should run resource-heavy commands serially.
