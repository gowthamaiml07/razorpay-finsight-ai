# Phase 17 calculation rules

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

- All money is integer paise; no floating-point arithmetic is used for financial values.
- Expected payout = captured payments + adjustments − refunds − fees − GST − prior payouts, clamped only where the domain rule explicitly requires it.
- Actual payout is taken from the authoritative settlement record; net difference is actual − expected.
- Match rates are basis points from matched records over eligible records; null is returned when the denominator is zero.
- Deduplication uses stable merchant-scoped entity identifiers and idempotency keys; repeated reconciliation runs do not create duplicate alerts or results.
- Every result persists calculation inputs, formula version and deterministic evidence references.
