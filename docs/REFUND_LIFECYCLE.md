# Refund lifecycle

Phase 11 uses a synthetic, deterministic refund lifecycle. No real gateway or bank request is made.

## States

| State | Meaning |
| --- | --- |
| pending | Synthetic refund reserved against available captured amount |
| processed | Reservation converted into a processed refund; financial totals and settlement/invoice impact update |
| failed | Reservation released; failure reason retained; processed totals unchanged |

## Transitions

1. `POST /refunds` validates currency, reason, amount, refund type, captured status, available balance and idempotency. It creates `pending` and publishes `refund.created`.
2. `POST /refunds/{id}/process` is allowed only from `pending`; it publishes `refund.processed` and updates payment status to partially refunded or fully refunded when appropriate.
3. `POST /refunds/{id}/fail` is allowed only from `pending`; it publishes `refund.failed`, records the failure reason and releases the reservation.
4. Illegal transitions return standardized conflicts. The simulator uses the same service and publishes the same committed outbox events.

## Boundaries

- Real Razorpay refunds, bank settlement reversals, accounting exports, production authentication and Gemini/RAG are not implemented.
- Historical records were not regenerated or modified during verification; demonstrations created new labelled synthetic refunds.
