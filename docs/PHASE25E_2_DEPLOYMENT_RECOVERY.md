# Phase 25E.2 Render deployment recovery

## Evidence from the failed deploy

The supplied Render excerpt confirms that nginx started and Render detected port 10000. A PostgreSQL connection to the direct Neon endpoint over IPv6 failed with a network-unreachable error. The `/ready` check failed during the deployment window. SQLAlchemy’s `e3q8` link identifies a driver-level operational error and cannot establish which addresses were attempted or why other attempts failed. Complete Render logs and a Render runtime shell were unavailable. Render-side IPv4 reachability, cold-start latency and trust-store behavior remain unverified.

From Windows, the direct and pooled Neon hostnames each resolved to three A and three AAAA records. TCP 5432 connected to all sampled addresses in both families. Direct Neon passed `verify-full` TLS, required channel binding, database identity and the existing 30-second PostgreSQL statement-timeout option. The pooled Neon endpoint returned an unsupported startup-parameter error for that option. The Windows libpq system trust mode failed certificate validation. The verified CA bundle worked. The container now uses its explicit Debian CA bundle so the trust source is defined. These Windows results describe this network and trust store. [Render outbound network ranges](https://render.com/docs/outbound-ip-addresses) · [libpq connection parameters](https://www.postgresql.org/docs/17/libpq-connect.html)

## Connectivity and readiness change

- `DATABASE_IPV4_ONLY=true` instructs each new production database connection to resolve current A records and try up to two IPv4 addresses. libpq retains the original Neon hostname for certificate verification and SNI. DNS is resolved again for the next physical connection. No resolved addresses are stored in the application configuration.
- Keep the direct endpoint with SQLAlchemy pre-ping, pool size 3 and overflow 1. Using PgBouncer transaction pooling would change the application’s startup-parameter behavior. Migrations also stay on the direct endpoint.
- Render uses a 4-second connection timeout per address and a 3-second pool checkout timeout. The launcher checks the database up to three times with one- and two-second retry delays before starting Uvicorn. It logs fixed error categories and omits raw driver details. Production readiness requires a query against the expected database and a populated Alembic version table.
- Dynamic port binding, the single Uvicorn worker, the secure cookie and CSRF controls, and the stopped-by-default simulator remain in the deployment profile.

## Exact Render changes and manual redeploy

1. Rotate the exposed Neon password, Supabase secret key and Gemini API key. Replace the corresponding Render secrets and update the ignored local copies you intend to keep. Keep Auto-Deploy off.
2. After explicit approval, push the corrected commit to private `main` with a normal fast-forward push. Confirm the commit shown in Render.
3. In the existing Free Docker Web Service, set `DATABASE_IPV4_ONLY=true`, `DATABASE_CONNECT_TIMEOUT_SECONDS=4` and `DATABASE_POOL_TIMEOUT_SECONDS=3`. Keep `DATABASE_POOL_SIZE=3` and `DATABASE_MAX_OVERFLOW=1`.
4. Use the direct Neon `DATABASE_URL` with the `postgresql+psycopg` scheme, the original Neon hostname, and `sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt&channel_binding=require`. Use the newly rotated password. Keep `BACKEND_CORS_ORIGINS=https://razorpay-finsight-ai.onrender.com` and `AUTH_COOKIE_SECURE=true`.
5. Keep `./Dockerfile.same-origin`, health path `/ready`, Render-assigned `PORT`, and `SIMULATION_ENABLE_ON_STARTUP=false`. Use `SUPABASE_SECRET_KEY` for the private bucket and the rotated `GEMINI_API_KEY` for the intended unbilled project.
6. Once redeployment is authorized, deploy the corrected commit from Render. Check the build and startup logs for the database check results, confirm `/ready` returns 200, then verify sign-in, SSE, uploads and downloads. Record cold-start behavior and Linux memory under load.

If the rollout fails, keep Auto-Deploy off and retain the sanitized logs. Roll back in Render only if a known healthy revision exists. The first failed revision is not a healthy rollback point. The fix makes no schema changes and requires no data restore.

## Verification

The corrected IPv4 SQLAlchemy path reached Neon from Windows using a trusted CA bundle and verified schema identity. The reduced seed counts were unchanged and the simulator remained stopped. All 23 financial checks passed. All ten Supabase PDFs still matched their Neon SHA-256 checksums and anonymous object requests were denied. These cloud checks were read-only.

The full backend suite passed 377 tests, including DNS address selection, hostname and TLS preservation, bounded startup retry, readiness and authentication regressions. Frontend ESLint, TypeScript, 198 unit tests and the standalone production build passed. Docker and WSL were unavailable. The complete Render logs, Render-side IPv4/TLS and readiness, and the combined Linux peak memory under the 512 MiB limit remain open.
