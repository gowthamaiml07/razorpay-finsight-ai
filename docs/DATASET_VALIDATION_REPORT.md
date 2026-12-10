# Dataset validation report

Validation was run against the development PostgreSQL database after the final deterministic generation. The Phase 02 seed rows were preserved.

## Commands executed

```text
backend/.venv/Scripts/python scripts/generate_dataset.py --dry-run
backend/.venv/Scripts/python scripts/generate_dataset.py --replace-generated --yes
backend/.venv/Scripts/python scripts/validate_dataset.py
backend/.venv/Scripts/python scripts/dataset_statistics.py
```

## Generation result

```text
run_key=finsight-phase03-v1
seed=20261124
anchor_date=2026-11-24T12:00:00+00:00
merchants=5
transactions=25048
refunds=1507
settlements=502
settlement_items=21081
settlement_adjustments=153
invoices=2012
invoice_items=4024
tax_records=44174
alerts=153
documents=50
document_chunks=100
financial_events=27307
event_outbox=27307
reconciliation_runs=502
reconciliation_items=502
reports=24
dataset_anomaly_scenarios=100
```

Counts include preserved Phase 02 seed rows. Generated-only inserted counts are in `data/manifests/dataset_manifest.json`.

## Validation result

```text
validation_passed=true
PASS minimum:merchants
PASS minimum:transactions
PASS minimum:settlements
PASS minimum:refunds
PASS minimum:invoices
PASS minimum:settlement_adjustments
PASS minimum:anomalies
PASS minimum:alerts
PASS minimum:documents
PASS merchant:distribution
PASS history:12_months
PASS financial:settlement_equation
PASS financial:settlement_item_net
PASS financial:invoice_total
PASS financial:invoice_item_total
PASS financial:tax_components
PASS financial:refund_bounds
PASS financial:settlement_item_sums
PASS financial:reconciliation_differences
PASS labeling:synthetic_source
PASS anomalies:ground_truth
PASS documents:checksums
PASS isolation:merchant_fk
```

The first validation run failed only on `minimum:settlement_adjustments` because the initial probability-based rule produced 57 adjustments. The generator was changed to use each merchant's deterministic `adjustment_count`, the dataset was regenerated with `--replace-generated --yes`, and the final run passed with 153 total adjustments.

## Files

- `data/manifests/dataset_manifest.json`
- `data/manifests/validation_report.json`

Automated browser checks cannot visually inspect screenshots. A human visual review of the captured desktop and mobile screenshots is still recommended.
