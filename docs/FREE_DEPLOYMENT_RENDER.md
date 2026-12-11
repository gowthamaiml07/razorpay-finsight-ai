# Free deployment render

## Service settings

| Render setting | Value |
| --- | --- |
| Service type and plan | Web Service, Free |
| Repository and branch | Private FinSight repository, `main` |
| Runtime | Docker |
| Root Directory | Leave blank to use the repository root |
| Dockerfile Path | `./Dockerfile.same-origin` |
| Docker build context | Repository root (`.`) |
| Docker command | Leave blank to use the image CMD |
| Health Check Path | `/ready` |
| Auto-Deploy | Off |

`render.yaml` supplies the fixed values. When configuring the service manually, copy the fixed settings from the [Render environment template](../backend/.env.render.example). Supply these values in the Render backend environment:

- `DATABASE_URL` uses the direct Neon URL with the `postgresql+psycopg` scheme and `sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt&channel_binding=require`. Keep the original Neon hostname and URL-encoded credential fields. Do not include `hostaddr` in the URL.
- `BACKEND_CORS_ORIGINS` is the exact public `https://<service>.onrender.com` origin without a trailing slash.
- `SUPABASE_URL` is the HTTPS project origin and `SUPABASE_SECRET_KEY` is the server-side key. The fixed bucket is `finsight-private`.
- `GEMINI_API_KEY` enables live Gemini requests with the configured free-tier model. The application can start with deterministic fallback when this key is absent.

Render provides `PORT`. nginx listens there and sends API requests to FastAPI on loopback 8010 and page requests to Next.js on loopback 3000. The image runs as a non-root user with one Uvicorn worker. `/ready` checks PostgreSQL availability and `/health` reports process health. Neon already has the Phase 25C migration and dataset, and Supabase already contains the Phase 25D PDFs. [Render port binding](https://render.com/docs/web-services#port-binding) · [Render health checks](https://render.com/docs/health-checks)

Local Linux image commands when Docker is available

```sh
docker build -f Dockerfile.same-origin -t finsight:25a1 .
docker run --name finsight-25a1 --memory=512m --memory-swap=512m --cpus=0.1 --env-file /secure/path/finsight-render.env -p 127.0.0.1:10000:10000 finsight:25a1
docker stats --no-stream finsight-25a1
docker exec finsight-25a1 cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
docker inspect --format '{{.State.OOMKilled}}' finsight-25a1
```

Measure idle startup, uploads, PDF rendering/OCR, report exports, RAG and concurrent SSE under the cap. Render Free can sleep and discard its local filesystem. Provider quota and outbound traffic limits apply. Confirm that the account cannot incur overages before enabling network workloads. [Render Free conditions](https://render.com/docs/free) · [Compute plans](https://render.com/docs/compute-plans)

## Verification limits

The standalone Next.js production build and Windows loopback smoke passed. Tests exercised the generated nginx port and routing, the single-origin HTTPS cookie and CSRF flow, stored file access and the mock Supabase headers. Docker and WSL were unavailable, so the Linux image, non-root nginx runtime and combined 512 MiB workload remain unverified. Hosted checks must cover cold start, secure login/logout, SSE reconnect/replay, uploads and report downloads over the real Render ingress. Provision the cloud demo viewer before hosted sign-in verification.

## Phase 25E.2 recovery

The failed deploy reached nginx on port 10000, but the reported Neon IPv6 connection failed with a network-unreachable error and `/ready` did not pass. The available deploy excerpt does not identify what happened to any IPv4 attempts. Keep the direct Neon endpoint. It accepted the application's startup statement timeout in the read-only verification. The pooled endpoint rejected that startup parameter.

For an existing manually configured service, add `DATABASE_IPV4_ONLY=true`, `DATABASE_CONNECT_TIMEOUT_SECONDS=4` and `DATABASE_POOL_TIMEOUT_SECONDS=3`. Keep the pool at three plus one overflow. The application resolves A records for each new physical connection and supplies their addresses to libpq while retaining the Neon hostname for TLS and SNI. Before launching the API the process makes at most three database checks. Readiness continues to fail while the expected database or its Alembic schema is unavailable.

Keep `BACKEND_CORS_ORIGINS=https://razorpay-finsight-ai.onrender.com`, `AUTH_COOKIE_SECURE=true`, `SIMULATION_ENABLE_ON_STARTUP=false`, health check `/ready` and auto-deploy off. Render supplies `PORT`. Rotate the exposed database password, Supabase secret and Gemini key before entering replacement values in the Render dashboard. [Recovery details and redeployment sequence](PHASE25E_2_DEPLOYMENT_RECOVERY.md)

