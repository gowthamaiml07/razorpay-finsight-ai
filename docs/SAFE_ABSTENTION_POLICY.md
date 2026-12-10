# Safe abstention policy

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Decision literals: `ABSTAIN`, `BLOCK_UNAUTHORIZED`, `BLOCK_INVALID_RESPONSE`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## When the guard abstains

`ABSTAIN` is selected when unsupported financial claims remain and `evidence_coverage_bps` is below the policy's `min_evidence_coverage_bps`. No authoritative record is changed, and no generated answer is marked verified. The repaired summary becomes: "I cannot verify the financial figures from the supplied evidence, so I am abstaining from a generated answer."

## Blocking decisions

- `BLOCK_UNAUTHORIZED` is used for cross-merchant evidence or prompt-injection-backed unauthorized contexts.
- `BLOCK_INVALID_RESPONSE` is used for wrong currency, fabricated amount, duplicate deduction, reversed adjustment sign, invalid calculation or prompt-injection issue codes.
- `REQUIRE_CLARIFICATION` asks the reviewer to confirm the period or record.
- `REQUIRE_CONFLICT_DISCLOSURE` asks the reviewer to inspect conflicting authoritative evidence before relying on the explanation.
- `ALLOW_WITH_LIMITATIONS` keeps a repaired response but lists every limitation.

## Answer status mapping

Blocking decisions map to `validation_failed`; clarification maps to `clarification_required`; conflicts map to `conflicting_evidence`; unsupported or missing evidence maps to `insufficient_evidence`; otherwise `supported`.

## Review-only guarantee

The guard never produces a fake verified answer. A trust panel on assistant messages shows the decision, coverage, amounts checked, citations checked, removed claims, limitations and critical failure state. Older assistant responses without `validation.guard` display `Not evaluated by current guard policy`.

## Boundaries

Abstention is conservative but not universal. Some unsupported claims can remain when coverage stays above the configured threshold; those cases are retained only with `ALLOW_WITH_LIMITATIONS`, explicit removed-claim text and the exact Phase 22 notice. Browser verification of that panel remains pending.
