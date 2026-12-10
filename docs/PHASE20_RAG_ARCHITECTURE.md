# Phase 20 RAG architecture

> Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase20`. Migration: `e20a1b2c3d4e` (down revision `d19a1b2c3d4e`). Prompt version: `phase20-rag-v1`. Chunking version: `phase20-chunk-v1`. Embedding version: `phase20-embed-v1`.

## Scope

Phase 20 adds merchant-scoped knowledge indexing, real local Gemini embeddings, deterministic retrieval strategies, grounded Gemini explanations, citation validation and a 24-case deterministic evaluation harness on top of Phase 19. PostgreSQL remains authoritative for every financial value; retrieved chunks are evidence for review only. No RAG surface can mutate payments, refunds, settlements, invoices, tax records, reports, alerts, documents, settings or merchant context.

## Backend modules

| Area | Module |
| --- | --- |
| Persistence | `backend/app/models/knowledge.py` |
| Schemas and notice | `backend/app/schemas/rag.py` |
| Permissions | `backend/app/core/permissions.py` |
| Chunking | `backend/app/knowledge/chunking.py` |
| Embeddings | `backend/app/knowledge/embedding.py` |
| Indexing | `backend/app/knowledge/indexing.py` |
| Worker | `backend/app/knowledge/worker.py` |
| Retrieval | `backend/app/knowledge/retrieval.py` |
| Generation | `backend/app/knowledge/rag.py` |
| Evaluation | `backend/app/knowledge/evaluation.py` |
| APIs | `backend/app/api/v1/knowledge.py`, `backend/app/api/v1/rag_workspace.py` |

## Indexing pipeline

1. `ensure_sources()` discovers authoritative seeded and simulated records and stores merchant-scoped `KnowledgeSource` rows.
2. `chunking.py` deterministically converts sources to `KnowledgeChunk` rows with checksums, periods, financial refs, source authority and `untrusted` flags.
3. Settlement selection prefers seeded refs so deterministic evaluation questions resolve to stable evidence such as `SET-2026-09-01`.
4. Financial refs include `SET`, `SIMSET`, `SIMUTR`, `SIMPAY`, `UTR`, `INV`, `RCP`, `TDS`, `RPT`, `E2E`, `RFND` and `GENRFND` forms.
5. `EmbeddingService` calls the real Gemini embedding API with `gemini-embedding-001`, 768 dimensions, bounded batches, checksum cache and sanitized errors.
6. Indexing jobs run through an in-process bounded worker with cancel/retry support and committed-outbox `knowledge.source.indexed`, `knowledge.source.failed` and `knowledge.job.*` events.

## Vector backend

Live PostgreSQL reported `pgvector_available=None` and `pgvector_installed=None`; no `vector` extension is installed. The application therefore reports `vector_backend=python_cosine_fallback`. Embeddings are stored as JSONB and cosine similarity is computed in bounded Python retrieval. This is a real local vector search fallback, not a fake embedding generator and not a claim of HNSW/IVFFlat/pgvector support.

## Retrieval

Strategies: `auto`, `exact`, `keyword`, `semantic`, `hybrid`. Intent classification prioritizes refund, document, processing fees, reconciliation, settlement, variance, invoice and transaction evidence. When no source type is supplied, defaults are applied:

- settlement and processing fees → `settlement_summary`
- reconciliation → `reconciliation_explanation`
- document → `document`

Exact retrieval uses normalized query text and financial reference filters. Semantic and hybrid retrieval use real embeddings. All requests are logged as merchant-scoped `RAGRetrievalRequest` rows with persisted evidence results.

## Generation and citations

Gemini receives bounded, sanitized context and a strict JSON schema. The prompt forbids inventing amounts and forbids treating non-monetary numeric values as `amount_paise`. Every answer carries status, limitations, evidence refs, citation validation, prompt version, token usage and the exact Phase 20 notice. Unsupported claims are removed or marked invalid; provider failures surface `provider_unavailable` rather than a fabricated answer.

## Frontend

`/knowledge` is a URL-synchronized workspace with `?view=...` for `overview`, `sources`, `retrieval`, `answers`, `evaluation` and `diagnostics`. It uses the same one-stream React Query invalidation path as earlier phases and preserves the active view across committed-outbox SSE events. Navigation, assistant and settings diagnostics expose Phase 20 readiness without exposing secrets.

## Boundaries

Phase 20 does not implement official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment. It does not turn retrieval results into authoritative records, does not execute financial actions and does not provide legal, tax or accounting advice. Phase 14.5 remains an unrelated `UNVERIFIED` legacy follow-up.
