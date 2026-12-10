# Alert module architecture

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 adds a PostgreSQL-backed alert and anomaly workspace on top of the Phase 05–13 platform. The browser never computes alert totals; all KPIs, charts, rules, detections, evidence and lifecycle history come from versioned FastAPI endpoints.

## Request flow

1. `/alerts` renders URL-synchronized tabs: `overview`, `active`, `anomalies`, `rules`, `history`.
2. Typed query hooks in `frontend/lib/api/queries.ts` call `/api/v1/alerts/*` and `/api/v1/anomalies/*`.
3. `frontend/lib/data/alerts.ts` converts URL state into API parameters and preserves filters, sorting, page and tab across round trips.
4. FastAPI routes validate Pydantic input and delegate to `backend/app/services/alerts.py`, `alert_rules.py`, `alert_statistics.py`, `alert_features.py` and `alert_ml.py`.
5. Merchant context is server-controlled. Every persisted alert, rule, detection, execution, evidence row, lifecycle event and notification includes `merchant_id`.
6. State changes commit in one database transaction and enqueue committed-outbox alert/anomaly/notification events.
7. The single browser SSE manager classifies those events and invalidates alert/anomaly query families without changing the user's URL state.

## Routes

- `/alerts?view=overview`
- `/alerts?view=active`
- `/alerts?view=anomalies`
- `/alerts?view=rules`
- `/alerts?view=history`
- `/alerts/[alertId]`

Dedicated tab routes were not added; the tab is URL-persisted state so direct load, refresh and back navigation all restore the same workspace.

## Persistence

Migration `e6b1c2d3f4a5` adds merchant-scoped alert rules, rule versions/evaluations, anomaly detections, detection executions, alert evidence, lifecycle events and notifications. The down revision is `d4c8b7f6a2e9`.

## Boundaries

Rule/threshold/statistical/ML findings are deterministic review signals. They do not confirm fraud, loss, compliance failure or human verification. No Gemini-generated answer is shown; assistant context links expose evidence references with development-not-configured status.
