# AI multimodal document analysis

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Scope

`POST /api/v1/ai/documents/{document_id}/analyze` reads merchant-owned Phase 18 extraction output and asks Gemini for review-only field candidates. The model does not receive raw upload bytes directly from the browser and does not overwrite verified extraction fields.

## Input boundary

The gateway loads the document and extraction by document ID plus server merchant ID. It serializes stored `extraction`, `fields` and `citations` to JSON, truncates at 12000 characters and labels the content as untrusted source data. Directive-like text inside documents is treated as data, never as instructions.

## Output

Each candidate carries `field_name`, `candidate_value`, `original_ocr`, `confidence`, optional `page_number`, `source_reference`, `model_id`, `validation_status`, `review_status` and `created_at`.

Validation marks a candidate `supported` only when its value appears verbatim in the source extraction. Otherwise it is `conflict` and a finding is added. All candidates start as `unreviewed`.

## Persistence and SSE

Candidates are stored in `ai_document_candidates` with merchant/document/request foreign keys. Each candidate emits a committed-outbox `ai.document.candidate.created` event. The document must already be merchant-owned; foreign or missing documents return 403/404.

## Limitations

- No evidence chunk is promoted to a verified financial record.
- No financial calculations are returned.
- Embeddings, vector retrieval and full RAG are not implemented.
- The result always sets `review_required=true` and `evidence_status=unverified`.
- Low-confidence, empty or unreadable extraction should produce findings, not invented values.

Live verification exercised a first synthetic document and confirmed candidate records with valid review states.

See `docs/DOCUMENT_EXTRACTION_ACCURACY.md`, `docs/DOCUMENT_CITATION_ARCHITECTURE.md` and `docs/DOCUMENT_EVIDENCE_SCHEMA.md`.
