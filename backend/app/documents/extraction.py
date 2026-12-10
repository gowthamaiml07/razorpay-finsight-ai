from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

 
from app.core.config import settings
from app.documents.ocr_runtime import engine_label, ocr_available, run_ocr


def _block_id(page_number: int, index: int) -> str:
    return f"p{page_number}-b{index + 1}"


def _text_to_blocks(text: str, page_number: int, source: str, confidence: float = 1.0) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for index, raw in enumerate(text.splitlines()):
        value = raw.strip()
        if not value:
            continue
        blocks.append(
            {
                "block_id": _block_id(page_number, len(blocks)),
                "page_number": page_number,
                "text": value,
                "bbox": None,
                "confidence": confidence,
                "source": source,
            }
        )
    return blocks


def _table_from_rows(
    rows: list[list[str]], page_number: int, table_index: int, source: str
) -> dict[str, Any] | None:
    cleaned = [[str(cell or "").strip() for cell in row] for row in rows]
    cleaned = [row for row in cleaned if any(row)]
    if len(cleaned) < 2:
        return None
    width = max(len(row) for row in cleaned)
    if width < 2:
        return None
    headers = cleaned[0] + [""] * (width - len(cleaned[0]))
    body = [row + [""] * (width - len(row)) for row in cleaned[1:]]
    return {
        "table_id": f"p{page_number}-t{table_index + 1}",
        "page_number": page_number,
        "source": source,
        "headers": headers,
        "rows": body,
        "row_count": len(body),
        "column_count": width,
    }


def _csv_tables(content: bytes) -> list[dict[str, Any]]:
    text = content.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    rows = [list(row) for row in reader]
    table = _table_from_rows(rows, 1, 0, "csv")
    return [table] if table else []


def _xlsx_tables(content: bytes) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    tables: list[dict[str, Any]] = []
    for index, sheet in enumerate(workbook.worksheets):
        rows = [[cell.value if cell.value is not None else "" for cell in row] for row in sheet.iter_rows()]
        table = _table_from_rows([[str(value) for value in row] for row in rows], index + 1, index, f"xlsx:{sheet.title}")
        if table:
            table["sheet_name"] = sheet.title
            tables.append(table)
    workbook.close()
    return tables


def _text_tables(text: str) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    pending: list[list[str]] = []

    def flush() -> None:
        nonlocal pending
        table = _table_from_rows(pending, 1, len(tables), "text_table")
        if table:
            tables.append(table)
        pending = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        cells = [cell.strip() for cell in stripped.replace("|", "\t").split("\t")]
        if len(cells) >= 2:
            pending.append(cells)
        else:
            flush()
    flush()
    return tables


def _pdf_pages(path: Path) -> tuple[list[str], str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if settings.document_max_pdf_pages and len(reader.pages) > settings.document_max_pdf_pages:
        raise ValueError("pdf_page_limit_exceeded")
    return [(page.extract_text() or "") for page in reader.pages], "pypdf"


def _render_pdf_pages(path: Path) -> Iterator[Any]:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(path))
    try:
        for index in range(len(document)):
            page = document[index]
            try:
                bitmap = page.render(scale=2)
                try:
                    with bitmap.to_pil() as image:
                        yield image
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        document.close()


def extract_document(path: Path, mime_type: str, filename: str) -> dict[str, Any]:
    suffix = path.suffix.lower()
    pages: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    text_parts: list[str] = []
    method = "plain_text"
    ocr_used = False
    ocr_engine = None

    if suffix in {".txt", ".md", ".csv"}:
        content = path.read_bytes()
        text = content.decode("utf-8-sig")
        if suffix == ".csv":
            tables = _csv_tables(content)
            method = "csv_parser"
        else:
            method = "utf8_text"
        text_parts = [text]
        pages = [
            {
                "page_number": 1,
                "text": text,
                "extraction_method": method,
                "ocr_used": False,
            }
        ]
        blocks = _text_to_blocks(text, 1, method)

    elif suffix == ".xlsx":
        content = path.read_bytes()
        tables = _xlsx_tables(content)
        text_lines: list[str] = []
        for table in tables:
            text_lines.append(" | ".join(table["headers"]))
            for row in table["rows"]:
                text_lines.append(" | ".join(row))
        text = "\n".join(text_lines)
        method = "openpyxl"
        text_parts = [text]
        pages = [
            {
                "page_number": index + 1,
                "text": "\n".join(
                    [" | ".join(table["headers"]), *[" | ".join(row) for row in table["rows"]]]
                ),
                "extraction_method": method,
                "ocr_used": False,
                "sheet_name": table.get("sheet_name"),
            }
            for index, table in enumerate(tables)
        ]
        blocks = _text_to_blocks(text, 1, method)
        for block in blocks:
            if "|" in block["text"]:
                block["table_id"] = tables[0]["table_id"] if tables else None

    elif suffix == ".pdf":
        raw_pages, pdf_method = _pdf_pages(path)
        method = pdf_method
        ocr_results: list[list[dict[str, Any]]] = []
        if sum(len(page.strip()) for page in raw_pages) < 40 and ocr_available():
            with closing(_render_pdf_pages(path)) as rendered_images:
                ocr_results = [run_ocr(image) for image in rendered_images]
            ocr_pages = ["\n".join(item["text"] for item in items) for items in ocr_results]
            if any(page.strip() for page in ocr_pages):
                raw_pages = ocr_pages
                method = "rapidocr"
                ocr_used = True
                ocr_engine = engine_label()
        for index, page_text in enumerate(raw_pages):
            page_number = index + 1
            page_blocks = _text_to_blocks(page_text, page_number, method, 0.99 if ocr_used else 1.0)
            if ocr_used:
                for item in ocr_results[index]:
                    matching = next(
                        (block for block in page_blocks if block["text"] == item["text"]),
                        None,
                    )
                    if matching:
                        matching["bbox"] = item["bbox"]
                        matching["confidence"] = item["confidence"]
            pages.append(
                {
                    "page_number": page_number,
                    "text": page_text,
                    "extraction_method": method,
                    "ocr_used": ocr_used,
                }
            )
            blocks.extend(page_blocks)
        text_parts = [page["text"] for page in pages]
        tables = _text_tables("\n".join(text_parts))

    elif suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        from PIL import Image

        with Image.open(path) as image:
            rgb = image.convert("RGB")
        ocr_items = run_ocr(rgb)
        text = "\n".join(item["text"] for item in ocr_items)
        method = "rapidocr" if ocr_items else "unavailable_ocr"
        ocr_used = bool(ocr_items)
        ocr_engine = engine_label() if ocr_items else None
        pages = [
            {
                "page_number": 1,
                "text": text,
                "extraction_method": method,
                "ocr_used": ocr_used,
            }
        ]
        blocks = [
            {
                "block_id": _block_id(1, index),
                "page_number": 1,
                "text": item["text"],
                "bbox": item["bbox"],
                "confidence": item["confidence"],
                "source": method,
            }
            for index, item in enumerate(ocr_items)
        ]
        text_parts = [text]
        tables = _text_tables(text)

    text = "\n".join(part for part in text_parts if part.strip())
    meaningful = len(text.strip())
    if meaningful == 0:
        quality = "empty"
    elif method == "rapidocr":
        quality = "medium" if meaningful >= 40 else "low"
    else:
        quality = "high" if meaningful >= 80 else "medium"

    return {
        "text": text,
        "pages": pages,
        "blocks": blocks,
        "tables": tables,
        "method": method,
        "ocr_used": ocr_used,
        "ocr_engine": ocr_engine,
        "text_quality": quality,
        "page_count": len(pages) or 1,
    }
