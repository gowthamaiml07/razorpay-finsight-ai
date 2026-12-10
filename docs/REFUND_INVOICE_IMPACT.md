# Refund invoice impact

The invoice impact view answers how a refund changes collected, refunded and outstanding amounts for the related invoice.

## Rules

- Invoice allocations are selected by `merchant_id` and `transaction_id`.
- Processed refunds for the same transaction are allocated sequentially across those rows.
- Each paise of refund is applied once; partially applied allocations carry the remaining amount forward.
- Pending reservations do not reduce invoice collected amounts; failed refunds do not either.
- Tax evidence is restricted to `TaxReferenceType.PAYMENT_PROCESSING_FEE` so unrelated tax rows cannot inflate fee evidence.
- All calculations use integer paise.

## Double-count regression

A regression test creates two invoice allocations for one transaction, processes a refund smaller than their combined total and asserts the refund is applied only to the first allocation. The controlled SQL-vs-API verification independently recomputed the sequential allocation and matched the API's `refunded_amount_paise`, `collected_paise` and `outstanding_paise` values.

## Evidence

The detail page invoice subview and `/api/v1/refunds/{refund_id}/invoice` expose the allocation rows, derived amounts and links to the authoritative invoice and transaction pages.
