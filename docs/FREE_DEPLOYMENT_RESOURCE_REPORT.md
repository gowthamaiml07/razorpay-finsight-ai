# Free deployment resource report

| Resource | Observed local measurement | Free-plan interpretation |
| --- | --- | --- |
| Running Windows backend | 16,764,928 bytes resident and 549,670,912 private bytes at one sample | This is a Windows process sample. Linux peak and Render 512 MB compatibility remain unverified. |
| Development PostgreSQL 17 | 1,493,440,179 bytes | Exceeds the documented 1 GB Neon allowance for a full copy. Estimate the fresh synthetic seed separately. |
| Uploads | 224 files, 2,308,399 bytes | Well below the indicated Supabase storage limit at this snapshot. |
| Reports | 55 files, 179,457 bytes | Combined local file snapshot totals 2,487,856 bytes. Growth and egress require separate checks. |

Docker was unavailable on this workstation. Constrained Docker verification must include OCR and report generation. The Render profile caps PDF pages, simulation runtime, database pooling, stream connections and provider request budgets. [Render memory tier](https://render.com/docs/compute-plans) · [Neon free storage](https://neon.com/blog/neon-free-plan-1-gb-per-project) · [Supabase storage](https://supabase.com/docs/guides/storage/pricing)


A cold import of the prepared backend on Windows used 192,425,984 resident bytes and 537,600,000 private bytes. This import did not run OCR, concurrent traffic or remote storage. WSL has no installed distribution. The Docker image and Linux memory ceiling remain unverified.

## Phase 25A.1

The disposable Phase 25A.1 database occupied 40,597,171 bytes including indexes. Windows backend import working set fell by 30,838,784 bytes and private commitment fell by 31,514,624 bytes. See the [seed report](FREE_DEPLOYMENT_CLOUD_SEED_REPORT.md) and [memory verification](FREE_DEPLOYMENT_MEMORY_OPTIMIZATION.md).
