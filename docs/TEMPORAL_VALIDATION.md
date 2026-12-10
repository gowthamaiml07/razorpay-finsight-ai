# Temporal validation

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Configured `max_stale_evidence_days` default: 30; current stale classification uses explicit period overlap.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Requested period

`GuardValidationIn.period` accepts `start` and `end` values parsed as ISO dates. Invalid or absent values are treated as no bound rather than causing a crash. UTC is used for storage; the frontend displays dates in Asia/Kolkata by default.

Financial periods in generated text are recognized deterministically, including `FY 2024-25`, quarters such as `Q1 FY 2026`, month/year values and `YYYY-MM` ranges.

## Evidence freshness

Each evidence item may carry `period_start`, `period_end` and `as_of`. Evidence is stale when its start is after the requested end or its end is before the requested start. Stale evidence:

- produces a `stale_evidence` conflict;
- marks citations as `STALE_EVIDENCE`;
- adds a limitation stating that some evidence falls outside the requested period;
- cannot be treated as current authoritative support.

The editable `max_stale_evidence_days` limit is bounded to 1–365 days with a default of 30 and is displayed as a policy bound. The current engine does not apply that day count directly; stale classification uses the explicit period overlap described above.

## Claim period checks

`date` and `financial_period` claims are checked with `_period_matches_claim`. A year referenced in a claim must be no earlier than one year before the requested start year and no later than one year after the requested end year. When no explicit year is present, the claim text must contain a supplied evidence period. Otherwise it becomes `STALE_EVIDENCE` with reason `wrong_period`.

`_find_conflicts` also compares years found in the answer with years found in evidence and the requested period. Disjoint year sets create a critical `wrong_period` conflict and a `REQUIRE_CLARIFICATION` decision unless a higher-severity conflict applies.

## Boundaries

Temporal validation does not infer missing dates, adjust for holidays, or compute fiscal-year boundaries beyond the recognized textual patterns. A missing period is reported as a limitation, not silently assumed.
