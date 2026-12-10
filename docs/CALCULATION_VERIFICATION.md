# Calculation verification

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Related immutable rules: `authoritative_calculation_primacy`, `no_double_counting`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Calculation trace input

`GuardCalculationTraceIn` accepts a `calculation_version`, up to 40 entries and optional `residual_paise`. Each entry has a label, integer `value_paise`, optional calculation description and up to 12 source references. The guard never recomputes authoritative financial totals from scratch; it verifies that a generated explanation's trace agrees with supplied evidence and the declared residual.

## Checks performed

1. **Presentation trace detection.** Traces with at least four entries and labels such as expected payout, actual payout, discrepancy, difference, variance, net total or total are treated as presentation breakdowns. Their residual is not required to equal the sum of all displayed rows, because presentation rows can repeat the same amount with opposite signs.
2. **Residual check.** For non-presentation traces, the sum of integer entry values must equal `residual_paise`. Any mismatch creates `invalid_calculation` with expected and actual integer paise.
3. **Source-reference check.** When an entry references evidence or a source reference, its integer value must match the authoritative amount for that item. A mismatch creates `invalid_calculation`.
4. **Duplicate deduction detection.** Negative entries are grouped by normalized label and shared source reference. Repeating the same deduction, or wording that explicitly says duplicated/double counted, creates `duplicate_deduction`.
5. **Signed adjustment check.** An adjustment entry with the opposite sign from the recorded authoritative adjustment creates `reversed_adjustment_sign`. A positive deduction phrasing also creates this conflict.
6. **Claim propagation.** `derived_calculation` and `document_statement` claims become `INVALID_CALCULATION` when calculation conflicts are present.

## Decision impact

`invalid_calculation`, `duplicate_deduction` and `reversed_adjustment_sign` are critical issue codes and force `BLOCK_INVALID_RESPONSE`. The repaired response replaces the unsafe explanation with a clarification that authoritative records were not changed.

## Boundaries

Calculation verification is a consistency check over supplied traces and evidence. It does not replace Phase 19 authoritative calculation tools, does not execute gateway or bank operations, and does not certify tax or accounting correctness. Presentation-trace detection is label-based and should be reviewed when an upstream generator changes its trace format.
