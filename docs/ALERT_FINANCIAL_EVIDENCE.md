# Alert financial evidence

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 evidence rows are persisted at detection time and link an alert or anomaly to authoritative records. The browser renders these references; it does not recompute or invent financial values.

## Evidence sources

- Transactions: amount, fee, GST, status, captured/settlement/refund links.
- Settlements: payout, discrepancy, deduction, adjustment and item totals.
- Refunds: amount, status, processed timing and settlement deduction.
- Invoices: billed/collected/outstanding values, due date and allocation links.
- Tax: processing-fee GST, invoice GST, component values and signed adjustments.
- Simulation events: committed outbox events with sequence and entity references.

## Integrity rules

- All monetary evidence is integer paise; rates are integer basis points.
- Evidence retains UTC timestamps and displays Asia/Kolkata time.
- Each row stores source type, source ID, label and a deterministic fact string.
- Lifecycle actions append events but never alter the source financial record.
- Missing evidence is shown as missing rather than inferred.
- CSV export carries the exact synthetic-data notice and reflects the current filtered query.
