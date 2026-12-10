# Simulation event schema

Phase 04 writes generated events to `financial_events` and mirrors them in `event_outbox`. Phase 05 drains committed outbox rows into `event_publications`, which is the replay/streaming source of truth. No SSE frame is emitted before the financial transaction commits.

## Fields

| Field | Type | Notes |
| --- | --- | --- |
| `event_id` | string | Stable identifier for the event. |
| `event_type` | string | One of the event types below. |
| `merchant_id` | string | Server-controlled merchant scope. |
| `occurred_at` | UTC datetime | Event occurrence time; display defaults to Asia/Kolkata. |
| `entity_id` | string | Identifier of the financial entity involved. |
| `sequence_number` | integer | Value from PostgreSQL sequence `simulation_event_sequence`. |
| `schema_version` | string | Event payload schema version. |
| `simulation_run_id` | string or null | Run that produced the event; null for non-simulation events. |
| `payload` | JSON | Deterministic event details. Monetary values are integer paise. |

`event_outbox` mirrors `sequence_number`, `schema_version` and `simulation_run_id`; `published_at` is set after the dispatcher commits the corresponding `event_publications` row.

Alembic revision `1e0d27128472_phase04_simulation_engine` extended `financial_events` and `event_outbox` with the three sequencing fields and added PostgreSQL sequence `simulation_event_sequence`. The 27,307 historical events were backfilled with matching `financial_events`/`event_outbox` sequence numbers. Phase 05 revision `2f6a9b1c4d80_phase05_event_publications` backfilled 30,750 committed outbox rows with public replay cursors from `event_publications_publication_sequence_seq1`.

## Event catalog

Lifecycle:

- `simulation.started`
- `simulation.paused`
- `simulation.resumed`
- `simulation.stopped`
- `simulation.speed_changed`

Payments:

- `payment.created`
- `payment.authorized`
- `payment.captured`
- `payment.failed`

Refunds:

- `refund.created`
- `refund.processed`
- `refund.failed`

Settlements:

- `settlement.created`
- `settlement.processing`
- `settlement.completed`
- `settlement.failed`

Invoices and operations:

- `invoice.created`
- `invoice.paid`
- `invoice.overdue`
- `adjustment.created`
- `alert.created`
- `anomaly.generated`

## Integrity rules

- Financial records and their events are committed in the same transaction.
- All amounts in payloads are integer paise; floating-point money is not used.
- Generated records use `data_source=simulation`.
- `sequence_number` provides a stable order for current and future event consumers.
- `anomaly.generated` is deterministic simulation output, not AI-verified detection.
- The Phase 05 SSE wire frame adds `publication_sequence`, `event_sequence`, `sequence_number`, `schema_version`, `data_mode` and the serialized payload on top of these committed fields.
