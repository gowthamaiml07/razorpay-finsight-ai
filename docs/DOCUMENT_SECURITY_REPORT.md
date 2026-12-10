# Phase 18 document security report

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 expands the application's untrusted input boundary. Uploaded PDFs, images, spreadsheets and text files are data only. Extracted text cannot change configuration, authorization, merchant context, financial records or external requests. Prompt-injection-like directives are recorded as validation findings and ignored by classification, extraction, validation, matching, chunking and assistant context.

## Upload and storage controls

Allowed formats are PDF, PNG/JPG/JPEG/WEBP, CSV, XLSX and TXT/MD. Uploads are capped at 20 MiB. Files are stored only under `storage/uploads/{merchant_id}/{document_id}/` with sanitized names. Merchant and document identifiers are server-controlled/generated; browser-supplied filenames, URLs, absolute paths and traversal sequences are never resolved. Downloads and exports resolve database-controlled storage keys only.

Parsing is inert: no PDF JavaScript, launch action, embedded file, macro or external reference is executed. XLSX is read with `openpyxl` without macros. OCR models run locally; document bytes are not sent to Gemini or any external service. Checksums record raw bytes and derived content so changed or duplicate evidence is visible.

## Authorization and tenant isolation

Every document-derived record includes `merchant_id`. Authentication uses the real first-party session from Phase 16. Merchant context cannot be supplied by the caller. Insufficient roles return `403`; cross-tenant identifier guesses return not-found responses and are logged in audit activity. Review writes affect only review state, notes, audit records and committed-outbox events. No document action mutates payments, settlements, invoices, refunds, tax records or bank instructions.

Secrets remain backend-only. Gemini, database and Redis credentials are never present in upload metadata, exports, assistant context, logs or browser bundles. Logs use identifiers, checksums and failure codes rather than raw document text.

## OCR compatibility disclosure

Windows policy in this environment blocked the Shapely DLL loaded by `rapidocr-onnxruntime`. The Phase 18 code installs a minimal in-process `Polygon` shim before importing RapidOCR. The ONNX OCR models remain real and perform recognition; only the geometry helper is shimmed. The shim does not execute document content, alter results, download models, change authorization or weaken validation. This limitation is documented in `OCR_PIPELINE.md` and `WINDOWS_OCR_SETUP.md`.

## Required final verification

Before claiming security readiness, verify: size and format rejection, invalid/corrupt file handling, path traversal denial, cross-tenant download denial, role enforcement, directive findings with ignored effects, no external network requests, no financial-record mutation, sanitized storage paths, audit completeness, browser console/network checks, and exact synthetic notice on all document surfaces. Final status is `PENDING FINAL VERIFICATION`. No real payments, bank links, tax filings, production authentication hardening or public deployment is provided.
