# Anomaly feature engineering

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Features are derived from persisted financial records in PostgreSQL. They are numeric, bounded and stable across reruns.

## Feature families

- Amount paise: transaction amount, net captured amount, refund amount and settlement payout.
- Timing: hour/day-of-week patterns, time since prior record and Asia/Kolkata cohort boundaries.
- Method: payment method share and method-specific success/failure counts.
- Lifecycle: refund, dispute-like simulation event and settlement status counts.
- Fees and tax: processing fee, fee GST, invoice tax and signed adjustment values.
- Ratios: success rate, refund rate and failure rate in integer basis points.

## Leakage control

Scenario labels and anomaly ground truth are never included as features. The observation being scored is excluded from its own baseline window. Training and inference use the same feature extraction code path in `backend/app/services/alert_features.py`.

Money stays integer paise. Normalized values used by IsolationForest are derived only inside model training/inference and are never written back as financial amounts.
