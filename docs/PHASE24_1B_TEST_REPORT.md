# Phase 24.1B test report

Verification is running. Results will include backend and frontend regressions, financial integrity and the isolated Playwright matrix. Phase 24.1A evidence is linked from its own sign-off.


## Verified baseline and first isolated run

- Frontend TypeScript, ESLint, 198 unit tests and production build passed.
- All 23 read-only financial integrity checks passed. [Manifest](../data/manifests/validation_report_phase24_1b.json)
- The first full backend suite containing the new schema tests passed 357 tests. A later full run passed the new trend regression and hit a pre-existing report publication timing assertion, which is being rerun.
- The first isolated browser run passed mobile and failed desktop. Desktop reproduced a Decimal persistence error in trend evidence, corrected by persisting the validated integer from its fact, and then encountered a local connection reset on retry. The clone's development fingerprints matched.

A report dispatcher timing assertion passed on rerun. The suite completed with 359 passing tests after the response composition, exact money and unknown inline reference regressions were included. Existing Starlette and duplicate OpenAPI operation warnings were recorded.

## Desktop and mobile composition matrix

The final general matrix passed desktop and mobile, with seven checked viewport sizes, a streamed metric, independent monthly and trend SQL checks, matching values at all four depths, preserved saved snapshots, and transaction citation navigation. It produced 19 responses with these origins: deterministic=5, gemini_generated=13, gemini_repaired=1. The dedicated document test exposed unsupported amounts, and the Guard abstained. This was tracked separately from the successful general matrix.

[Browser evidence](../storage/logs/phase24_isolated_7d2cb0b024bd/initial.log) · [Development data protection](../storage/logs/phase24_isolated_7d2cb0b024bd/data-protection.json)
