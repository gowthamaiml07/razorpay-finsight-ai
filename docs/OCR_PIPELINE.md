# Phase 18 OCR pipeline

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 includes a local OCR path for scanned PDF pages and supported images. The installed libraries are `rapidocr-onnxruntime` for recognition, `pypdfium2` for rendering PDF pages to images, Pillow for image normalization and `reportlab` for synthetic PDF generation. Tesseract may be present locally but is optional; it is not required and is not the Phase 18 dependency of record. No document bytes are sent to Gemini, a cloud OCR service or any external endpoint.

## Pipeline

1. `uploaded` validates the file, size (20 MiB maximum) and allowlisted format: PDF, PNG, JPG, JPEG, WEBP, CSV, XLSX, TXT/MD.
2. `extracting_text` attempts the PDF text layer with `pypdf`. Images go directly to the local OCR path.
3. Pages without usable text are rendered with `pypdfium2`, then normalized with Pillow before RapidOCR inference.
4. OCR results are converted into ordered page blocks with page numbers, block IDs, excerpts and checksums.
5. `extracting_tables`, `extracting_fields`, `normalizing`, `validating`, `matching`, `chunking` and `indexing` continue exactly as for text-layer documents.

OCR output is evidence, not instruction. It cannot change configuration, authorization, merchant context, financial records or external request targets. Directive-like phrases in OCR text are recorded as untrusted-text directive findings and ignored. Low-confidence, empty or unreadable results produce OCR availability/quality findings; missing values are not invented.

## Windows compatibility note

Windows policy in this environment blocked the Shapely DLL loaded by `rapidocr-onnxruntime`. To keep OCR local and usable, the Phase 18 code installs a minimal in-process `Polygon` shim before importing RapidOCR. This is a compatibility shim for the geometry helper only. The ONNX OCR models remain real and perform actual local recognition; only the small geometry helper is replaced. This detail is intentional and must be documented honestly rather than described as a fully native Shapely setup.

The shim is scoped to the import path and does not implement OCR itself, alter recognition outputs, download models, execute document content or weaken authorization. If a future Windows environment permits Shapely to load cleanly, the shim should be verified as a no-op or removed only after OCR regression checks pass.

## Failure handling and verification

Terminal failures use `failed` with `failure_code` and `failure_message`. Intermediate artifacts remain inspectable but are not promoted to completed status. `capabilities` reports local OCR availability; automation must not assume OCR works until that capability and a scanned sample are verified.

Required verification evidence: a text-layer PDF path, a rendered/OCR PDF path, PNG/JPG/JPEG/WEBP ingestion, deterministic block/checksum output, OCR unavailable/low-quality findings, ignored directive findings, no external network requests, and confirmation that all monetary fields remain integer paise. Final test status is `PENDING FINAL VERIFICATION` until these checks are executed and recorded.
