# Phase 15 permissions and local control

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Current model

Phase 15 is an independent local prototype. It does not implement production authentication, login, passwordless flows, OAuth, SSO, RBAC or a real permission matrix. There are no user accounts and no browser-supplied identity that can expand access.

Merchant context is server-controlled in every Phase 15 service. `settings.demo_merchant_id` is resolved from backend configuration, and all preference, audit, simulation-run, scenario-execution and model-management queries filter by that merchant id. The browser cannot select another merchant through a field, header or query parameter.

## Local simulation gate

State-changing simulation and model-management routes depend on `require_local_simulation_control` in `backend/app/api/v1/deps.py`. A request is accepted only when the client host is one of:

- `127.0.0.1`
- `::1`
- `testclient`

and at least one of these is true:

- `ENVIRONMENT=development`
- `SIMULATION_MODE=development`

Otherwise FastAPI returns `403` with code `simulation_control_forbidden` and a message that explains the local-only restriction. This gate covers start, pause, resume, stop, config patch/put/restore, circuit-breaker reset, scenario queue/cancel, anomaly trigger and model training/activation/restore.

Settings category PATCH, restore-defaults and export are prototype controls that do not currently use the local gate. They are safe only because this build is intended for local use; they must be placed behind real authentication and authorization before any public deployment.

## Capability summary

| Capability | Current state |
| --- | --- |
| View settings and simulation status | Available locally through typed GET endpoints |
| Edit preferences and merchant display fields | Allowed by category validation and optimistic version checks |
| Change merchant id/slug/code | Not exposed; immutable server-side identity |
| Start/pause/resume/stop simulation | Local-control dependency required |
| Patch simulation config or restore defaults | Local-control dependency, integer bounds, version check and audit |
| Queue/cancel bounded scenarios | Local-control dependency, explicit confirmation and one active execution per merchant |
| Trigger controlled anomaly signals | Local-control dependency and fixed scenario ids |
| Train/activate/restore anomaly models | Local-control dependency and compatibility checks |
| Export settings/session CSV or JSON | Read endpoints; sensitive keys filtered from JSON and formula characters escaped in CSV |
| Production approvals or real financial actions | Not implemented |

## Integrity rules

- No request accepts an amount in rupees; editable money uses integer paise.
- Percentage/rate inputs are integer basis points with server-side sum/range checks.
- Stale writes are rejected with `409` version conflicts.
- Sensitive configuration keys are never returned in audit, export, diagnostics or model responses.
- LLM credentials, database credentials and Redis credentials remain backend environment-only.
- CORS is allowlisted by configuration; the app does not trust arbitrary browser origins.

These controls prepare the code for future merchant-scoped authorization but are not a substitute for it.
