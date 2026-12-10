# Phase 18 document processing performance

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Phase 18 performance work is bounded and local. The upload cap is 20 MiB, supported formats are restricted to PDF, PNG/JPG/JPEG/WEBP, CSV, XLSX and TXT/MD, and extraction uses installed local libraries only: `pypdf`, `pypdfium2`, `rapidocr-onnxruntime`, `openpyxl`, Pillow and `reportlab`. No Gemini call, embedding, vector retrieval, RAG pipeline or external network request is part of the processing path. Final status is `PENDING FINAL VERIFICATION`; no latency number or pass claim should be recorded before the measurement script is run.

## Measurement surfaces

| Surface | Evidence to capture |
| --- | --- |
| `capabilities` | Format allowlist, size cap and OCR availability |
| Upload | Validation time, checksum time, storage path creation |
| Job lifecycle | Stage transitions from `uploaded` through `completed` or `failed` |
| Text extraction | PDF text-layer duration and page/block counts |
| OCR | Render time, recognition time and quality findings |
| Tables | CSV/XLSX/PDF table parse duration and cell counts |
| Fields/normalization | Field count and paise conversion duration |
| Validation/matching | Finding counts, candidate counts and rule versions |
| Chunking/indexing | Chunk count and maximum chunk length of 900 |
| Exports | CSV/XLSX/PDF generation duration |
| SSE | Committed-outbox event latency and query invalidation |

The intended measurement command from the repository root is:

```powershell
& .\backend\.venv\Scripts\python.exe -u scripts\measure_phase18_documents.py
```

The verifier command is:

```powershell
& .\backend\.venv\Scripts\python.exe -u scripts\verify_phase18_documents.py
```

Results must record environment, database migration `c18d1e2f3a4b`, application version `1.0.0-phase18`, all three Phase 18 versions, simulator state and failure counts. Performance checks must be GET-only where the script is described as bounded/read-only; generation or processing should be limited to synthetic fixtures and stopped afterward.

## Operational constraints

Processing is asynchronous through `queued` jobs so requests do not block on OCR. Failed stages terminate with `failure_code` and `failure_message`; partial artifacts remain inspectable but are not completed. Merchant-scoped database queries and database-controlled storage keys prevent cross-tenant work. Exports read persisted evidence only.

Final verification must also run controlled 1x/2x/5x simulation and leave the simulator stopped, check browser console and failed network requests, and confirm no financial record mutation from document processing.
