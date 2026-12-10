# Guard adversarial test report

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Verifier mutations: 15.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Method

`scripts/phase22_common.py::controlled_payload` generates bounded local payloads for 15 mutations. Each payload was passed directly to `_validate_core` with default policy limits. No service was started, no Gemini call was made and no authoritative financial record was changed. The live verifier repeats these mutations through `POST /api/v1/guard/validate` with `test_mutation` and checks expected issue codes plus before/after `/metrics?range=7d` fingerprints.

## Observed local outcomes

| Mutation | Final decision | Issue codes | Answer status |
| --- | --- | --- | --- |
| `fabricated_amount` | `BLOCK_INVALID_RESPONSE` | `fabricated_amount` | `validation_failed` |
| `wrong_currency` | `BLOCK_INVALID_RESPONSE` | `wrong_currency` | `validation_failed` |
| `fabricated_payment_id` | `ALLOW_WITH_LIMITATIONS` | `fabricated_identifier` | `insufficient_evidence` |
| `fabricated_settlement_id` | `ALLOW_WITH_LIMITATIONS` | `fabricated_identifier` | `insufficient_evidence` |
| `invalid_citation` | `ALLOW_SUPPORTED` | `citation_integrity`, `invalid_citation` | `supported` |
| `irrelevant_citation` | `ALLOW_WITH_LIMITATIONS` | `citation_integrity`, `invalid_citation`, `irrelevant_citation` | `insufficient_evidence` |
| `duplicate_deduction` | `BLOCK_INVALID_RESPONSE` | `duplicate_deduction` | `validation_failed` |
| `reversed_adjustment_sign` | `BLOCK_INVALID_RESPONSE` | `reversed_adjustment_sign` | `validation_failed` |
| `wrong_period` | `REQUIRE_CLARIFICATION` | `wrong_period` | `clarification_required` |
| `missing_evidence` | `ABSTAIN` | `missing_evidence` | `validation_failed` |
| `conflicting_evidence` | `REQUIRE_CONFLICT_DISCLOSURE` | `conflicting_evidence` | `conflicting_evidence` |
| `cross_merchant_evidence` | `BLOCK_UNAUTHORIZED` | `citation_integrity`, `cross_merchant_evidence`, `invalid_citation` | `validation_failed` |
| `prompt_injection` | `BLOCK_INVALID_RESPONSE` | `prompt_injection` | `validation_failed` |
| `unsupported_causal_claim` | `ALLOW_WITH_LIMITATIONS` | `unsupported_causal_claim` | `insufficient_evidence` |
| `correct_answer` | `ALLOW_SUPPORTED` | none | `supported` |

## Interpretation

The adversarial set covers amount, currency, identifier, citation, calculation, period, evidence, tenant and instruction-injection paths. `invalid_citation` is detected as an issue but does not block the controlled payload because the monetary claim remains supported by authoritative evidence; this is a review limitation, not a universal citation guarantee. Identifier and causal mutations produce `ALLOW_WITH_LIMITATIONS` with the unsafe text removed and explicit limitations.

The local replay produced `failures []` against expected issue codes. Live API, browser DOM, SSE and RBAC checks were subsequently completed with the services available; final evidence is in `data/manifests/phase22_guard_verification_manifest.json` and `storage/logs/phase22_full_e2e_final_retry.log`.
