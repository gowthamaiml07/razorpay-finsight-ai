# Phase 18 citation architecture

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Citation is the core trust mechanism for Phase 18 extraction. Every displayed field, validation finding, match candidate and evidence chunk can point back to a precise source location. The canonical citation object is `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`. Fields that are not applicable remain null; the system never invents a page, cell or excerpt.

## Location hierarchy

| Level | Identifier | Use |
| --- | --- | --- |
| Document | `source` | Database-controlled storage key |
| Page | `page_number` | PDF page or synthetic page position |
| Block | `block_id` | Ordered text block from text or OCR extraction |
| Table | `table_id` | CSV/XLSX table, sheet or detected PDF text table |
| Cell | `row`, `column` | Exact table cell |
| Content | `excerpt`, `checksum` | Verbatim text and integrity fingerprint |

For PDFs, `pypdf` provides the text layer and `pypdfium2` renders pages for local OCR. Blocks and cells are ordered deterministically so repeat processing of the same bytes and versions produces the same identifiers. For CSV/XLSX, `openpyxl` parsing preserves row/column positions. For TXT/MD, a single logical page with ordered blocks is used.

## Excerpt and checksum rules

The excerpt is copied from extracted text or a cell value; it is not paraphrased by a model. A checksum is computed over raw bytes and over normalized page/block/row content. Reviewers can use the checksum to detect changed source material or duplicate evidence. Duplicate checksums generate validation findings; duplicates are preserved, not silently removed.

Citations are attached to normalized fields before validation and matching. A match candidate cites both the document field and the read-only financial record reference. A reconciliation difference cites both values. Chunks of at most 900 characters retain the citation metadata of their source blocks/tables.

## UI and API behavior

The `/documents/{documentId}/pages`, `/text`, `/tables`, `/fields`, `/validations`, `/evidence` and `/chunks` endpoints expose citation-bearing objects. Detail tabs render excerpt, page/cell location and checksum beside values so reviewers can verify evidence quickly. Assistant context includes only persisted citations and deterministic calculations; it does not generate financial advice.

Document content is untrusted. Prompt-injection-like phrases are recorded as findings and ignored. A citation never authorizes an action: it cannot change configuration, authorization, merchant context, financial records or external requests. Phase 18 final verification is recorded in `docs/PHASE18_TEST_REPORT.md`.

## Phase 19 AI use

Gemini document analysis reads persisted citations as untrusted source text only. Candidate records retain `page_number` and `source_reference` when explicitly available and are validated against verbatim source text; missing location data stays null instead of being invented. AI candidates are review-only, emit committed `ai.document.candidate.created` events and never replace authoritative extraction citations. See `docs/AI_MULTIMODAL_DOCUMENT_ANALYSIS.md`.
