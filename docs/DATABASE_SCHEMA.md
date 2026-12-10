# Database schema

PostgreSQL is the source of truth. Alembic migration `f5da77cdbf38_phase02_financial_schema.py` creates the financial schema from a clean database; `8c41fbcbafaf_phase03_dataset_metadata.py` adds Phase 03 dataset metadata and performance indexes; `1e0d27128472_phase04_simulation_engine.py` adds Phase 04 simulation engine state and event sequencing; `2f6a9b1c4d80_phase05_event_publications.py` adds the SSE replay/publication log.

## Table groups

- Identity and context: `merchants`, `users`, `merchant_settings`.
- Payments: `transactions`, `refunds`.
- Settlements: `settlements`, `settlement_items`, `settlement_adjustments`.
- Billing and tax: `invoices`, `invoice_items`, `tax_records`.
- Reconciliation: `reconciliation_runs`, `reconciliation_items`.
- Events: `financial_events`, `event_outbox`, `event_publications`, `simulation_state`.
- Simulation engine: `simulation_runs`, `simulation_scheduled_operations`, `simulation_worker_leases`.
- Intelligence: `documents`, `document_chunks`, `ai_conversations`, `ai_messages`, `ai_citations`.
- Operations: `alerts`, `reports`.
- Dataset metadata: `dataset_runs`, `dataset_anomaly_scenarios`.

## Phase 03 additions

- `dataset_runs` stores run key, seed, anchor date, merchant list, status and final counts.
- `dataset_anomaly_scenarios` stores deterministic anomaly ground truth and links to `dataset_runs.run_key`.
- Added indexes: `ix_transactions_merchant_captured`, `ix_refunds_merchant_status_processed`, `ix_settlement_adjustments_merchant_created`.
- Synthetic generation adds roughly 25,000 transactions, 1,500 refunds, 500 settlements, 2,000 invoices and 150 adjustments. Exact final counts are in `docs/DATASET_VALIDATION_REPORT.md`.

## Phase 04 additions

- `simulation_runs` stores merchant-scoped run status, speed, limits, generated counters, heartbeat, errors and stop reason.
- `simulation_scheduled_operations` stores the merchant-scoped operation queue with due time, priority, attempts, lock owner and payload.
- `simulation_worker_leases` stores one lease per merchant with worker identity, heartbeat and expiry for CAS acquire, stale recovery and release.
- `simulation_state` gains `active_run_id`, `last_error_message`, `last_started_at` and `last_stopped_at`.
- `financial_events` and `event_outbox` gain `sequence_number`, `schema_version` and `simulation_run_id`; PostgreSQL sequence `simulation_event_sequence` supplies event ordering.
- Historical 27,307 events were backfilled with matching `financial_events`/`event_outbox` sequence numbers.
- Enum values `starting`, `pausing`, `stopping` and `error` were added to `simulation_state_status`.
- Phase 05 drains committed outbox rows into `event_publications`; `published_at` marks global publication to the replay log, not per-browser consumption.

## Phase 05 additions

- `event_publications` stores one immutable replay row per committed outbox event with merchant scope, event ID/type, entity ID, payload, schema version, simulation run ID, occurrence time, publication sequence and publication time.
- `event_publications_publication_sequence_seq1` allocates the browser-facing cursor from a single committed-outbox drainer; it is distinct from the pre-commit `simulation_event_sequence`.
- Historical 30,750 committed outbox rows were backfilled with contiguous publication sequences.
- Replay indexes cover merchant/cursor lookup and event-type filtering; the development database was never reset or dropped.

## Conventions

- Every merchant-owned table has `merchant_id`.
- All monetary values are integer paise stored as `BIGINT`; no floating-point money columns exist.
- Timestamps are stored in UTC with timezone information. The frontend displays dates in Asia/Kolkata.
- Status values use explicit enums and transition maps in `backend/app/core/enums.py`.
- Stable string identifiers are generated with `new_id()` or supplied by deterministic seed records.
- List APIs filter, sort and paginate server-side through merchant-scoped repositories.

## Seeded records

`scripts/seed_database.py` is idempotent. Running it on a fresh database creates 48 transactions, 6 settlements, 7 refunds, 12 invoices, 96 tax records, 3 alerts, reconciliation rows, 4 reports, financial events and simulation state. Re-running it does not duplicate records.

The seeded dashboard totals over the trailing 365 days are:

- Gross sales: `11,020,000` paise
- Expected payout: `10,829,943` paise
- Actual payout: `10,828,193` paise
- Settlement difference: `-1,750` paise
- Settled transaction count: 42
- Settlement cycles: 6

## Test database lifecycle

`backend/tests/conftest.py` derives a temporary database name from the configured PostgreSQL connection, runs Alembic against it, seeds it, overrides the FastAPI database dependency and drops only that temporary database after the session. The development `finsight_ai` database is never reset, truncated or dropped by tests.
