# Alert rule engine

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 ships 12 seeded rules with `rule_version="phase14-v1"`. Rules are merchant-scoped and cover settlement discrepancy, processing-fee variance, failed-payment spikes, refund rate, refund aging, overdue invoices, invoice credit notes, GST component variance, data-quality gaps, tax reconciliation variance, simulation anomalies and high-value payments.

## Evaluation

A rule observes an authoritative PostgreSQL entity over a defined window, applies a deterministic operator (`gte`, `lte`, `gt`, `lt`, `eq`, `neq`) to an integer paise/count/bps feature, and emits a severity. Thresholds are integers; no floating-point money arithmetic is used.

Each execution stores:

- `execution_id` and `trigger_type`
- rule ID/version and `calculation_version`
- records evaluated, alerts created/updated, errors
- UTC timestamp and bounded request limits

Rule patches create a version snapshot. `restore` returns the seeded defaults. `test` runs a bounded preview; it never creates a new financial record or claims detection certainty.

## Cooldown and history

Findings are suppressed during the rule's cooldown when the same alert was recently observed. Suppressed occurrences publish an update event but do not create duplicate notifications. Lifecycle history remains append-only; reviewers can acknowledge, review, resolve, dismiss and reopen without mutating the underlying financial record.
