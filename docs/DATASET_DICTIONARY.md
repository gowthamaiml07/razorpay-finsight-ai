# Dataset dictionary

Phase 03 extends the Phase 02 schema without replacing it. All generated financial records are merchant-scoped, integer-paise based, UTC-stored and labelled `data_source = synthetic` where the column exists.

## Generation metadata

### `dataset_runs`

| Column | Meaning |
| --- | --- |
| `run_key` | Stable identifier for a generated dataset version. |
| `seed` | Deterministic RNG seed. |
| `anchor_date` | Date from which the 12-month history is derived. |
| `merchant_ids` | Merchants included in the run. |
| `status` | `running` or `completed`. |
| `counts` | Final per-table counts. |

### `dataset_anomaly_scenarios`

Ground truth for injected anomalies. Each row records `scenario_type`, `entity_type`, `entity_id`, `expected_signal`, `expected_amount_paise`, `actual_detected` and JSON `details`. These rows document the dataset; they are not a detection engine.

## Financial tables

- `transactions`: payment records with `amount_paise`, `fee_paise`, `gst_paise`, status, method, captured timestamp and source label.
- `refunds`: linked to a transaction by `transaction_id` and `merchant_id`; never exceeds the original captured amount.
- `settlements`: daily cycle aggregates with gross, refunds, fees, GST, signed adjustments, expected payout and actual payout.
- `settlement_items`: transaction-level contributions to a settlement.
- `settlement_adjustments`: chargebacks, fee corrections, rounding, holds and releases.
- `invoices` / `invoice_items`: GST invoices with deterministic line items and totals.
- `tax_records`: merchant sales, processing-fee and invoice GST with `YYYY-MM` periods.

## Operational tables

- `alerts`: synthetic risk and compliance alerts tied to anomaly scenarios or routine conditions.
- `reconciliation_runs` / `reconciliation_items`: expected, actual and difference amounts; discrepancies are tied to intentional settlement shortfalls.
- `financial_events` / `event_outbox`: committed event history for the future SSE layer. Phase 03 does not stream or drain them.
- `documents` / `document_chunks`: generated PDF metadata and deterministic text chunks. No extraction or embeddings are performed.
- `reports`: catalog records for monthly report types.
- `simulation_state` / `merchant_settings`: one stopped simulation state and one settings row per merchant.

## Identifiers

Generated IDs begin with `gen-` and include a merchant sequence and row sequence. Stable ID prefixes make replacement safe and auditable:

- `gen-run-...`, `gen-txn-...`, `gen-refund-...`, `gen-settlement-...`
- `gen-invoice-...`, `gen-tax-...`, `gen-alert-...`, `gen-doc-...`
- `gen-anomaly-...`, `gen-recon-...`, `gen-event-...`

## Date conventions

Storage is UTC with timezone. Display is Asia/Kolkata. Named frontend ranges map to `today`, `7d`, `30d`, `90d` and `365d`; `today` starts at Asia/Kolkata midnight on the backend.
