# Synthetic dataset generation

Phase 03 adds a deterministic, synthetic PostgreSQL dataset for performance and integration testing. It is not live merchant data, not Razorpay data, and not produced by the simulation engine.

## Guarantees

- Stable seed: `20261124`
- Stable run key: `finsight-phase03-v1`
- Deterministic IDs prefixed with `gen-`
- 12 months of history relative to the anchor date
- Integer-paise money only
- Merchant ownership on every financial row
- No constraints or triggers disabled during generation
- No destructive reset, truncate, or delete of user-created records

## Commands

Run from the repository root:

```bash
backend/.venv/Scripts/python scripts/generate_dataset.py --dry-run
backend/.venv/Scripts/python scripts/generate_dataset.py
backend/.venv/Scripts/python scripts/validate_dataset.py
backend/.venv/Scripts/python scripts/dataset_statistics.py
```

To replace only previously generated records:

```bash
backend/.venv/Scripts/python scripts/generate_dataset.py --replace-generated --yes
```

`--replace-generated --yes` deletes only rows whose IDs start with `gen-`, generated anomaly scenarios for the run key, and generated PDF files under `storage/synthetic/`. It never drops the database, truncates tables, or removes seed/user records.

## Target distribution

| Merchant | Transactions | Settlements | Refunds | Invoices | Adjustments | Anomalies | Alerts | Documents |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Northstar Retail | 12,000 | 200 | 720 | 800 | 50 | 40 | 60 | 10 |
| Aurora Lifestyle | 3,250 | 75 | 195 | 300 | 25 | 15 | 22 | 10 |
| Harbor Foods | 3,250 | 75 | 195 | 300 | 25 | 15 | 22 | 10 |
| Summit Electronics | 3,250 | 75 | 195 | 300 | 25 | 15 | 23 | 10 |
| Verdant Home | 3,250 | 75 | 195 | 300 | 25 | 15 | 23 | 10 |
| **Total** | **25,000** | **500** | **1,500** | **2,000** | **150** | **100** | **150** | **50** |

Actual table counts after generation include preserved Phase 02 seed rows and are recorded in `data/manifests/dataset_manifest.json`.

## Outputs

- `data/manifests/dataset_manifest.json`: run metadata, inserted counts and final table counts.
- `data/manifests/validation_report.json`: financial and structural integrity checks.
- `storage/synthetic/*.pdf`: minimal generated PDF files with matching checksums.
- `dataset_runs` and `dataset_anomaly_scenarios`: generation metadata and anomaly ground truth.

## Safety

The generator is idempotent: re-running inserts only missing deterministic IDs. Dry-run builds the full dataset, validates the write path, and rolls back without writing manifests or PDF files. The local development database `finsight_ai` is never dropped.
