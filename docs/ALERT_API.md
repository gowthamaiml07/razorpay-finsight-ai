# Alert API

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Base path: `/api/v1`. OpenAPI version: `1.0.0-phase14`. All merchant context is derived server-side.

## Reads

- `GET /alerts/summary` — status/severity/category counts, unread notifications and priority totals.
- `GET /alerts` — server-side filtered, sorted, paginated alert explorer.
- `GET /alerts/trends` — alert counts by day/week/month bucket.
- `GET /alerts/categories` — category breakdown with counts and severity.
- `GET /alerts/severity` — severity distribution.
- `GET /alerts/rules` — 12 default rules with versions, thresholds, cooldowns and enabled state.
- `GET /alerts/rules/{rule_id}` — one rule including preview metadata and version history.
- `GET /alerts/{alert_id}` — authoritative alert detail.
- `GET /alerts/{alert_id}/evidence` — persisted financial evidence rows.
- `GET /alerts/{alert_id}/timeline` — detection/lifecycle event history.
- `GET /alerts/{alert_id}/assistant-context` — deterministic questions and evidence links; no generated answer.
- `GET /alerts/notifications` — notification center rows.
- `GET /alerts/export` — CSV snapshot of the exact filtered explorer query.

## Rule and lifecycle mutations

- `PATCH /alerts/rules/{rule_id}` — update enabled state, severity, threshold, cooldown or window while preserving version history.
- `POST /alerts/rules/{rule_id}/restore` — restore defaults.
- `POST /alerts/rules/{rule_id}/test` — bounded preview/test execution without inventing financial records.
- `POST /alerts/{alert_id}/acknowledge`
- `POST /alerts/{alert_id}/review`
- `POST /alerts/{alert_id}/resolve`
- `POST /alerts/{alert_id}/dismiss`
- `POST /alerts/{alert_id}/reopen`
- `POST /alerts/{alert_id}/notes`
- `POST /alerts/notifications/{alert_id}/read`
- `POST /alerts/notifications/read-all`

## Anomaly APIs

- `GET /anomalies` — detections with score, method, threshold and explanation filters.
- `GET /anomalies/summary` — detection counts by method and severity.
- `GET /anomalies/model/status` — version, active backend, training count and threshold.
- `GET /anomalies/model/metrics` — unsupervised score/threshold metrics plus explicit supervised limitations.
- `POST /anomalies/model/train` — bounded synchronous training under `storage/models/alerts/`.
- `POST /anomalies/detect` — bounded synchronous rule/statistical/ML detection.

`trigger_type="test"` never mutates financial records. When a test detection matches an existing alert, it marks that alert's notification unread rather than creating a duplicate alert.

## Validation

List routes accept `range`, custom dates, `date_basis`, `status`, `severity`, `category`, `rule_id`, `detection_method`, `search`, `min_score`, `max_score`, `page`, `page_size`, `sort_by` and `sort_order` where applicable. `page_size` is capped at 200; custom dates require both values and use Asia/Kolkata boundaries. Invalid ranges and unknown sort keys return standardized `validation_error` responses. Database failure returns `database_unavailable` without connection internals.
