# Free deployment neon

Create a dedicated Neon project and a database named finsight_cloud_demo. Use the direct endpoint with TLS verification and the system CA chain. Replace the URL driver prefix with postgresql+psycopg. Keep the direct endpoint for migration and session startup options. The runtime already checks connection liveness before checkout and caps the application pool at four connections. Remote TLS and suspension recovery still need a live check.

Export DATABASE_URL from a secret store with the dedicated database path and `sslmode=verify-full`. Set `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` and `SUPABASE_STORAGE_BUCKET=finsight-private` from the same provider configuration used on Render. Then run from this repository.

```powershell
Push-Location backend
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m alembic current
Pop-Location
backend/.venv/Scripts/python.exe scripts/seed_cloud_demo.py --database finsight_cloud_demo
```

The current Alembic chain stores embeddings in JSONB and the local database has no vector extension installed. Neon supports pgvector as an optional extension, and the application currently uses its Python cosine fallback.

The reduced deterministic seed produced 8,000 transactions and 10 reviewed synthetic documents and occupied 40,597,171 bytes including indexes. It adds one password-prompted viewer on the named Neon target and retains the existing run on repeated execution. The development database is 1,493,440,179 bytes and remains local. [Neon current allowance](https://neon.com/blog/neon-free-plan-1-gb-per-project) · [Neon connection guide](https://neon.com/docs/connect/connect-from-any-app)


The seed target guard was exercised locally and rejected finsight_ai before opening a database connection. No Neon seed was executed.
