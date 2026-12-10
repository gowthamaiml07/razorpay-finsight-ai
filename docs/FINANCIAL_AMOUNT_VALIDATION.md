# Financial amount validation

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Validation rule: `integer_paise_exactness` (immutable).

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Integer-paise rule

Authoritative monetary values arrive as integers in paise from PostgreSQL and Phase 19 calculation traces. The guard stores `value_paise`, `expected_paise`, `amount_paise` and conflict `expected_paise`/`actual_paise` as integers. No floating-point arithmetic is used for authoritative totals.

When a value is supplied as text, `_decimal_value` parses an optional currency token, number and unit using `Decimal` and `ROUND_HALF_UP`:

- `paise`/`paisa` values are used as-is.
- Rupee-style values are multiplied by 100.
- `lakh` multiplies by 100000; `crore` multiplies by 10000000.
- Invalid decimal input yields zero with a parse miss, which cannot support a monetary claim.

Untrusted numeric types are coerced through `Decimal(str(value))`; floats are never persisted as monetary values.

## Currency integrity

`currency_integrity` is immutable. A monetary claim whose resolved currency is not `INR` or `₹` is `CONTRADICTED` with reason `wrong_currency` and a critical issue code. Symbols such as `$`, `€` and `£` are detected as USD, EUR and GBP and blocked in INR financial claims. Display formatting may use ₹ outside the guard, but the guard compares integer paise.

## Comparison logic

For each monetary claim, the engine gathers integer-paise candidates from authorized evidence referenced by the claim, or from all supplied evidence when no explicit references exist. A claim is supported when at least one candidate is within the active `max_amount_variance_paise` limit. The default limit is `0`, so the default behavior is exact integer matching. The limit is editable only within `0..100000` paise by owner/admin policy updates; it does not change the immutable currency, evidence-authority or authoritative-calculation rules.

A mismatch produces `CONTRADICTED`, reason `fabricated_amount`, expected and actual integer paise, and a `BLOCK_INVALID_RESPONSE` decision. Missing evidence produces `INSUFFICIENT_EVIDENCE`.

## Covered claim sources

Amount validation applies to structured findings with `amount_paise`, monetary-value inputs, chart values with `value_paise`/`amount_paise`, and sentence-level monetary patterns. Derived totals, payouts, deductions, discrepancies and variances are additionally checked by calculation verification.

A supported amount is not proof of correctness outside the supplied evidence set; the result remains review-only.
