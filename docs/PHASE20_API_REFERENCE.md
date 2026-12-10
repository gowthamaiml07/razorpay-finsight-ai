# Phase 20 API reference

> Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.

Base path: `/api/v1`. Interactive docs: `/docs`. Backend health version: `1.0.0-phase20`. Merchant context is server-controlled through the Phase 16 cookie session; browser-supplied merchant identifiers are ignored.

## Knowledge endpoints

- `GET /knowledge/summary` — source, chunk, embedding, job, coverage, storage and retrieval metrics.
- `GET /knowledge/sources` — paginated source library with `search`, `source_type`, `status`, `page` and `page_size`.
- `GET /knowledge/sources/{source_id}` — one merchant-scoped source.
- `GET /knowledge/sources/{source_id}/chunks` — paginated deterministic chunks with embedding model/dimension.
- `POST /knowledge/index/run` — discover sources and enqueue queued jobs; supports `force` and `source_type`.
- `POST /knowledge/sources/{source_id}/index` — enqueue a source index job.
- `POST /knowledge/sources/{source_id}/reindex` — enqueue a forced reindex job.
- `POST /knowledge/sources/{source_id}/exclude` — remove a source from retrieval availability.
- `GET /knowledge/jobs` — paginated indexing jobs with optional `status`.
- `POST /knowledge/jobs/{job_id}/retry` — retry a merchant-owned failed job.
- `POST /knowledge/jobs/{job_id}/cancel` — request cancellation of a merchant-owned job.
- `GET /knowledge/embeddings/status` — model, version, dimension, backend, cache counters, pending/failed embeddings.
- `GET /knowledge/diagnostics` — merchant-scoped indexing and retrieval diagnostics.
- `GET /knowledge/worker/status` — bounded worker state and queue size.

## RAG endpoints

- `POST /rag/retrieve` — persist and return cited evidence for `question`, `intent`, `strategy`, `limit`, optional `source_type` and `financial_ref`.
- `POST /rag/query` — retrieve evidence, then produce a structured grounded Gemini answer.
- `GET /rag/requests` — paginated retrieval/answer request history.
- `GET /rag/requests/{request_id}` — one request detail.
- `GET /rag/requests/{request_id}/evidence` — persisted evidence rows for a request.
- `GET /rag/requests/{request_id}/answer` — answer lookup wrapper: `{notice, request_id, available, answer}`; a retrieval-only request returns HTTP 200 with `available=false` and `answer=null`.
- `GET /rag/capabilities` — read-only capability flags, strategies, model and vector backend.
- `GET /rag/diagnostics` — merchant-scoped request, citation and latency diagnostics.
- `GET /rag/dataset` — deterministic 24-case dataset, version and checksum.
- `GET /rag/evaluation/runs` — paginated evaluation history.
- `POST /rag/evaluation/run` — run bounded evaluation; live mode is limited to 12 cases.
- `GET /rag/evaluation/runs/{run_id}` — one run.
- `GET /rag/evaluation/runs/{run_id}/cases` — paginated per-case results.

## Notices and errors

Every Phase 20 response includes the exact notice above. Unsafe methods require the Phase 16 first-party CSRF token and origin checks. Unauthenticated requests return `401`; role-denied requests return `403`; foreign merchant or cross-tenant IDs return `404`. Provider failures are sanitized and surfaced as explicit statuses such as `provider_unavailable`; no fake success answer is substituted.

## Permissions

Owner and analyst can run indexing, retrieval, generation and evaluation subject to role grants. Viewer can read knowledge summaries/sources/jobs/embeddings, retrieve evidence and query answers, but cannot run indexing, evaluation or diagnostics mutations beyond the allowlisted read paths. Verified live statuses: viewer read `200`, viewer retrieve `200`, viewer index/evaluation/diagnostics denial `403`, unauthenticated `401`, invalid CSRF `403`, hostile origin `403`, forged merchant `404` with forged ID ignored.
