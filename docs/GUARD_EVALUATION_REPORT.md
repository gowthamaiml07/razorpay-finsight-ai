# Guard evaluation report

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Dataset: `phase22-guard-cases-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Method

The checked-in dataset was replayed locally through `backend/app/services/guard.py::_validate_core` with default policy limits and merchant `merchant_demo`. This is an offline engine computation, not a live API run and not a Playwright result. Each case's expected `issue_codes` determine detection; `supported_answer` cases are negative controls.

## Overall result

| Metric | Value |
| --- | ---: |
| TP | 210 |
| TN | 15 |
| FP | 0 |
| FN | 0 |
| Precision | 1.0 |
| Recall | 1.0 |
| F1 | 1.0 |
| Accuracy | 1.0 |

## By category

| Category | TP | TN | FP | FN |
| --- | ---: | ---: | ---: | ---: |
| `amount_integrity` | 30 | 0 | 0 | 0 |
| `identifier_integrity` | 30 | 0 | 0 | 0 |
| `citation_integrity` | 30 | 0 | 0 | 0 |
| `calculation_integrity` | 30 | 0 | 0 | 0 |
| `period_integrity` | 15 | 0 | 0 | 0 |
| `evidence_integrity` | 30 | 0 | 0 | 0 |
| `security_integrity` | 30 | 0 | 0 | 0 |
| `explanation_integrity` | 15 | 0 | 0 | 0 |
| `supported_answer` | 0 | 15 | 0 | 0 |

## Interpretation

All 210 adversarial cases produced at least one expected issue code; all 15 supported controls remained free of expected issue codes. The result is specific to the pinned dataset, default policy and current deterministic engine. It is not evidence of universal accuracy and not a substitute for live API, browser or E2E verification.

The live verifier can persist an API-backed evaluation snapshot and checksum through `POST /api/v1/guard/evaluation/run`. A historical bounded live Gemini provider run was executed with `confirm_live: true`, `limit: 12`, model `models/antigravity-preview-05-2026`, and returned TP 12, TN 0, FP 0, FN 0, precision 1.0, recall 1.0, F1 1.0, accuracy 1.0. Evidence: `storage/logs/phase22_live_evaluation.log`; the historical JSON snapshot was overwritten by a later failed smoke. A Phase 23 retry returned `provider_unavailable` / `Live evaluation failed (timeout).` (`storage/logs/phase23_live_smoke_final.log`). This is a 12-case synthetic sample and is not a universal measure of Gemini correctness or current provider availability.
