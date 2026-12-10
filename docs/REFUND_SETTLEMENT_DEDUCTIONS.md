# Refund settlement deductions

Phase 11 derives settlement deduction evidence from authoritative PostgreSQL rows instead of creating a duplicate refund-settlement table.

## Derivation

- The candidate settlement item is joined by `merchant_id` and `transaction_id`.
- `settlement_items.refund_paise` is the payment allocation's recorded refund exposure.
- A processed refund is deducted from the settlement selected for its payment allocation.
- `deduction_status` distinguishes current settlement deductions from earlier or unallocated refunds.
- `deduction_timestamp` is derived from the processed refund timestamp, UTC for storage and Asia/Kolkata for display.
- `duplicate_prevention_evidence` blocks reuse of the same deduction for repeated refund evidence.

## Verification

The controlled verification script compared the authoritative `/api/v1/refunds/{id}/settlements` view with a direct SQL join over `settlement_items`, `settlements` and `refunds`. For the selected processed refund, the API item ID, allocation refund amount and deduction amount matched the SQL row exactly. The E2E suite also verified that a processed refund with `deduction_status=deducted_current` has at least one settlement evidence item.

No settlement or bank record was modified during verification.
