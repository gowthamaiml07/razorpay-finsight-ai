# Payment lifecycle

Phase 09 presents the persisted payment lifecycle; it does not initiate or mutate payments. Every status, timestamp and linked record is read from PostgreSQL through versioned APIs.

## Statuses

| Status | Meaning |
| --- | --- |
| `Created` | Payment record created and awaiting authorization. |
| `Authorized` | Authorization recorded but capture has not been recorded. |
| `Captured` | Captured amount recognized. |
| `Partially Refunded` | Captured payment with processed refunds below the captured amount. |
| `Refunded` | Captured payment fully refunded. |
| `Failed` | Payment recorded as failed. No gateway failure reason is persisted. |

`Captured`, `Partially Refunded` and `Refunded` are treated as successful/captured states. `Created` and `Authorized` are treated as pending states.

## Authoritative timestamps

- `created_at` is the payment record creation time.
- `captured_at` is the recorded capture time and is null for payments that were never captured.
- `updated_at` is the last authoritative record update; it is labelled `Last updated` in the UI and is not a bank confirmation timestamp.
- `authorized_at` and `failed_at` are not persisted as dedicated fields, so detail responses expose them as null rather than inventing them.

## Timeline

The timeline merges two source classes and sorts them deterministically:

- `persisted_event`: committed `financial_events` keyed by transaction ID, payment ID or order ID.
- `recorded_timestamp`: authoritative `created_at`, `captured_at` and `updated_at` fields on the transaction record.

Event payloads are not used as financial totals. Simulated events retain their `data_source` label.

## Linked records

- Settlement allocations come from merchant-scoped `settlement_items`; allocation status is `unallocated`, `partial` or `allocated`.
- Refunds are linked directly to the transaction. Processed refunds reduce expected net contribution; pending refunds are displayed but not deducted from settlement contribution.
- Settlement adjustments remain at settlement level and are never attributed to one transaction.
- Invoices are linked only by matching `customer_reference`; the UI explicitly states that no payment-specific invoice field is persisted.
- Evidence rows cite transaction fields, persisted events, refunds, settlement allocations, invoices and alerts with source and navigation metadata.

## Direct navigation

- Explorer: `/transactions`
- Detail: `/transactions/{paymentId}`
- Detail with quick-view query: `/transactions?payment_id={paymentId}`
- Settlement payout from allocation: `/settlements/{settlementId}/detail`
- Event evidence: `/events/recent`

Browser back/forward and direct refresh preserve authoritative navigation; no client-side financial total is reconstructed during navigation.
