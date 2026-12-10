# Phase 18 financial table extraction

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 extracts tables from structured uploads and from text-layer PDFs. Structured ingestion supports CSV and XLSX; XLSX is read locally with `openpyxl`. PDF table detection operates on ordered text blocks from `pypdf`, looking for repeated headers, aligned numeric columns and recognizable financial labels such as invoice number, date, description, debit, credit, tax and amount. No external parser, model or network service is involved. Extraction version is `phase18-document-extraction-v1`.

## Table model

Each detected table is assigned a stable `table_id`. Rows and columns are indexed deterministically, and each cell retains a citation with `{source, page_number, block_id, table_id, row, column, excerpt, checksum}`. For CSV/XLSX, the source is the stored document key and sheet/table position; for PDFs, the source includes the page and nearest text block. Cell order is preserved so repeated processing produces identical evidence.

Header detection is conservative. A header row is used for field mapping only when labels match known financial terms and row shapes are consistent. Otherwise the table remains available as evidence without automatic field extraction. Merged cells, blank rows and repeated totals are retained with explicit markers rather than silently collapsed. Ambiguous headers are exposed as validation/review signals.

## Numeric handling

All monetary values are converted from strings to canonical integer paise using `Decimal`. Floating-point arithmetic is never used for money. Deterministic rounding rules are applied only after explicit normalization; values that cannot be parsed exactly remain raw text with a finding. Dates are interpreted using deterministic formats and stored in UTC for internal use, with Asia/Kolkata display by default. Percentages and rates are kept separate from monetary amounts.

Duplicate table rows are detected through checksums over normalized cell content. A duplicate is preserved as evidence and reported as a finding; it is not silently deleted. Reconciliation differences against matched financial records are reported as findings and never corrected in the underlying records.

## Trust and review

Table content is untrusted. Directives embedded in a cell are treated as text only, recorded as untrusted-text directive findings and ignored. Extracted tables cannot change configuration, authorization, merchant context, financial records or external requests. OCR-derived tables follow the same rules and include OCR quality findings.

The `/documents/{documentId}/tables` endpoint exposes parsed tables and cell citations. The review UI links each field, validation and match candidate back to its table cell where available. Final verification must cover CSV ingestion, XLSX ingestion, PDF text-table detection, duplicate checksum findings, integer-paise normalization and deterministic citations.
