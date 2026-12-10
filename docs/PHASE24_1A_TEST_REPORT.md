# Phase 24.1A test report

The December 5 correction and verification are recorded in the [final sign-off](PHASE24_1A_FINAL_SIGNOFF.md). This report records the earlier baseline.

The existing Phase 24 baseline is preserved as historical evidence. Phase 24.1A verification uses disposable PostgreSQL and tests mutation-based browser scenarios on independent ports and storage.

- Frontend ESLint, TypeScript, production build, and 196 unit tests passed.
- The initial backend suite passed 300 tests. The later targeted suite passed 59 cases after corrections to the test records and upload isolation.
- The read-only financial validator passed all 23 checks.
- The first Assistant Playwright run passed 12 cases with two project-specific skips and no retries. It captured desktop and mobile. Its development table and storage fingerprints matched.
- The final 46-case backend selection passed. The last isolated browser rerun passed both cases without skips or retries, and the database and file fingerprints matched again.
- Across both browser runs Gemini returned live structured output on the persisted `gemini-3.1-flash-lite` model. The Guard rejected the full generated revenue answer with `validation_failed` on all four turns in each run. The browser tests assert context retention, the real calculation trace, streamed activity, and depth. They did not assert acceptance of the generated prose.

[Playwright JSON report](../storage/logs/phase24_isolated_367e72a8fed7/initial.json) · [Database and storage fingerprints](../storage/logs/phase24_isolated_367e72a8fed7/data-protection.json) · [Financial validator](../data/manifests/validation_report_phase24_1a.json)

[Final Playwright JSON](../storage/logs/phase24_isolated_0554560c506e/initial.json) · [Final fingerprints](../storage/logs/phase24_isolated_0554560c506e/data-protection.json)
