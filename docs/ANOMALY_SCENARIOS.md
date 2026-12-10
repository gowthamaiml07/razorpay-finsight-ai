# Anomaly scenarios

Phase 03 injects exactly 100 deterministic anomaly ground-truth rows across five merchants. They are finite records in `dataset_anomaly_scenarios`, not a running detector and not evidence of AI verification.

| Scenario | Entity | Expected signal | Generated effect |
| --- | --- | --- | --- |
| `settlement_shortfall` | Settlement | Actual payout is lower than expected | Actual payout reduced and reconciliation discrepancy created. |
| `fee_variance` | Transaction | Processing fee is materially above deterministic baseline | Elevated fee on the linked transaction. |
| `refund_spike` | Refund cluster | Refund volume clustered into a short window | Several refunds share a compressed time window. |
| `duplicate_payment` | Transactions | Same customer/order identifiers in a short window | Paired payment records share references. |
| `stale_pending_payment` | Transaction | Authorized payment older than aging threshold | Pending transaction aged beyond the threshold. |
| `gst_variance` | Tax record | Declared taxable value diverges from linked transaction | Taxable value differs from the linked transaction value. |

## Distribution

| Merchant | Scenarios |
| --- | ---: |
| Northstar Retail | 40 |
| Aurora Lifestyle | 15 |
| Harbor Foods | 15 |
| Summit Electronics | 15 |
| Verdant Home | 15 |

## Safety and interpretation

- `actual_detected` is a dataset annotation, not a claim that Gemini or an anomaly engine detected the issue.
- Alerts are generated from the same deterministic scenario metadata so the UI has a coherent monitoring queue.
- The assistant panel remains explicitly development/not configured and never presents these as AI-verified findings.
- `scripts/validate_dataset.py` verifies that at least 100 scenarios exist, all five merchants are represented, and links are non-empty.
