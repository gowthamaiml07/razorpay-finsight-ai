# Phase 21 assistant security report

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`).

## Authorization model

Phase 21 uses the Phase 16 first-party opaque cookie session and deny-by-default permission mapping. Merchant context is server-controlled; browser-supplied merchant identifiers and context references cannot select another tenant.

| Route family | Required permission | Viewer behavior |
| --- | --- | --- |
| `GET /assistant/summary`, `GET /assistant/diagnostics` | `assistant:diagnostics` | `403` |
| Other assistant reads | `assistant:read` | `200` |
| Stream, feedback, save, regenerate, cancel and message creation | `assistant:converse` | `403` |
| Conversation create, patch and delete | `assistant:manage` | `403` |

The service scopes conversations, messages, feedback, saved responses, versions, audit events and outbox events by `merchant_id`. Conversation detail also checks the owning user. Context references are validated against merchant-owned settlement, transaction, invoice, refund, document and report records before they enter retrieval.

## Verified live controls

| Control | Result |
| --- | --- |
| Unauthenticated assistant read | `401` |
| Viewer conversation read | `200` |
| Viewer summary | `403` |
| Viewer diagnostics | `403` |
| Viewer conversation creation | `403` |
| Foreign conversation detail | `404` |
| Invalid CSRF token | `403` |
| Hostile origin | `403` |
| Forged merchant context | Ignored; no foreign tenant value returned |
| Secret disclosure | `false` |

Analyst conversation creation was allowed with `assistant:converse`, confirming that the denials are role-based rather than global failures. The final live manifest records `security_controls PASS` with `issues: []`.

## Financial integrity

- All authoritative money remains integer paise in PostgreSQL; the verifier asserts every `*_paise` field in the persisted calculation trace.
- The assistant exposes 15 read-only allowlisted tools; `capabilities.mutation_tools=false` and `hidden_reasoning_stored=false`.
- Calculation traces declare PostgreSQL authority, carry deterministic formulas, source refs, residual paise and limitations.
- Evidence is classified, citation-validated and persisted with source authority; unsupported answers do not claim verified status.
- Document-derived evidence stays review-only; extracted text never changes configuration, authorization, merchant context or financial records.
- Conversation, feedback, save, regeneration, audit and outbox writes do not create payments, refunds, settlements, invoices, tax filings or external notifications.
- The exact Phase 21 notice is returned by every authoritative assistant surface and carried in committed-outbox payloads.

## Secret handling

`GEMINI_API_KEY`, database credentials and Redis credentials remain backend-only. The verifier serializes authoritative responses, feedback, saves, exports, activity and event payloads and checks that the configured Gemini key is absent; final result was `secret_non_disclosure PASS` with `exposed=false`.

## Streaming and cancellation boundary

SSE emits six named stages and authoritative completion, cancellation or error events. Cancellation state is stored in a process-local in-memory registry; it is best-effort and does not survive process restart or coordinate across multiple workers. No production-grade distributed cancellation is claimed.

## Boundaries and known limitations

No official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment are implemented. Phase 21 adds no embeddings or vector database. The exact Phase 20 notice remains on Phase 20 surfaces. Phase 14.5 remains `UNVERIFIED` as an unrelated legacy follow-up. Screenshot pixel inspection is not reliable in this environment; DOM assertions and bounded-layout checks were used. Swagger CSP warnings are non-blocking.
