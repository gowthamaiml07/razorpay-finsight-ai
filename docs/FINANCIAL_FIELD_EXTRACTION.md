# Phase 18 financial field extraction

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Financial field extraction converts page blocks, table cells and structured rows into a small set of typed, reviewable values. Extraction version is `phase18-document-extraction-v1`. Rules are deterministic: label matching, identifier patterns and table positions produce the same result for the same document and extraction outputs. There is no model inference, embedding retrieval or external enrichment.

## Field categories

| Category | Examples | Canonical output |
| --- | --- | --- |
| Identifiers | invoice number, settlement ID, payout ID, refund ID, receipt number, GSTIN | Normalized string with checksum |
| Dates | invoice date, due date, statement period, settlement date | UTC timestamp for storage; Asia/Kolkata display |
| Amounts | gross, net, tax, fee, discount, refund, balance, total | Integer paise via `Decimal` |
| Tax components | CGST, SGST, IGST, taxable value | Integer paise via `Decimal` |
| References | original payment, original invoice, bank reference | Normalized string with source citation |
| Parties | billed to, paid by, merchant name | Text evidence only; not authorization data |

Labels are matched against normalized text and table headers. Strong labels such as `net settled` or `invoice number` outrank generic terms such as `amount`. A field is emitted only when its value and source location are known. Missing fields remain missing and generate required-field findings where the document type expects them.

## Normalization and provenance

Money is parsed from strings with `Decimal`, then converted to integer paise using deterministic rounding rules. Floating-point arithmetic is never used for monetary values. Currency symbols, thousands separators and Indian digit grouping are handled as formatting, not calculation. Dates use explicit supported formats; ambiguous dates are preserved with a finding rather than guessed silently.

Every field stores provenance: page number, block ID or table ID with row/column, excerpt, checksum, classifier/extraction versions and the rule that produced it. The `/documents/{documentId}/fields` endpoint returns this provenance, and the detail tabs render it beside validation and match candidates. Chunks derived from fields remain capped at 900 characters and keep the same citation metadata.

## Trust boundary

Document text and table cells are untrusted. Field extraction never changes configuration, authorization, merchant context or financial records. A directive that says to ignore rules, change a role, transfer funds, alter merchant context or call an external URL is recorded as an untrusted-text directive finding and ignored. Party names and bank-like references are evidence strings only; they do not create bank instructions or payment instructions.

Fields feed validation and deterministic matching. Matching may attach candidates from existing payments, settlements, invoices, refunds or reconciliation records, but it never mutates them. Final verification must prove that every monetary field is integer paise, every field has a citation, missing values are not fabricated, and directive text has no effect on application behavior.
