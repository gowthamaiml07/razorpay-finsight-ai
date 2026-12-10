# Simulation engine

Phase 04 adds a PostgreSQL-backed simulation engine for local development. It generates labelled financial activity and writes authoritative records plus matching event rows in one transaction. No generated value is presented as live merchant data.

## Scope

- Backend package: `backend/app/services/simulation/` with `manager.py` and `operations.py`.
- FastAPI app version: `1.0.0-phase04`.
- Module-level `simulation_manager` starts and stops with the FastAPI lifespan.
- Startup never auto-generates unless `SIMULATION_ENABLE_ON_STARTUP=true`.
- Merchant context is server-controlled; clients cannot select a merchant.
- State-changing control endpoints are local-development-only.

## Architecture

- Lifecycle and queue state are stored in PostgreSQL, not process memory.
- Synchronous SQLAlchemy work is offloaded with `asyncio.to_thread` to keep the API event loop responsive.
- The operation queue claims work with `FOR UPDATE SKIP LOCKED`.
- Lifecycle transitions use PostgreSQL advisory transaction locks.
- `simulation_worker_leases` provides compare-and-acquire ownership, heartbeat renewal, stale lease recovery and explicit release.
- Operations are written to `simulation_scheduled_operations` and processed in due-at order. Retries, backoff and a circuit breaker protect the database from repeated failures.

The authoritative tables are `simulation_runs`, `simulation_scheduled_operations` and `simulation_worker_leases`. `simulation_state` carries the active run and last lifecycle error/start/stop timestamps.

## Lifecycle

| State | Meaning |
| --- | --- |
| `stopped` | No active run. |
| `starting` | Run creation and worker acquisition are in progress. |
| `running` | Operations are scheduled and processed. |
| `pausing` | No new payment operations are scheduled; in-flight work completes. |
| `paused` | Run is retained and can be resumed. |
| `stopping` | Run is closing and the lease is being released. |
| `error` | Lifecycle failed; check status and run diagnostics. |

Supported speeds and payment intervals:

| Speed | Payment interval |
| --- | --- |
| `1x` | 3-8 seconds |
| `2x` | 1.5-4 seconds |
| `5x` | 0.6-1.6 seconds |

## Generated flows

The engine can generate:

- Payment created, authorized, captured and failed.
- Refund created, processed and failed.
- Settlement created, processing, completed and failed.
- Invoice created, paid and overdue.
- Adjustment created.
- Alert and anomaly events.

All monetary amounts are integer paise. Generated financial records use `data_source=simulation`. Financial writes and their `financial_events`/`event_outbox` rows are committed together. Phase 05 drains committed outbox rows into `event_publications` after commit; `published_at` marks global publication to the replay log, not per-browser consumption.

Event names and wire fields are documented in `docs/SIMULATION_EVENT_SCHEMA.md`.

## Configuration

These settings are non-secret:

| Setting | Default |
| --- | ---: |
| `SIMULATION_ENABLE_ON_STARTUP` | `false` |
| `SIMULATION_WORKER_POLL_MS` | `250` |
| `SIMULATION_LEASE_SECONDS` | `30` |
| `SIMULATION_MAX_WORKERS` | `1` |
| `SIMULATION_MAX_OPERATIONS_PER_SECOND` | `20` |
| `SIMULATION_MAX_QUEUED_OPERATIONS` | `200` |
| `SIMULATION_MAX_RUNTIME_MINUTES` | `60` |
| `SIMULATION_MAX_TRANSACTIONS_PER_RUN` | `5000` |
| `SIMULATION_DB_RETRY_ATTEMPTS` | `3` |
| `SIMULATION_DB_RETRY_BACKOFF_SECONDS` | `0.25` |
| `SIMULATION_CIRCUIT_BREAKER_THRESHOLD` | `5` |
| `SIMULATION_CIRCUIT_BREAKER_COOLDOWN_SECONDS` | `30` |

## Frontend behavior

- Settings exposes start, pause, resume, stop, speed selection, apply speed, a development anomaly trigger, metrics and recent events.
- Dashboard, transactions and alerts sync from one shared SSE stream and refetch authoritative financial APIs after committed events or resync frames.
- Fallback polling activates only when the stream fails; no polling is used while the stream is healthy.
- Stream architecture is documented in `docs/SSE_ARCHITECTURE.md` and browser handling in `docs/FRONTEND_SYNCHRONIZATION.md`.

## Boundaries

Out of scope and unchanged in Phase 05: Gemini/RAG, AI anomaly detection, production authentication, real Razorpay integration and public deployment. SSE over HTTP is delivered in Phase 05; WebSocket transport and Redis fan-out remain out of scope.
