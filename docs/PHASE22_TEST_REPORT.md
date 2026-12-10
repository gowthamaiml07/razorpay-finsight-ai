# Phase 22 test report

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Guard version: `phase22-guard-v1`. Dataset: `phase22-guard-cases-v1`, 225 cases, checksum `c561e18283c706b1d605c7a318854bb2bd80643ebc82539733d5fd8fca185401`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Executed checks

```text
from backend/: python -m alembic current
a22b1c2d3e4f (head)

Backend health: status=ok, version=1.0.0-phase22
Backend Pytest: 283 passed
Financial validator: validation_passed=true

from frontend/: npm run lint
passed with zero errors and zero warnings

from frontend/: npm run typecheck
passed

from frontend/: npm test -- --run
32 test files, 196 tests passed

from frontend/: npm run build
passed; /guard and /guard/[validationId] present in route output
```

The final frontend lint, typecheck, unit and production-build runs were executed after the Phase 22 detail notice fix and the Phase 21 E2E version expectation update. The production frontend process was restarted against the final build and returned HTTP 200 for `/guard?view=overview`.

## Verifier and dataset

`scripts/verify_phase22_guard.py --alembic-report "C:\Users\gowth\AppData\Local\Temp\opencode\phase22_alembic_report.json" --skip-browser` completed the API, migration, dataset, policy, evaluation, controlled-validation, event, security and financial-integrity checks. The standalone verifier ran with `--skip-browser` because browser tooling is outside its Python environment; browser, DOM, SSE, role and responsive checks were completed separately by Playwright.

- Dataset: 225 cases, checksum `c561e18283c706b1d605c7a318854bb2bd80643ebc82539733d5fd8fca185401`.
- Deterministic evaluation: TP 210, TN 15, FP 0, FN 0, precision 1.0, recall 1.0, F1 1.0, accuracy 1.0.
- Bounded live Gemini provider evaluation: historical run `b2c90356-4651-4952-9c55-1ffb6c2e91e1`, model `models/antigravity-preview-05-2026`, 12 cases, TP 12, TN 0, FP 0, FN 0, precision 1.0, recall 1.0, F1 1.0, accuracy 1.0. Evidence: `storage/logs/phase22_live_evaluation.log`; the historical JSON snapshot was overwritten by a later failed smoke.
- Controlled validations: 15 deterministic scenarios covering fabricated amounts/currency/identifiers, citation and calculation faults, wrong period, missing/conflicting/cross-merchant evidence, prompt injection, unsupported causal claims, duplicate deductions, reversed adjustment signs and a supported control.
- Committed-outbox events observed: `guard.validation.completed`, `guard.evidence.conflict.detected`, `guard.evaluation.completed`, `guard.policy.updated`.
- Authoritative financial fingerprint was unchanged by guard validation and evaluation.
- Simulator state was `stopped` before and after verification.

Evidence: `data/manifests/phase22_guard_verification_manifest.json`.

## Playwright verification

Targeted reruns after final fixes:

- Phase 21 authoritative assistant endpoints: 2 passed on desktop/mobile after updating the version expectation to `1.0.0-phase22`.
- Phase 12 tax workspace console-check retry: 2 passed on desktop/mobile after one earlier full-run transient 500 console error; final full retry was clean.
- Phase 22 validation detail: 2 passed on desktop/mobile after adding `phase22-guard-detail-notice`.
- Phase 22 guard suite after the live provider model normalization fix: 12 passed, 4 skipped; log `storage/logs/phase22_guard_e2e_final_after_fix.log`.

Final full run:

```text
npx playwright test --config tests/playwright.config.ts --reporter=list
256 passed, 52 skipped, 0 failed in 27.3m
```

The full suite covered the exact Phase 22 notice, guard view tabs, all validation flows, controlled SSE invalidation preserving filters/page, validation detail evidence views, assistant trust panel, permissions, CSRF/origin/tenant controls and responsive desktop/mobile/tablet layouts. Final browser console and failed-network checks had no failures in the passing run.

Logs: `storage/logs/phase22_full_e2e_final.log` (first run with one transient legacy Phase 12 console failure), `storage/logs/phase12_tax_targeted_rerun.log`, `storage/logs/phase22_full_e2e_final_retry.log` (clean final run).

Screenshots: 14 PNG files under `storage/screenshots/phase22/`, including desktop overview/validations/claims/citations/conflicts/evaluation/policies/diagnostics, mobile overview/detail, tablet detail, controlled validations, SSE filters and assistant trust panel.

## Performance

`python scripts/measure_phase22_guard.py` completed 9 bounded GET-only measurements, 3 iterations each, all status 200. Backend GET p50 values were approximately 2.06–2.09 s; frontend `/guard` p50 was 31.17 ms and `/assistant` p50 was 27.29 ms. No POST, PATCH, simulator control or authoritative financial mutation was performed. Simulator lifecycle at measurement time was `stopped`.

Evidence: `data/manifests/phase22_guard_performance_manifest.json`, `storage/logs/phase22_guard_performance.log`.

## Boundaries

- The perfect deterministic evaluation score is specific to the pinned synthetic dataset and default policy; it is not a universal hallucination-prevention guarantee.
- The live Gemini result is a bounded historical 12-case synthetic sample and does not prove provider accuracy or hallucination prevention beyond that run.
- A Phase 23 bounded retry returned `provider_unavailable` / `Live evaluation failed (timeout).`; see `storage/logs/phase23_live_smoke_final.log` and `storage/reports/phase23_live_smoke.json`.
- Screenshot pixel inspection is unreliable in this environment; DOM assertions and bounded-layout checks were used.
- Swagger `/docs` CSP warnings are non-blocking.
- Phase 14.5 remains `UNVERIFIED` as a separate legacy follow-up.
- Official filings, real gateway/bank operations, production authentication hardening, credential exposure and public deployment are not implemented.
