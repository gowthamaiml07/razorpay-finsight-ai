# Phase 15 data management

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Authoritative persistence

Migration `f15a1b2c3d4e` revises `e6b1c2d3f4a5` without resetting or dropping the development database. Alembic verified `f15a1b2c3d4e (head)`. It adds:

- Preference JSONB columns on `merchant_settings`: `general_preferences`, `appearance_preferences`, `financial_preferences`, `report_preferences`, `anomaly_preferences`, `configuration_version`, `last_configured_by`, `last_configured_at`.
- Phase 15 counters on `simulation_runs`: `generated_refunds`, `generated_settlements`, `generated_invoices`, `generated_alerts`, `phase15_metrics_tracked`.
- Merchant-scoped `simulation_configurations`, `scenario_executions` and `configuration_audit_events` tables.

All merchant-owned rows include `merchant_id` and are queried with the server-controlled demo merchant. UTC is used for storage; Asia/Kolkata is used for display. Monetary values remain integer paise and rates remain integer basis points.

## Data summary and diagnostics

`GET /api/v1/settings/data-summary` returns authoritative record counts and transaction date bounds from Phase 02–14 tables. It is cached for 30 seconds and returns the currently referenced validator manifest at `data/manifests/validation_report_phase14_readiness.json`. The Phase 15 validator output is `data/manifests/validation_report_phase15_settings.json` with `validation_passed=true` and 23 PASS checks.

`GET /api/v1/settings/diagnostics` reports database probe latency, SSE counters, simulation queue/failure/circuit-breaker state, report queue count, latest anomaly execution duration, latest model metadata id, DB pool usage and explicit `recent_request_errors.available=false`. `GET /api/v1/settings/system-health` combines FastAPI, database, SSE, simulation, outbox and scheduler checks into liveness/readiness status.

## Export and restore

| Surface | Behavior |
| --- | --- |
| `GET,POST /api/v1/settings/export` | Non-importable JSON snapshot of selected preference categories plus simulation config. `exported_at`, merchant identity, version and the exact notice are included; sensitive-shaped keys are stripped. |
| `POST /api/v1/settings/restore-defaults` | Restores selected preference categories except `merchant`; requires `confirm=true`, creates audit rows and emits SSE only for real changes. |
| `POST /api/v1/simulation/config/restore` | Restores the full versioned simulation configuration; requires `confirm=true`. |
| `POST /api/v1/settings/model-management/{metadata_id}/restore` | Restores a compatible, artifact-backed anomaly model version; requires `confirm=true`. |
| `GET /api/v1/simulation/sessions/export` | Bounded CSV of simulation sessions with sanitized cells and `phase15-simulation-sessions.csv` filename. |

There is no generic delete endpoint and no settings import endpoint. Restores are explicit, audited state transitions; they do not overwrite historical financial records or audit events.

## Boundaries

Phase 15 writes preferences, version/config rows, audit events, scenario execution metadata and synthetic simulation records only. It does not reset the database, drop tables, mutate historical Phase 05–14 records outside the additive counters, call external gateways/banks/tax authorities, send real notifications or invoke Gemini/RAG. Local services remain running at handoff with the simulator stopped.
