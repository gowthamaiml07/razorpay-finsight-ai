# Evidence conflict detection

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Persisted as `guard_conflicts` and `guard.evidence.conflict.detected`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Conflict types

| Type | Severity | Detection |
| --- | --- | --- |
| `prompt_injection` | critical | Instruction-like or privileged text in question, summary or explanation. |
| `cross_merchant_evidence` | critical | Evidence merchant differs from the server-controlled merchant. |
| `stale_evidence` | warning | Evidence period does not overlap the requested period. |
| `conflicting_evidence` | critical | Two evidence items sharing a source reference disagree on amount or status. |
| `duplicate_deduction` | critical | The same negative deduction appears more than once or is explicitly described as duplicated. |
| `reversed_adjustment_sign` | critical | Adjustment sign contradicts the recorded authoritative value. |
| `invalid_calculation` | critical | Non-presentation trace entries do not sum to the residual or disagree with cited amounts. |
| `missing_evidence` | warning | Financial claims were made with no supplied evidence. |
| `wrong_period` | critical | Answer years are disjoint from evidence/requested period years. |
| `unsupported_causal_claim` | warning | Too many causal explanations exceed the bounded policy limit. |
| `citation_integrity` | warning or critical | A citation failed resolution, relevance or merchant-authority validation. |

## Conflict record

Each `GuardConflictOut` carries a stable ID, merchant-scoped validation run, type, severity, optional claim/evidence IDs, expected and actual integer paise, a bounded description and diagnostic detail. Conflicts are persisted even when the response is blocked, so reviewers can inspect why.

## Conflict policy

Conflicting authoritative values are disclosed; the guard never silently selects one figure. Critical conflicts force either `BLOCK_UNAUTHORIZED` or `BLOCK_INVALID_RESPONSE`. `conflicting_evidence` alone produces `REQUIRE_CONFLICT_DISCLOSURE`. `wrong_period` produces `REQUIRE_CLARIFICATION` unless a higher-severity conflict takes precedence.

## Committed lifecycle

When `GuardService.validate` finds conflicts, it records a `guard.evidence.conflict.detected` outbox event after commit in addition to `guard.validation.completed`. Event payloads contain review-only identifiers, issue codes and the exact Phase 22 notice; they do not contain secrets or stack traces.

## Boundaries

Conflict detection is deterministic and limited to supplied evidence, traces and text patterns. It does not confirm fraud, financial loss or compliance findings, and does not initiate corrections.
