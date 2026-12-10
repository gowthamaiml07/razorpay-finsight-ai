# Phase 18 PDF text extraction

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

PDF text extraction in Phase 18 is versioned as `phase18-document-extraction-v1`. The installed local library is `pypdf`; `pypdfium2` is used separately to render pages for the OCR path. PDFs are treated as inert data: embedded JavaScript, launch actions, external references and embedded files are not executed or fetched. Only text and page geometry are read.

## Extraction path

During `extracting_text`, the service reads the PDF page by page and records a deterministic page number, ordered text blocks and a checksum for each page/block. Block order follows the read order returned by `pypdf` with stable tie-breaking, so repeated processing of the same file yields the same citations. Blank pages are retained with an explicit empty-text result rather than silently dropped.

When a usable text layer exists, extracted text feeds classification, field extraction, table detection and chunking. Amounts and dates remain strings at this stage; normalization to integer paise and UTC timestamps happens later through `Decimal`, never floating-point arithmetic. Line breaks, column spacing and multi-line labels are preserved in excerpts so citations remain inspectable.

## Fallback and quality handling

If a page has no usable text layer, or extracted text is obviously low quality, the page is marked for local OCR through `pypdfium2` rendering plus `rapidocr-onnxruntime`. OCR output is stored with its own provenance, checksum and quality finding. If OCR is unavailable or returns low-confidence results, the pipeline records `OCR unavailable` or `low-quality OCR` findings and continues with clearly limited evidence. It does not invent missing values.

PDF text-table detection looks for repeated columns, aligned numeric cells and recognizable headers. Detected tables receive a `table_id`, rows and columns, and every cell can be cited at page/block/table-cell granularity. Tables that cannot be confidently structured remain in page text and are not coerced into financial fields.

## Citation and evidence behavior

Every extracted value keeps a link to its source page and block. The citation object includes `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`. This lets the review surface show the exact excerpt behind a field, validation finding or match candidate. Chunks derived from extracted text are capped at 900 characters and retain the same source metadata.

Validation findings cover required fields, amount/date sanity, duplicate checksum, unsupported or invalid files, OCR availability/quality, untrusted-text directives and reconciliation differences. Prompt-injection-like text in a PDF is stored as evidence but never changes configuration, authorization, merchant context, financial records or external requests.

Final verification must exercise a text-layer PDF and a rendered/OCR PDF, confirm deterministic page/block IDs and checksums, confirm no external network access, and confirm that no monetary float is introduced.
