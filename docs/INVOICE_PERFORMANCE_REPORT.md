# Invoice performance report

## Method

Measurements were taken locally with three runs per endpoint; values are average and maximum milliseconds. No p95 figure was measured, so none is claimed. Invoice figures come from the authoritative invoice analytics API, and transaction figures come from the Phase 10 batched aggregates.

| Endpoint | Avg ms | Max ms |
| --- | ---: | ---: |
| `GET /api/v1/invoices/summary` | 94.6 | 101.1 |
| `GET /api/v1/invoices/trends` | 74.1 | 76.3 |
| `GET /api/v1/invoices/aging` | 62.4 | 64.3 |
| `GET /api/v1/invoices/customers` | 63.1 | 66.7 |
| `GET /api/v1/invoices/explorer` | 22.5 | 22.9 |

| Endpoint | Avg ms | Max ms |
| --- | ---: | ---: |
| `GET /api/v1/transactions/summary` | 639.3 | 652.0 |
| `GET /api/v1/transactions/trends` | 26.4 | 27.2 |
| `GET /api/v1/transactions/payment-methods` | 492.1 | 507.9 |
| `GET /api/v1/transactions/failures` | 477.0 | 486.5 |
| `GET /api/v1/transactions/explorer` | 67.0 | 86.0 |

## Phase 09 comparison

| Endpoint | Phase 09 baseline avg ms | Phase 10 avg ms |
| --- | ---: | ---: |
| `GET /api/v1/transactions/summary` | 6037.8 | 639.3 |
| `GET /api/v1/transactions/payment-methods` | 4220.5 | 492.1 |
| `GET /api/v1/transactions/failures` | 4166.3 | 477.0 |

The improvement followed batched transaction summary aggregates. The same fix removed three E2E `503` responses that had been correlated with transaction summary correlated subqueries.

## Controlled simulation and stream

Controlled simulation used `5500` ms at 1x, `2750` ms at 2x and `1100` ms at 5x. The baseline snapshot showed `25220` events and `0` failed operations; the final stopped snapshot showed `25287` events, `18` queued, `0` failed operations and a closed circuit breaker. Speed changes were applied through `PUT /api/v1/simulation/config`; an earlier `POST` attempt returned `Method Not Allowed`.

One SSE connection invalidation was preserved. No separate SSE latency figure was measured for Phase 10, and no new SSE timing claim is made here.
