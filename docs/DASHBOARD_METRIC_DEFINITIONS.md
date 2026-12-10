# Dashboard metric definitions

All values are derived from PostgreSQL for the server-controlled demo merchant. Monetary values are integer paise; ratios are integer basis points (`bps`, `10,000 bps = 100%`).

## Time windows and recognition dates

| Domain | Recognition field | Status filter |
| --- | --- | --- |
| Transactions | `transactions.captured_at` | `captured`, `partially_refunded`, `refunded` |
| Refunds | `refunds.processed_at` for processed refunds; `initiated_at` for pending/failed watch | `processed`, `pending`, `failed` |
| Settlement adjustments | `settlement_adjustments.created_at` | all signed adjustments |
| Settlements | `settlements.settlement_date` | all statuses for breakdown; `completed` for success rate |
| Recent transactions | `transactions.created_at` | all, newest first, bounded by `limit` |
| Upcoming settlements | `settlements.settlement_date >= now` | all, soonest first, bounded by `limit` |

Named ranges use Asia/Kolkata calendar boundaries where appropriate (`today`, `yesterday`, `this_month`, `last_month`) and UTC transport timestamps. Default is rolling last 30 days.

## KPI formulas

| KPI | Formula |
| --- | --- |
| Gross sales | Sum of captured transaction `amount_paise` in the current window. |
| Fees | Sum of captured transaction `fee_paise` in the current window. |
| Processing GST | Sum of captured transaction `gst_paise` in the current window; shown in deductions. |
| Refunds | Sum of `refunds.amount_paise` with status `processed` and `processed_at` in the current window. |
| Adjustments | Sum of signed `settlement_adjustments.signed_amount_paise` by `created_at` in the current window. |
| Net payout | `gross_sales - refunds - fees - processing_gst + adjustments`. |
| Settlement success rate | `completed_settlements / all_settlements` in the window, expressed in bps. |
| Average order value | `gross_sales / captured_transaction_count`, integer floor division in paise. |

The dashboard displays `Total sales` for the gross-sales KPI; the API key remains `gross_sales` for compatibility with the typed contract.

## Comparison formula

Each KPI compares the current window to the immediately preceding equal-duration window.

- Money/count units: `change_bps = ((current - previous) * 10,000) // previous`.
- Rate (`bps`) units: `change_bps = current_bps - previous_bps`.
- If `previous <= 0`: `0` when both are `0`, otherwise `+10,000` for a positive current value and `-10,000` for a negative current value.

A zero or negative denominator never produces a floating-point value or division error.

## Trend

Trend points are bucketed in Asia/Kolkata by the resolved granularity (`hour`, `day`, `week`, `month`). Each point contains:

- `sales_paise`: captured transaction amounts in the bucket.
- `refunds_paise`: processed refunds in the bucket.
- `fees_paise`: captured transaction fees in the bucket.
- `net_payout_paise`: bucket-level `sales - refunds - fees - processing_gst + adjustments`.
- `transaction_count`: captured transaction count in the bucket.

Buckets with no records are emitted with zeros so the chart remains continuous. Bucket start times are converted back to UTC for transport.

## Breakdowns and deductions

- Payment-method breakdown groups captured transaction amounts by `payment_method`; `percentage_bps` uses the total captured amount in the same window as denominator.
- Settlement breakdown groups by settlement status using expected payout amounts for `percentage_bps`.
- Deductions show gross sales, processed refunds, fees, processing GST, signed adjustments, expected payout (`net_payout`), actual settlement payout and variance (`actual_payout - expected_from_settlements`).

The deduction variance intentionally compares settlement records' actual versus expected payouts; it is not the same figure as the formula-derived net payout.

## Health checks

| Check | Status rule |
| --- | --- |
| Financial data freshness | `ok` ≤ 1 day, `warning` > 1 day and ≤ 7 days, `danger` > 7 days or no activity. |
| Settlement reconciliation | `danger` if any settlement has actual payout different from expected payout, otherwise `ok`. |
| Refund rate | `warning` at or above 500 bps (5%), otherwise `ok`. |
| Open alerts | `warning` if any alert is open, otherwise `ok`. |
| Event publication | `ok` ≤ 15 minutes, `warning` > 15 minutes and ≤ 24 hours, `danger` > 24 hours or no publication. |

Detailed formulas, rule thresholds and evidence are in `docs/FINANCIAL_INSIGHTS_RULES.md`.
