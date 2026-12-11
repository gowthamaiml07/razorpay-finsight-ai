# Neon database setup

Phase 25C uses project `finsight-ai`, branch `production` and the direct Singapore endpoint supplied by the operator. The database is `neondb` and the migration role is `neondb_owner`. Keep Neon connection pooling off for this setup. The commands verify the endpoint region, certificate, database and role before use.

On Windows, paste the direct connection string into `DATABASE_URL=` in the Git-ignored `backend/.env.neon.local`. Leave `backend/.env` for the local application. From the repository root, run these sequentially.

```powershell
backend/.venv/Scripts/python.exe scripts/run_phase25c_neon.py check
backend/.venv/Scripts/python.exe scripts/run_phase25c_neon.py migrate
backend/.venv/Scripts/python.exe scripts/run_phase25c_neon.py seed-verify
```

The runner sets certificate verification to `verify-full` with the local CA bundle and requires channel binding. It supplies the database URL only to child processes that need it. The seed command runs the existing reduced generator twice, validates the result and writes ignored JSON reports under `data/manifests`.

## Render handoff

When Render setup is authorized, enter `DATABASE_URL` in the backend secret store. Use the direct Neon endpoint and the `postgresql+psycopg` driver prefix. Set the connection query parameters to `sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt&channel_binding=require`. The Render profile uses `DATABASE_POOL_SIZE=3`, `DATABASE_MAX_OVERFLOW=1` and connection liveness checks. Keep the URL out of frontend settings and build arguments. [Render configuration](FREE_DEPLOYMENT_RENDER.md) · [Neon connection guide](https://neon.com/docs/connect/connect-from-any-app)

## Supabase handoff

Phase 25C seeded reviewed document records and keyword evidence. Phase 25D published all ten synthetic PDFs to the private `finsight-private` bucket and verified the persisted Neon mappings, checksums and authorized file access. The source PDFs remain in the ignored `storage/synthetic/phase25c-neondb/` directory. Demo viewer provisioning remains part of the deployment handoff. [Supabase verification](FREE_DEPLOYMENT_SUPABASE.md)

The application currently stores embeddings as JSONB. The pgvector compatibility probe tests a real distance query inside a rolled-back transaction. Keyword evidence stays review-only, and the seed makes zero Gemini embedding calls.

## Phase 25C verification results

- Certificate-verified TLS to the direct Singapore endpoint passed. PostgreSQL returned database `neondb` and role `neondb_owner`. Alembic reached `a22b1c2d3e4f`.
- The seed produced 8,000 transactions, 157 settlements, 480 refunds, 600 invoices, 10 accepted synthetic document records and 10 keyword evidence chunks. The second invocation retained the counts and run markers.
- All 23 financial integrity checks passed. Keyword scoring, merchant isolation, and exclusion of untrusted evidence from verified-only retrieval passed.
- PostgreSQL reported 40,910,848 bytes (39.0 MiB), including indexes. This is below the 500 MB dataset budget. Neon documents 1 GB of storage per Free project. [Neon Free storage](https://neon.com/blog/neon-free-plan-1-gb-per-project)
- pgvector 0.8.7 accepted a vector distance query. The probe rolled back the extension setup, and the dataset contains zero embedding rows.
- The reports `data/manifests/validation_report_phase25c.json` and `data/manifests/phase25c_neon_verification.json` contain the financial checks and per-table storage measurements. Git ignores the reports and the saved connection file.

**PHASE 25C COMPLETE — READY FOR SUPABASE STORAGE SETUP.**
