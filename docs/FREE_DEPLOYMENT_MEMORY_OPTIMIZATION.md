# Cloud memory verification

| Fresh Windows process after importing FastAPI | Before | After |
| --- | ---: | ---: |
| Working set | 190,062,592 bytes (181.3 MiB) | 159,223,808 bytes (151.8 MiB) |
| Private committed memory | 537,403,392 bytes (512.5 MiB) | 505,888,768 bytes (482.5 MiB) |

These are import snapshots. The Windows working set measures resident pages, and private bytes measure process-private commitment. Linux container memory includes the backend, Next.js, nginx and cgroup-accounted cache under workload. Docker and a WSL distribution were unavailable on this machine.

Gemini clients, PDF and spreadsheet libraries now load on the relevant request paths. PDF OCR closes each rendered page before opening the next one. OCR and anomaly model libraries already use demand-driven imports. The cloud profile uses one Uvicorn worker, 3 pooled database connections plus one overflow, an 8-stream SSE cap, a 12-page PDF limit, bounded background batches and 100 ranked RAG candidates. Simulation starts stopped and its cloud configuration limits workers, runtime and generated transactions. The container caps numerical library threads and sets a Next.js old-generation heap budget.

Run the constrained command in [Render setup](FREE_DEPLOYMENT_RENDER.md) on Linux with a dedicated cloud test database and private bucket. Record cgroup memory.current and memory.peak at cold startup and after authenticated dashboard and RAG requests, a 20 MiB upload, OCR, concurrent report exports and eight SSE streams. Repeat during a bounded synthetic simulation. Compare against a 400 MiB workload target and a hard 512 MiB limit. Investigate exit 137, cgroup OOM events and elevated latency before release.

Phase 25E.1 measured an import-time Windows working set of 159,862,784 bytes (152.5 MiB) and private commitment of 506,187,776 bytes (482.7 MiB). Docker and WSL were still unavailable. The memory estimate does not include nginx, Next.js or combined workload activity. A Linux cgroup measurement is still required to verify the Render Free limit.
