# Claim validation engine

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Engine: `backend/app/services/guard.py`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Deterministic stages

`_validate_core` executes the same stages for every merchant-scoped validation and every deterministic evaluation case:

1. Resolve active policy limits from `GuardPolicy` with safe defaults.
2. Parse requested period bounds with `date.fromisoformat` and treat invalid values as absent.
3. Prepare evidence into text, token and integer-paise forms; flag foreign merchant evidence as unauthorized.
4. Extract bounded claims from structured findings, monetary values, chart values and natural-language sentences.
5. Check citations for resolution, authority, trust, period and relevance.
6. Detect conflicts across evidence, traces and instruction-like text.
7. Validate each claim by type against authoritative evidence and conflict codes.
8. Compute coverage, limitations, issue codes, decision, answer status and repaired response.
9. Return metrics including `claims_by_status`, `amounts_checked`, `citations_checked`, `unsupported_claims_removed`, `conflicts_detected` and `critical_failure`.

## Status assignment

A claim starts as `SUPPORTED` and is downgraded:

- Monetary claims compare integer paise with evidence candidates; mismatch yields `CONTRADICTED` with `fabricated_amount`; missing candidates yield `INSUFFICIENT_EVIDENCE`; non-INR yields `CONTRADICTED` with `wrong_currency`.
- Identifiers must appear in authorized evidence text or supplied context; otherwise `UNSUPPORTED` with `fabricated_identifier`.
- Counts, percentages, statuses, comparisons and derived calculations require matching evidence fields or signals.
- Period/date claims outside the requested window yield `STALE_EVIDENCE` with `wrong_period`.
- Calculation conflicts yield `INVALID_CALCULATION`; citation failures yield `INVALID_CITATION`; cross-merchant evidence yields `UNAUTHORIZED_EVIDENCE`.
- Instruction-like text yields `UNSUPPORTED` with `prompt_injection` and a critical conflict.

Unsupported statuses are `UNSUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `STALE_EVIDENCE`, `INVALID_CITATION`, `INVALID_CALCULATION` and `UNAUTHORIZED_EVIDENCE`. These claims are removed from the repaired response.

## Decision order

Evaluation is ordered from most severe to least severe: unauthorized evidence, invalid-response conflicts, conflicting evidence, wrong period, low-coverage abstention, limitations/unsupported claims, then fully supported. This ordering is deterministic and does not depend on model output.

## Evidence authority

Only evidence supplied with the response can support a claim. `verification_status` values of `unverified`, `rejected` or `review`, plus `untrusted: true`, downgrade citations to insufficient evidence. Foreign merchant evidence is always critical. Conflicting authoritative values are disclosed rather than silently resolved.

## Scope limits

The engine is lexical and structural; it does not perform embeddings, semantic retrieval or independent external research. It cannot detect every plausible falsehood, and a `SUPPORTED` result means only that supplied evidence matched the claim under the current policy. Browser verification and full E2E remain pending.
