# Financial insight rules

Phase 07 insights are deterministic backend rules computed from the authoritative overview response. They are not Gemini answers, not generated advice and not evidence of a verified AI conclusion. The UI labels them as deterministic and links each insight to its source area.

## Insight rules

| Rule ID | Category | Trigger | Severity | Destination | Evidence |
| --- | --- | --- | --- | --- | --- |
| `REFUND_RATE_5PCT_V1` | Refunds | Gross sales > 0. Warning at refund rate ≥ 500 bps (5%), otherwise info. | `warning` / `info` | `/refunds` | Processed refunds, captured sales, refund rate. |
| `SETTLEMENT_VARIANCE_V1` | Settlements | Any settlement in range has `actual_payout_paise != expected_payout_paise`. | `danger` | `/settlements` | Up to three references with expected, actual and variance, plus absolute variance. |
| `SETTLEMENT_RECONCILED_V1` | Settlements | No settlement payout variances in range. | `info` | `/settlements` | Settlement count, expected payouts, actual payouts. |
| `TOP_PAYMENT_METHOD_V1` | Payments | At least one captured payment method exists. | `info` | `/transactions` | Top method, collections, transaction count, share of captured sales. |
| `OPEN_ALERTS_V1` | Risk | At least one alert has `alert_status = open`. | `warning` | `/alerts` | Open alert count plus up to three titles/severities. |
| `REFUND_STATUS_WATCH_V1` | Refunds | At least one refund initiated in range is pending or failed. | `danger` if any failed, otherwise `warning` | `/refunds` | Pending count, failed count, affected amount. |

`impact_paise` is the relevant financial amount for the rule, or `0` for counts/status-only rules. Ratios are integer bps computed with a zero-denominator guard.

## Filter categories

The dashboard insight filter exposes `All`, `Payments`, `Settlements`, `Refunds`, `Risk` and `Operations`. Only categories with matching deterministic rules are shown as active cards. `Operations` is available as a filter value for forward compatibility; Phase 07 does not generate an operations rule.

## Financial health checks

| ID | Label | Warning / danger logic |
| --- | --- | --- |
| `data-freshness` | Financial data freshness | Warning after 1 day, danger after 7 days or no financial activity. |
| `settlement-reconciliation` | Settlement reconciliation | Danger if any settlement variance exists. |
| `refund-rate` | Refund rate | Warning at or above 500 bps. |
| `open-alerts` | Open alerts | Warning if any alert is open. |
| `event-publication` | Event publication | Warning after 15 minutes, danger after 24 hours or no publication for the merchant. |

## AI boundary

- No insight is presented as a Gemini-verified answer.
- No generated narrative is inserted into evidence strings.
- Assistant surfaces remain labelled as development/not configured until Gemini/RAG is explicitly implemented and verified.
- SSE events may trigger a refetch, but event payloads do not create or modify insights; backend rules recompute them from PostgreSQL.
