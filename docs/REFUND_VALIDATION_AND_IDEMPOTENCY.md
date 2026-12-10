# Refund validation and idempotency

## Input validation

- Pydantic validates every refund API request; the frontend mirrors amount and range validation with Zod-backed state parsing.
- Currency must be `INR`.
- `amount_paise` must be a positive integer.
- Reason must be non-empty.
- `refund_type` must be `full`, `partial` or omitted.
- Full refunds must equal the available balance; partial refunds must be lower.
- Filters reject inverted date ranges, invalid status/type values and inverted amount bounds.
- Errors are standardized and do not leak database details.

## Idempotency

- `idempotency_key` is unique per merchant.
- A SHA-256 `request_hash` is stored with the refund.
- Reusing a key with the same payload returns the original refund with HTTP `201`.
- Reusing a key with a different payload returns HTTP `409 idempotency_conflict`.
- Concurrent same-key requests were verified to create exactly one refund row.

## Concurrency safety

Two defects were found and fixed during Phase 11 verification:

1. Concurrent demo-merchant initialization could insert duplicate `merchant_settings` rows and surface as `503`. `MerchantService.ensure_demo_merchant()` now recovers from unique-constraint races by rolling back and reloading the existing merchant.
2. The simulation refund operation lost its created refund reference while changing the event type, causing `NameError: name 'refund' is not defined`. The operation now keeps the service result and emits `refund.created` directly.

Regression tests cover both defects, plus concurrent over-refund protection and multi-allocation invoice refund accounting.
