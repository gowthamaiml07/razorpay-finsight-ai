# Phase 18 evidence chunking

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Chunking converts citation-bearing document evidence into bounded, deterministic units for review and assistant context. The hard limit is 900 characters per chunk. Chunks are created during the `chunking` stage after text, tables, fields, validation findings and match relationships exist, and they are indexed during `indexing`. Extraction version is `phase18-document-extraction-v1`.

## Chunk construction

Chunks are built in stable document order: pages, then ordered blocks, then table rows/cells and then normalized field summaries. Splits occur at block, row or sentence boundaries where possible; a chunk is never allowed to exceed 900 characters. If a single excerpt is longer than the cap, it is split deterministically with overlapping location metadata but without invented content.

Each chunk retains `{source, page_number, block_id, table_id, row, column, excerpt, checksum}` plus document ID, merchant ID, chunk index, character length, evidence classification and version context. A chunk derived from multiple adjacent blocks records a list of source locations rather than collapsing them into a vague reference. Monetary values inside chunks remain text representations of integer paise; no monetary float is introduced.

## Indexing and retrieval boundary

The Phase 18 index is a deterministic local evidence index, not a vector index. There are no embeddings, pgvector retrieval or RAG pipeline. Assistant context is assembled by selecting persisted chunks and deterministic calculations relevant to the document and its matched records. It is evidence for review, not an AI-generated financial answer.

Untrusted text rules apply to chunks exactly as they apply to raw documents. Directive-like phrases are preserved as evidence excerpts and recorded as validation findings, but they cannot change configuration, authorization, merchant context, financial records or external request targets. A chunk cannot invoke a tool, trigger a payment or alter a review decision.

## Verification expectations

Final verification must confirm: maximum chunk length of 900 characters, deterministic chunk IDs and ordering for repeat runs, complete citation metadata on every chunk, correct handling of long excerpts, no embedding/vector calls, no Gemini calls, no external network access, and no financial mutations caused by indexing or assistant-context reads. The `/documents/{documentId}/chunks` and `/documents/{documentId}/assistant-context` endpoints are the primary evidence surfaces for these checks.
