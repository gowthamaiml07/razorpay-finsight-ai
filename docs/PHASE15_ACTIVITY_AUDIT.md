# Phase 15 activity and audit

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Audit record

Every real preference or simulation-configuration change writes a merchant-scoped `configuration_audit_events` row. One row is stored per changed field so the activity page can show an exact old/new diff without exposing secrets.

Each row contains:

| Field | Meaning |
| --- | --- |
| `id` | Stable audit event identifier |
| `merchant_id` | Server-controlled demo merchant; never accepted from the browser |
| `category` | `general`, `merchant`, `appearance`, `financial`, `notifications`, `reports`, `anomaly-detection` or `simulation` |
| `field` | Dotted field path, for example `financial.amount_format` or `simulation.payment_success_bps` |
| `previous_value` | Safe JSON value before the change, or `null` when absent |
| `new_value` | Safe JSON value after the change, or `null` when removed |
| `actor` | `local_demo` in the prototype |
| `source` | `settings_api`, `restore_defaults`, `simulation_api` or `scenario_worker` |
| `configuration_version` | Version of the merchant settings/config after the change |
| `created_at` | UTC timestamp; rendered in Asia/Kolkata |

No-op updates do not create audit rows or increment versions. A stale `expected_version` fails before any row is written.

## Safe-value policy

`_safe_value` is applied to both sides of every diff and to settings exports:

- Keys containing `key`, `password`, `secret`, `token` or `credential` are omitted.
- String values longer than 1000 characters are truncated.
- Nested dictionaries and lists are recursively filtered.
- Database URLs, Redis URLs and `GEMINI_API_KEY` are never persisted in these fields or returned by Phase 15 routes.

## Sources and event correspondence

| Source | Trigger | Published event |
| --- | --- | --- |
| `settings_api` | `PATCH /api/v1/settings/{category}` | `settings.updated`; `notification.preferences_updated` for notification-category changes |
| `restore_defaults` | `POST /api/v1/settings/restore-defaults` | `settings.updated` when a field actually changes |
| `simulation_api` | config patch, restore, speed change, circuit-breaker reset | `simulation.config_updated` and the relevant lifecycle event |
| `scenario_worker` | scenario start/finish/cancel/failure | `simulation.scenario_started`, `simulation.scenario_completed` or `simulation.scenario_failed` |
| model-management API | train/activate/restore | `model.status_updated` |

Events are written to the committed outbox and published only after their database transaction commits. The browser receives them on the existing single SSE stream; the event payload is an invalidation signal and never replaces authoritative query data.

## Activity explorer

`GET /api/v1/settings/activity` supports `page`, `page_size`, `category`, `start_date` and `end_date`. Results are ordered newest first and bounded to 200 rows per page. `GET /api/v1/settings/activity/{change_id}` opens one merchant-scoped row. Unknown ids and cross-merchant ids return the standardized not-found error.

The `/settings?view=activity` panel exposes filters, pagination, safe diffs, source badges and event context. URL view state is preserved while React Query refetches. Opening a row does not replay or revert a change; restore operations are separate, confirmation-gated actions that create their own audit trail.

## Retention and limits

Phase 15 does not add automatic deletion. Activity rows remain in PostgreSQL with the same operational lifecycle as other merchant records. The prototype records only settings/configuration changes; it is not a general authentication, authorization or regulatory audit log. Production-grade actor identity, tamper evidence, export signing and retention policies are out of scope.
