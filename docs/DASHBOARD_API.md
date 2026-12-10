# Dashboard overview API

## Endpoint

```http
GET /api/v1/dashboard/overview
```

Returns every range-dependent dashboard section in one authoritative response. Merchant context is server-controlled; clients cannot supply a merchant ID.

## Query parameters

| Parameter | Type | Default | Rules |
| --- | --- | --- | --- |
| `range` | string | `30d` | `today`, `yesterday`, `7d`, `30d`, `90d`, `365d`, `this_month`, `last_month`, `custom`. |
| `start_date` | ISO datetime | none | Required with `end_date` for `custom`; naive values are Asia/Kolkata. |
| `end_date` | ISO datetime | none | Required with `start_date` for `custom`; naive values are Asia/Kolkata. |
| `granularity` | string | `auto` | `auto`, `hour`, `day`, `week`, `month`. |
| `limit` | integer | `8` | Clamped to `1..50`; bounds recent transactions and upcoming settlements. |

Validation rules:

- `custom` requires both dates and `start_date <= end_date`.
- Custom span may not exceed 366 days.
- Named ranges cannot include `start_date` or `end_date`.
- Invalid ranges, granularities or date combinations return the standard `400` error body.

## Auto granularity

| Span | Granularity |
| --- | --- |
| ≤ 1 day | `hour` |
| ≤ 31 days | `day` |
| ≤ 120 days | `week` |
| > 120 days | `month` |

The backend coarsens the chosen granularity as needed so the trend stays under 400 points.

## Response shape

```json
{
  "selected_range": {
    "key": "30d",
    "label": "Last 30 days",
    "start": "2026-10-25T...Z",
    "end": "2026-11-24T...Z",
    "comparison_label": "Previous 30 days",
    "comparison_start": "2026-09-25T...Z",
    "comparison_end": "2026-10-25T...Z",
    "granularity": "day",
    "timezone": "Asia/Kolkata"
  },
  "kpis": {
    "gross_sales": {
      "key": "gross_sales",
      "label": "Gross sales",
      "value": 0,
      "previous_value": 0,
      "change_bps": 0,
      "unit": "paise",
      "caption": "vs previous 30 days"
    }
  },
  "trend": { "granularity": "day", "points": [] },
  "payment_methods": [],
  "settlement_breakdown": [],
  "deductions": {
    "gross_sales_paise": 0,
    "refunds_paise": 0,
    "fees_paise": 0,
    "processing_gst_paise": 0,
    "adjustments_paise": 0,
    "expected_payout_paise": 0,
    "actual_payout_paise": 0,
    "variance_paise": 0
  },
  "recent_transactions": [],
  "upcoming_settlements": [],
  "insights": [],
  "health": [],
  "generated_at": "2026-11-24T...Z",
  "data_mode": "synthetic"
}
```

KPI keys are `gross_sales`, `net_payout`, `fees`, `refunds`, `settlement_success_rate` and `average_order_value`. Units are `paise`, `bps` or `count`. Trend and breakdown values are integer paise/bps. All timestamps are timezone-aware UTC strings.

## Examples

```bash
curl "http://localhost:8010/api/v1/dashboard/overview?range=30d"
curl "http://localhost:8010/api/v1/dashboard/overview?range=7d&granularity=day&limit=10"
curl "http://localhost:8010/api/v1/dashboard/overview?range=custom&start_date=2026-11-01T00:00:00&end_date=2026-11-15T23:59:59"
```

Legacy routes `GET /api/v1/dashboard/summary` and `GET /api/v1/dashboard/activity` remain available but are no longer used by the dashboard UI. Full formulas are in `docs/DASHBOARD_METRIC_DEFINITIONS.md`; insight rules are in `docs/FINANCIAL_INSIGHTS_RULES.md`.
