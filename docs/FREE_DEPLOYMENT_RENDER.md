# Free deployment render

Use the private repository root, `Dockerfile.same-origin`, the Free plan and `/ready` as the health check path. Disable auto-deploy. Set the exact Render HTTPS origin, verified Neon URL and private Supabase settings from [environment variables](FREE_DEPLOYMENT_ENV_VARIABLES.md). nginx binds to Render's PORT and routes to private Next.js and FastAPI listeners. The image runs as a non-root user and starts one Uvicorn worker. Apply migrations from a trusted terminal before the first deployment.

Local Linux image commands when Docker is available

```sh
docker build -f Dockerfile.same-origin -t finsight:25a1 .
docker run --name finsight-25a1 --memory=512m --memory-swap=512m --cpus=0.1 --env-file /secure/path/finsight-render.env -p 127.0.0.1:10000:10000 finsight:25a1
docker stats --no-stream finsight-25a1
docker exec finsight-25a1 cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
docker inspect --format '{{.State.OOMKilled}}' finsight-25a1
```

Measure idle startup, uploads, PDF rendering/OCR, report exports, RAG and concurrent SSE under the cap. Render Free can sleep and discard its local filesystem. Provider quota and outbound traffic limits apply. Confirm that the account cannot incur overages before enabling network workloads. [Render Free conditions](https://render.com/docs/free) · [Compute plans](https://render.com/docs/compute-plans)

