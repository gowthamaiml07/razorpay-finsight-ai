# Refund calculation rules

All monetary values are integer paise. No floating-point arithmetic is used for money; basis points use deterministic integer rounding.

## Eligibility and reservations

- `available_refund_amount_paise = max(0, captured_amount_paise - processed_refund_amount_paise - pending_refund_amount_paise)`.
- Only captured or partially refunded transactions are eligible.
- A partial refund must be greater than zero and strictly less than the available amount.
- A full refund must equal the available amount.
- Pending refunds reserve availability until they are processed or failed.
- Failed refunds release their reservation and do not count toward processed refund totals.

## Analytics

- Refund rate is derived from processed refund amount over captured amount when `rate_basis=amount`, or attributable refunded payment IDs over captured payment IDs when `rate_basis=count`.
- Reason and failure shares are expressed in basis points.
- Aging buckets are computed from UTC timestamps and displayed in Asia/Kolkata.
- A payment is counted once in unique-refunded-payment metrics even when multiple refunds exist.

## Settlement deduction

Settlement deduction is derived from `settlement_items.refund_paise`, settlement creation time and processed refund timestamps. There is no separate refund-settlement table. Reusing a deduction is blocked by duplicate-prevention evidence in the authoritative view.

## Invoice impact

Processed refund amounts are allocated sequentially across invoice allocation rows for the same transaction. Each allocation is applied once; the verified Phase 11 regression proves a refund is not double-counted across multiple allocations. Tax evidence is restricted to `TaxReferenceType.PAYMENT_PROCESSING_FEE`.

## Rounding

Money remains in paise through storage, service and API layers. Percentages and basis points are calculated as integers, with division only at presentation time when needed.
