# Phase 15 simulation control center

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Engine lifecycle

The control center exposes start, pause, resume and stop through `/api/v1/simulation/*`. Authoritative state is stored in PostgreSQL and returned by `GET /api/v1/simulation/status`; the UI never derives status from a local timer.

```text
stopped / error --start--> starting --> running
running --pause--> pausing --> paused
paused --resume--> starting --> running
running | paused --stop--> stopping --> stopped
any failed operation path --> error
```

`SimulationStatusOut` additionally reports active run id, worker id, queued operations, per-entity generated counters, failures, circuit-breaker state, last error, lifecycle timestamps, supported event types, recovery status and the exact synthetic notice. Start accepts a bounded `max_transactions` and speed; pause/resume/stop require the local-control dependency.

Speed is mapped deterministically:

| Speed | Event interval |
| --- | --- |
| `1` | `5500 ms` |
| `2` | `2750 ms` |
| `5` | `1100 ms` |

Changing speed synchronizes `SimulationState`, the active run where applicable and the versioned `simulation_configurations` row. Controlled 1x/2x/5x lifecycle execution was verified by the Phase 15 E2E suite and left stopped.

## Bounded configuration

All editable values are integers. Amounts are integer paise; probabilities, distributions and rates are integer basis points where `10000 = 100%`. No floating-point arithmetic is used for money.

Validation rules include:

- `min_amount_paise <= max_amount_paise`, each within 100–10,000,000 paise.
- `payment_success_bps + payment_failure_bps + payment_pending_bps = 10000`.
- At least one unique supported payment-method target, each 0–10000 bps, summing to 10000.
- `partial_refund_min_bps <= partial_refund_max_bps`.
- `invoice_paid_bps + invoice_overdue_bps <= 10000`.
- Tax rates are integers from 0 to 5000 bps.
- `max_queued_operations` is between 20 and 2000.
- `expected_version` prevents stale writes with `409 configuration_version_conflict`.

`GET /api/v1/simulation/config` also returns `observed_payment_methods`, derived from authoritative transaction counts. Each row contains method, count, integer `observed_bps` and integer `difference_bps` against the configured target. The observed distribution is informational; it does not rewrite persisted financial records.

`POST /api/v1/simulation/config/restore` restores the full default snapshot with explicit confirmation. `POST /api/v1/simulation/circuit-breaker/reset` also requires confirmation and is used only after bounded failure recovery.

## Default configuration highlights

| Setting | Default |
| --- | --- |
| Speed | `1` |
| Amount bounds | `15000`–`950000` paise |
| Payment outcome | `9200` success / `800` failure / `0` pending bps |
| Method targets | UPI `4200`, credit card `2000`, debit card `1400`, net banking `1400`, wallet `1000` bps |
| Settlement | batch `5`, delay `8 s`, discrepancy `0` bps |
| Refunds | probability `1400` bps, full `2000` bps, partial `500`–`2500` bps, failure `500` bps |
| Invoices | probability `2000` bps, due `15 d`, paid `7500` bps, overdue `1500` bps |
| Tax | `[1800]` bps |
| Queue limit | `200` operations |

## Scenario library: 11 bounded ids

| Id | Default speed | Default operations | Purpose |
| --- | --- | --- | --- |
| `normal_business` | `1` | `12` | Balanced payments, settlements, invoices and refunds using saved config |
| `high_volume` | `5` | `24` | Short faster burst with larger still-bounded queue |
| `payment_failure_spike` | `2` | `12` | Elevated payment failure bps |
| `increased_refunds` | `2` | `12` | Higher refund probability and full-refund share |
| `settlement_delay` | `2` | `12` | Smaller payout batches with longer deterministic delay |
| `settlement_discrepancy` | `2` | `12` | Explicitly reconciled payout shortfalls |
| `overdue_invoices` | `2` | `12` | Short due dates and overdue invoice evidence |
| `unusual_amounts` | `1` | `8` | High-value payments within the bounded run |
| `fee_variance` | `2` | `12` | Controlled processing-fee variance evidence |
| `tax_data_quality_review` | `2` | `12` | Single-rate tax and invoice evidence review |
| `mixed_anomalies` | `2` | `16` | Combined payment/refund/invoice/settlement signals |

Every definition exposes `id`, `name`, `description`, `category`, `default_max_operations`, `default_speed`, `config_patch`, `supported_effects`, `expected_behavior`, `estimated_operations`, `limitations`, `confirmation_required`, `anomaly_required` and the exact synthetic notice. The live `/api/v1/simulation/scenarios` response was verified with 11 items and no missing required fields.

Queueing requires `confirm=true`, validates the saved-version snapshot, permits only one active execution per merchant, records a committed `simulation.scenario_started` event and restores the prior configuration on completion, cancellation or failure. Execution duration is bounded to 10–300 seconds and operations to 1–1000. Session/execution detail shows generated record refs and outcome counters.

## Sessions, monitor and circuit breaker

- `GET /api/v1/simulation/sessions` provides server-side paginated history with transactions, operations, events, failures, refunds, settlements, invoices, alerts, stop reason and last error.
- `GET /api/v1/simulation/sessions/{run_id}` opens one authoritative run.
- `GET /api/v1/simulation/sessions/export` streams a bounded CSV. Verified headers are `id,status,speed_multiplier,requested_by,worker_id,started_at,paused_at,resumed_at,stopped_at,generated_transactions,generated_operations,generated_events,failed_operations,generated_refunds,generated_settlements,generated_invoices,generated_alerts,stop_reason,last_error_message,synthetic_data_notice`; filename is `phase15-simulation-sessions.csv`.
- `GET /api/v1/simulation/live-monitor` backs the live panel; status/metrics refresh on bounded intervals through React Query.
- `GET /api/v1/simulation/events`, `/runs` and `/operations` expose bounded, committed records with cursor or limit controls.
- Circuit-breaker state is reported as `closed`, `open` or `half_open`. Recovery status is `healthy`, `recovering` or `cooldown`. Reset is local-only and confirmation-gated.

## Boundaries

No gateway, bank, payout provider, tax authority, email/SMS provider or Gemini service is contacted. All generated payments, refunds, settlements, invoices, alerts and anomaly scenarios are synthetic records in PostgreSQL. Events are published only after transaction commit and consumed through the existing SSE connection. The simulator was stopped at Phase 15 handoff.
