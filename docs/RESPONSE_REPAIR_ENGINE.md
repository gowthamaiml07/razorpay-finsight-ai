# Response repair engine

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Output field: `repaired_response`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Repair steps

1. Collect unsupported claim texts from statuses in the unsupported set.
2. Replace exact occurrences in `answer_summary` and `detailed_explanation` with `[unsupported financial claim removed]`.
3. If the decision requires clarification, conflict disclosure or a block, replace the summary with a deterministic clarification sentence.
4. Prepend that clarification to the explanation while preserving the bounded length.
5. Always include the exact Phase 22 notice in the repaired response object.

No generative model is called during repair. The engine only removes or replaces unsafe text; it never invents a new financial figure.

## Clarification strings

- `ABSTAIN`: the figures could not be verified from supplied evidence.
- `REQUIRE_CLARIFICATION`: confirm the financial period or record.
- `REQUIRE_CONFLICT_DISCLOSURE`: authoritative evidence conflicts and must be reviewed.
- `BLOCK*`: the response contained untrusted or invalid financial content and authoritative records were not changed.

## Persistence and UI

`GuardValidationRun.repaired_response` stores the repaired summary, explanation and notice. Validation detail exposes it in the `Repaired response` tab with `phase22-repaired-response`. `GuardValidationOutput` also returns the repaired object to API callers.

## Boundaries

Repair is exact-text based. Paraphrases of an unsupported claim can remain if they were not extracted as claims, which is why the guard makes no universal prevention claim. Repaired text is review-only and is never written back to the original assistant message or financial record.
