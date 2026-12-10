# Phase 18 Windows OCR setup

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

This guide covers local Windows OCR readiness for Phase 18. The required Python libraries are `rapidocr-onnxruntime`, `pypdfium2`, Pillow, `pypdf`, `openpyxl` and `reportlab`. Tesseract is optional and not required. The application must run without any Gemini key; no cloud OCR or document analysis service is used.

## Known Windows constraint

In this environment, Windows policy blocked the Shapely DLL loaded by `rapidocr-onnxruntime`. RapidOCR's import chain expected a `Polygon` geometry helper from Shapely. Phase 18 installs a minimal in-process `Polygon` shim before importing RapidOCR so that the module can load. The ONNX OCR models remain real and perform the recognition work. Only the small geometry helper is shimmed; this is not a simulated OCR result and not a replacement for model inference.

The shim must remain narrowly scoped. It must not perform inference, fetch files, read configuration, alter authorization, modify financial records or influence extracted values. If Shapely loads successfully in another environment, verify that the shim is harmless before changing behavior.

## Setup checks

From the repository root on Windows PowerShell:

```powershell
& .\backend\.venv\Scripts\python.exe -c "import pypdf, pypdfium2, openpyxl, reportlab, PIL; print('core libraries ok')"
& .\backend\.venv\Scripts\python.exe -c "from rapidocr_onnxruntime import RapidOCR; print('rapidocr import ok')"
```

Then start the backend on port `8010` and call `GET /api/v1/documents/capabilities`. Confirm that the reported OCR availability matches the local import result. Generate a synthetic scanned-style PDF through `/api/v1/documents/samples/generate`, process it, and inspect text, pages, timeline, validations and evidence. A real OCR path should produce page blocks with excerpts and checksums; a blocked path should produce an explicit OCR-unavailable or OCR-low-quality finding and a documented `failed` state where appropriate.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| RapidOCR import DLL error | Confirm the in-process `Polygon` shim is installed before import |
| Empty OCR text | Verify the page was rendered by `pypdfium2` and image dimensions are valid |
| Low-quality findings | Check scan contrast, rotation and resolution; keep findings visible |
| Model load failure | Confirm local ONNX assets are present; do not download from document content |
| Capabilities mismatch | Restart backend and re-check import/capability reporting |

Do not relax file validation, storage key checks or tenant scoping to make OCR work. Extracted text remains untrusted and cannot create real financial records, tax filings, bank instructions or accounting advice.
