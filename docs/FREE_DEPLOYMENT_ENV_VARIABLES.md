# Free deployment env variables

Use backend/.env.render.example and frontend/.env.vercel.example as sanitized inventories. Enter real values only in the provider settings or a temporary shell used for migrations.

| Setting | Placement and value |
| --- | --- |
| DATABASE_URL | Backend and migration shell. Direct Neon PostgreSQL DSN using postgresql+psycopg and sslmode=verify-full. Use system trust with compatible libpq. |
| BACKEND_CORS_ORIGINS | Backend. Exact HTTPS frontend origin, with no trailing slash. |
| ENVIRONMENT / AUTH_COOKIE_SECURE | Backend. production / true. |
| STORAGE_BACKEND | Backend. supabase on Render and local for development. |
| SUPABASE_URL / SUPABASE_SECRET_KEY | Backend. Project HTTPS origin and the server-side secret API key. |
| SUPABASE_SERVICE_ROLE_KEY | Backend. Optional legacy service_role JWT fallback when SUPABASE_SECRET_KEY is unset. |
| SUPABASE_STORAGE_BUCKET / STORAGE_MAX_OBJECT_BYTES | Backend. finsight-private and 33554432 by default. |
| DATABASE_POOL_SIZE / DATABASE_MAX_OVERFLOW | Backend. 3 and 1. |
| DOCUMENT_MAX_PDF_PAGES | Backend. 12 in the Render profile. |
| SSE_MAX_CONNECTIONS / SSE_POLL_INTERVAL_MS | Backend. 8 and 1000 in the Render profile. |
| SIMULATION_ENABLE_ON_STARTUP / SIMULATION_MAX_WORKERS | Backend. false and 1. |
| SIMULATION_MAX_RUNTIME_MINUTES / SIMULATION_MAX_TRANSACTIONS_PER_RUN | Backend. 5 and 100. |
| GEMINI_API_KEY | Backend. Key from an eligible, unbilled project. The development key stays in place. |
| GEMINI_FREE_TIER_ONLY / GEMINI_MODEL | Backend. true and gemini-3.1-flash-lite. |
| GEMINI_EMBEDDING_MODEL | Backend. Existing gemini-embedding-001. Confirm free quota in the target account. |
| GEMINI_MAX_RETRIES / GEMINI_REQUESTS_PER_MINUTE / GEMINI_REQUESTS_PER_DAY | Backend. 1, 5 and 40 initial local caps. Confirm the provider quota and lower these values if needed. |
| PORT | Render supplies it. The entry point defaults to 10000. |
| NEXT_PUBLIC_API_BASE_URL / NEXT_PUBLIC_DIRECT_API | Vercel build. Direct API HTTPS origin and true. |

Keep provider credentials out of NEXT_PUBLIC variables.


The Render profile limits each job refill batch to 12 and caps Gemini output at 1,024 tokens using BACKGROUND_BATCH_SIZE and GEMINI_MAX_OUTPUT_TOKENS. Jobs above the in-process cap stay pending in PostgreSQL for a later refill. The app uses the official standard free-tier generation and embedding entries subject to the target project's eligibility. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing/)

The backend directory also includes scoped .env.neon.example, .env.supabase.example and .env.gemini.example templates for separate provider setup and review.

## Phase 25A.1

For the selected Phase 25A.1 profile use the exact Render HTTPS origin in BACKEND_CORS_ORIGINS. Set RAG_MAX_CANDIDATES=100. The Docker build sets FINSIGHT_STANDALONE=true and leaves NEXT_PUBLIC_DIRECT_API unset. Only the backend process receives provider credentials.
