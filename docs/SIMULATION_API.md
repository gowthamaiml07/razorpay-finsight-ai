# Simulation API

Base path: `/api/v1/simulation`. Interactive docs: `/docs`. The OpenAPI version is `1.0.0-phase05`.

All endpoints use merchant context resolved on the server. State-changing endpoints depend on `require_local_simulation_control` and allow local development clients only; remote clients receive the standardized `simulation_control_forbidden` error.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/status` | Current lifecycle state, speed, counters, worker, circuit breaker and phase label. |
| `POST` | `/start` | Create and start a run. |
| `POST` | `/pause` | Move an active run to paused. |
| `POST` | `/resume` | Resume a paused run. |
| `POST` | `/stop` | Stop the active run and release its lease. |
| `PUT` | `/config` | Apply a supported speed. |
| `POST` | `/anomaly/trigger` | Queue a deterministic development anomaly operation. |
| `GET` | `/metrics` | Operational counters, rates, pool state and run limits. |
| `GET` | `/events` | Recent generated events with cursor pagination. |
| `GET` | `/runs` | Recent simulation runs. |
| `GET` | `/operations` | Recent scheduled operations. |

## Requests

`POST /start`

```json
{
  "speed": 5,
  "max_transactions": 100
}
```

Both fields are optional. `speed` accepts `1`, `2` or `5`; `max_transactions` accepts `1` to `100000`.

`PUT /config`

```json
{
  "speed": 2
}
```

`POST /anomaly/trigger`

```json
{
  "scenario": "settlement_discrepancy"
}
```

Supported scenarios are `settlement_discrepancy`, `refund_spike` and `fee_variance`. The response reports whether the operation was scheduled and its operation ID.

## Query parameters

- `GET /events`: `limit` (1-200, default 50), `event_type`, `simulation_run_id`, `cursor`.
- `GET /runs`: `limit` (1-200, default 20).
- `GET /operations`: `limit` (1-200, default 50), `status` using the simulation operation status enum.

## Responses and events

Lifecycle and configuration endpoints return the simulation status shape. Events are returned from authoritative `financial_events` rows; fields and event types are defined in `docs/SIMULATION_EVENT_SCHEMA.md`.

The frontend consumes these APIs from the settings page. Phase 05 adds SSE delivery at `/api/v1/events/*`; the dashboard reads authoritative financial APIs and refreshes them from committed stream events, with fallback polling only when the stream fails.

## Errors

Errors use the standard API shape described in `docs/API_REFERENCE.md`. `simulation_control_forbidden` with status 403 means the request was not a local development client or the runtime environment is not permitted to control the engine. Failed database access is surfaced as an error; the API does not substitute a fake success response.
