# Reduced synthetic cloud dataset

The existing deterministic generator populated one synthetic demo merchant over a 12-month history. The isolated run migrated a disposable local PostgreSQL database, ran the seed twice and passed 23 of 23 financial checks. The seed command confirmed the existing run on the second invocation. The harness dropped its disposable database after measurement.

| Record | Count |
| --- | ---: |
| Transactions | 8,000 |
| Settlements | 157 |
| Settlement items | 6,747 |
| Refunds | 480 |
| Invoices | 600 |
| Adjustments | 40 |
| Anomaly scenarios | 30 |
| Alerts | 45 |
| Tax records | 14,094 |
| Reconciliation runs | 157 |
| Synthetic documents | 10 |
| Generator document chunks | 20 |

PostgreSQL reported 40,597,171 bytes (38.7 MiB), including tables and indexes. The per-table heap and index breakdown and total are in [database size manifest](../data/manifests/phase25a1_database_sizes.json). [Financial validator output](../data/manifests/validation_report_phase25a1.json)

Reviewed synthetic document evidence is indexed for keyword retrieval, with source and page metadata. The seed makes zero embedding calls and creates zero vector rows. Gemini embeddings for this corpus require a separate provider-backed run. Neon documents a 1 GB Free storage allowance per project. Measure the actual Neon database and monitor growth after provisioning. [Neon free storage announcement](https://neon.com/blog/neon-free-plan-1-gb-per-project)

Run `backend/.venv/Scripts/python.exe scripts/verify_cloud_seed.py` to repeat the isolated test. For the idempotent cloud command and required Supabase environment, see [Neon setup](FREE_DEPLOYMENT_NEON.md).
