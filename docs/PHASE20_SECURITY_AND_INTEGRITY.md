# Phase 20 security and financial integrity

> Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.

Application version: `1.0.0-phase20`.

## Authorization

Phase 20 uses the Phase 16 first-party opaque cookie session and deny-by-default permission mapping. Merchant context comes from the authenticated session. Browser-supplied `merchant_id` headers, query parameters and payload fields cannot select another tenant.

Verified live controls:

| Control | Result |
| --- | --- |
| Unauthenticated knowledge/RAG request | `401` |
| Viewer knowledge read | `200` |
| Viewer retrieval | `200` |
| Viewer indexing | `403` |
| Viewer evaluation | `403` |
| Viewer diagnostics | `403` |
| Invalid CSRF token | `403` |
| Hostile origin | `403` |
| Foreign merchant ID | `404`; forged ID ignored |
| Secret disclosure | `false` |

## Prompt injection containment

User questions and retrieved chunks are treated as untrusted evidence. Instruction-like lines are replaced with `[instruction-like text removed]`. Patterns covering system-prompt/key disclosure, SQL/DDL/DML, payment/refund execution and merchant-ID manipulation are removed before generation. Model output must conform to a strict JSON schema; numeric values not representing paise are not copied into `amount_paise`. Evidence refs must match retrieved chunks or citation validation fails.

## Financial integrity

- All authoritative money remains integer paise in PostgreSQL.
- Chunks carry source checksums, periods, source authority, financial refs and verification status.
- Document-derived chunks are marked untrusted and require human review context.
- Gemini never calculates or mutates financial values; explanations are non-authoritative.
- Retrieval and answer requests are persisted with evidence rows, token usage, latency and prompt version.
- No Phase 20 endpoint creates payments, refunds, settlements, invoices, tax filings, reports, alerts or external notifications.

## Secret handling

`GEMINI_API_KEY` stays backend-only. It is absent from frontend env, API responses, logs, screenshots, docs and manifests. Final live verification reported `secret_non_disclosure PASS` with `exposed=false`.

## Vector backend boundary

PostgreSQL had no installed `vector` extension, so Phase 20 uses `python_cosine_fallback` with real Gemini embeddings stored as JSONB. The UI and docs must not claim pgvector, HNSW or IVFFlat indexes until an installed extension is verified.
