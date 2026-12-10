# Phase 15 settings and simulation API

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

All routes are versioned under `/api/v1`. Every Phase 15 response that carries a domain payload includes the exact notice above in `synthetic_data_notice`. Requests are validated with Pydantic v2; unknown fields are rejected on strict inputs. Standardized errors never leak database or credential details.

## Access and control model

- Merchant context is always resolved server-side from `settings.demo_merchant_id`; no request field can select or override a merchant.
- There is no production authentication. State-changing simulation and model-management routes use `require_local_simulation_control`, which permits only client hosts `127.0.0.1`, `::1` or `testclient` when `ENVIRONMENT=development` or `SIMULATION_MODE=development`; otherwise the response is `403` with code `simulation_control_forbidden`.
- Settings category PATCH, restore-defaults and export endpoints are not decorated with the local-control dependency. They remain prototype controls on the local stack and must not be exposed publicly.
- Read routes are available through the local API. No credential, database URL, Redis URL or Gemini key is returned by any Phase 15 endpoint.

## Settings endpoints

| Method and path | Control | Request and response highlights |
| --- | --- | --- |
| `GET /api/v1/settings` | Read | Operation `settings_aggregate`. Returns `merchant`, `general`, `appearance`, `financial`, `notifications`, `reports`, `anomaly_detection`, top-level `configuration_version`, `last_configured_by`, `last_configured_at`, `currency`, `timezone`, `notification_preferences`, `simulation_preferences`, `data_mode` and the notice. |
| `GET /api/v1/settings/{category}` | Read | Categories: `general`, `merchant`, `appearance`, `financial`, `notifications`, `reports`, `anomaly-detection`. Unknown category returns the standard not-found error. Each response includes `configuration_version`, `last_configured_by`, `last_configured_at`, `data_mode` and the notice. |
| `PATCH /api/v1/settings/{category}` | Local prototype write | Strict category body; optional `expected_version >= 1` enforces optimistic concurrency. All fields are optional and validated against literal ranges. A real change increments `configuration_version`, writes one audit row per changed field and emits `settings.updated` or `notification.preferences_updated`. Version mismatch returns `409 configuration_version_conflict` with `expected_version` and `current_version`. |
| `POST /api/v1/settings/restore-defaults` | Local prototype write | Body `{categories: [...], confirm: true}`; categories exclude `merchant`. Restores merged defaults, increments one version if anything changed, writes `source="restore_defaults"` audit rows and emits `settings.updated`. `confirm` must be the literal `true`. |
| `GET /api/v1/settings/export?categories=...` | Read | Repeat `categories` for multiple values; omitted means all preference categories. Returns an intentionally non-importable JSON snapshot with merchant, selected categories, simulation config, `exported_at`, `data_mode` and the notice. Sensitive-shaped keys are removed by the safe-value filter. |
| `POST /api/v1/settings/export` | Read-shaped POST | Body `{categories?: [...]}`; same snapshot as the GET variant. Useful when the category list is long. |
| `GET /api/v1/settings/activity` | Read | Filters `page` 1–10000, `page_size` 1–200, `category`, `start_date`, `end_date`. Returns paginated audit items with `id`, `merchant_id`, `category`, `field`, safe `previous_value`/`new_value`, `actor`, `source`, `configuration_version` and `created_at`. |
| `GET /api/v1/settings/activity/{change_id}` | Read | Merchant-scoped single audit row; standard not-found error when absent. |
| `GET /api/v1/settings/system-health` | Read | Checks FastAPI, database probe latency, SSE publication state, simulation state, outbox pending count, report scheduler queue and anomaly model availability; returns overall status, liveness, readiness, app version and the notice. |
| `GET /api/v1/settings/data-summary` | Read | Cached for 30 seconds. Returns authoritative record counts and transaction date bounds, dataset mode and the validator manifest currently referenced at `data/manifests/validation_report_phase14_readiness.json`. |
| `GET /api/v1/settings/diagnostics` | Read | Database probe, SSE counters, simulation queue/failure/circuit-breaker state, report queue count, latest anomaly execution duration, latest model metadata id, DB pool usage and explicit `recent_request_errors.available=false` placeholder. |
| `GET /api/v1/settings/model-management` | Read | Returns Phase 14 model status/metrics, up to 50 merchant-scoped metadata rows and `training_job.in_progress`. |
| `POST /api/v1/settings/model-management/train` | Local write | Body `{limit_records: 100..50000, confirm: true}`. Queues bounded background training, returns `status="queued"`, model version and record limit. Concurrent training returns `422 model_training_already_in_progress`. |
| `POST /api/v1/settings/model-management/{metadata_id}/activate` | Local write | Body `{confirm: true}`. Validates version/feature compatibility and artifact presence, deactivates other versions, activates this row and emits `model.status_updated` with action `activated`. |
| `POST /api/v1/settings/model-management/{metadata_id}/restore` | Local write | Same compatibility checks and event as activation, with action `restored`. |
| `GET /api/v1/settings-check` | Read | Legacy lightweight check returning `api_version` and sanitized `cors_origins`; used by the shell/config checks and retained here for completeness. |

The older Phase 02 aliases `GET /api/v1/merchant` and `GET /api/v1/settings` in `financial.py` are preserved. The Phase 15 settings router is registered first, so the canonical aggregate is returned from `/api/v1/settings`.

## Simulation endpoints

| Method and path | Control | Request and response highlights |
| --- | --- | --- |
| `GET /api/v1/simulation/status` | Read | `SimulationStatusOut`: state, speed, interval, counters, active run/worker, queued operations, circuit breaker, error, lifecycle timestamps, supported event types and the notice. |
| `POST /api/v1/simulation/start` | Local write | Body `{speed?: 1\|2\|5, max_transactions?: 1..100000}`; returns status. |
| `POST /api/v1/simulation/pause` | Local write | Returns authoritative status; valid only for a running engine. |
| `POST /api/v1/simulation/resume` | Local write | Returns authoritative status; valid only for a paused engine. |
| `POST /api/v1/simulation/stop` | Local write | Returns authoritative status and stops the active run. |
| `GET /api/v1/simulation/config` | Read | Full versioned config, `observed_payment_methods` with counts/observed bps/difference bps, `updated_at`, `data_mode="synthetic"` and the notice. |
| `PATCH /api/v1/simulation/config` | Local write | Strict optional fields including `expected_version`, speed, integer paise bounds, integer bps distributions, method targets, settlement/refund/invoice/tax controls and `max_queued_operations`. Validation enforces amount ordering and 10000-bps sums. Version mismatch is `409`. |
| `PUT /api/v1/simulation/config` | Local write | Body `{speed: 1\|2\|5}`; applies speed and returns status. |
| `POST /api/v1/simulation/config/restore` | Local write | Body `{confirm: true}`; restores the complete default configuration snapshot and records a versioned audit event. |
| `POST /api/v1/simulation/circuit-breaker/reset` | Local write | Body `{confirm: true}`; clears failure state and returns status. |
| `GET /api/v1/simulation/live-monitor` | Read | Live run/operation/event/metrics view for the monitor panel. |
| `GET /api/v1/simulation/sessions` | Read | Paginated session history; `page` 1–10000 and `page_size` 1–200. Items include all phase 15 counters, stop reason, last error and the notice. |
| `GET /api/v1/simulation/sessions/export` | Read | CSV with status/speed/requested-by/date filters and `limit` 1–10000. Verified response: `200`, `text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="phase15-simulation-sessions.csv"`. Formula-like cells are escaped. |
| `GET /api/v1/simulation/sessions/{run_id}` | Read | Single authoritative session by merchant-scoped run id. |
| `GET /api/v1/simulation/scenarios` | Read | Operation `scenario_definitions`. Returns 11 definitions with required fields: id, name, description, category, defaults, config patch, supported effects, expected behavior, estimated operations, limitations, confirmation/anomaly flags and the notice. |
| `POST /api/v1/simulation/scenarios` | Local write | Body `scenario_type` from the 11 ids, optional `duration_seconds` 10–300, `max_operations` 1–1000, `speed`, `confirm` and `expected_version`. Requires explicit confirmation and only one active execution per merchant. Commits a `simulation.scenario_started` event before background execution. |
| `GET /api/v1/simulation/scenarios/executions` | Read | Paginated executions with optional `status` filter. |
| `GET /api/v1/simulation/scenarios/{execution_id}` | Read | Execution detail with result, previous/configuration snapshots, record refs and failure message. |
| `POST /api/v1/simulation/scenarios/{execution_id}/cancel` | Local write | Cancels only `pending` or `running` executions; returns record refs and the notice. |
| `POST /api/v1/simulation/anomaly/trigger` | Local write | Body `scenario` limited to `settlement_discrepancy`, `refund_spike` or `fee_variance`; returns `scheduled` and an operation id. |
| `GET /api/v1/simulation/metrics` | Read | Counters, uptime, rates, DB pool usage, circuit breaker, recovery status and the notice. |
| `GET /api/v1/simulation/events` | Read | Cursor-based committed event list; `limit` 1–200 and optional `event_type`, `simulation_run_id` and `cursor`. |
| `GET /api/v1/simulation/runs` | Read | Latest bounded runs; `limit` 1–200. |
| `GET /api/v1/simulation/operations` | Read | Latest bounded operations; `limit` 1–200 and optional operation `status`. |

## Concurrency, audit and lifecycle guarantees

- Settings preference writes and simulation config patches compare `expected_version`; a stale client receives `409` instead of silently overwriting another change.
- Scenario execution snapshots the configuration and expected version. A worker-side version conflict marks the execution `failed` with `failure_reason="configuration_version_conflict"` and emits `simulation.scenario_failed`; successful or cancelled executions restore the previous configuration snapshot.
- Every changed preference/config field creates an audit row with safe old/new values, `actor`, `source` and `configuration_version`.
- Keys containing `key`, `password`, `secret`, `token` or `credential` are removed from audit/export values, and string values are truncated to 1000 characters.
- Simulation lifecycle, configuration, scenario and model events are written to the committed outbox and reach the browser only through the existing SSE stream.
- The app can run without Gemini credentials. No route starts a real payment, refund, settlement, payout, GST filing, external notification or bank operation.
