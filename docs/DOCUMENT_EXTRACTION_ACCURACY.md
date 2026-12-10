# Phase 18 document extraction accuracy

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Extraction accuracy in Phase 18 is measured against deterministic synthetic ground truth. Phase 18 final verification is recorded in `docs/PHASE18_TEST_REPORT.md` and `docs/PHASE18_COMPLETION_AUDIT.md`; no numeric pass rate beyond those executed results is claimed here. Phase 19 adds Gemini document candidates as separate review records; they do not change extraction scores or overwrite verified extracted fields.

## Ground truth model

Synthetic templates define expected document type, pages, tables, fields, monetary values, dates, validation findings and match candidates. Ground-truth money is stored as integer paise. The comparison uses the same extraction outputs displayed to reviewers: normalized type, extracted field values, table cells, validation findings, evidence classifications and citation metadata. Outputs must be stable when the same bytes are processed repeatedly with classifier version `phase18-classifier-v1`, extraction version `phase18-document-extraction-v1` and matching version `phase18-matching-v1`.

## Measurement dimensions

| Dimension | What is checked |
| --- | --- |
| Classification | Correct normalized type and deterministic score |
| PDF text | Page/block order, excerpt fidelity, checksum stability |
| OCR | Scanned PDF/image recognition, quality findings, local model availability |
| Tables | CSV/XLSX/PDF table row/column correctness |
| Fields | Identifier, date, amount and tax component extraction |
| Normalization | Integer paise via `Decimal`; no float money |
| Validation | Required-field, sanity, duplicate, unsupported, OCR, directive and difference findings |
| Matching | Exact-identifier precedence, candidate ranking, read-only behavior |
| Citations | `{source, page_number, block_id, table_id, row, column, excerpt, checksum}` completeness |
| Chunking | Maximum 900 characters and preserved provenance |

Errors are classified rather than averaged away. Missing evidence stays `missing_evidence`. Ambiguous matches remain candidates. Low-quality OCR is labeled. Directive-like text becomes a finding and is ignored. A wrong answer is not hidden by a high confidence score; there is no model confidence claim for generated financial values.

## Required evidence

Verification must include: a text-layer PDF path, a rendered OCR path, PNG/JPG/JPEG/WEBP ingestion, CSV ingestion, XLSX ingestion, TXT/MD ingestion, invalid and unsupported fixtures, duplicate checksums, directive text, and reconciliation differences against matched records. Each case should record expected vs actual values and the exact citation used.

No Gemini answers, embeddings, vector retrieval or RAG are involved in accuracy scoring. Phase 19 document analysis treats stored extraction as untrusted source text, marks candidates `unsupported`/`conflict` when values are not verbatim in that text, and requires human review. Verification confirms that extraction accuracy work and AI candidate generation never mutate financial records or change configuration, authorization or merchant context.
