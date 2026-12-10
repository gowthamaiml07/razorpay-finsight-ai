from __future__ import annotations

import hashlib
import io
import re
import uuid
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Any

from PIL import Image
from fastapi import UploadFile

from app.schemas.documents import SUPPORTED_FORMATS
from app.core.config import settings
from app.core import private_storage

PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_ROOT = PROJECT_ROOT / "storage" / "uploads"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

_SAFE_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


def sanitize_filename(filename: str) -> str:
    cleaned = Path(filename or "").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", cleaned).strip("._")
    return (cleaned[:120] or "document.bin")


def detect_extension(filename: str) -> str:
    suffix = Path(sanitize_filename(filename)).suffix.lower()
    return suffix if suffix in _SAFE_EXTENSIONS else ""


def expected_mime(filename: str) -> str:
    return _SAFE_EXTENSIONS.get(detect_extension(filename), "")


def resolve_mime(filename: str, declared: str | None) -> str:
    expected = expected_mime(filename)
    if expected:
        return expected
    return declared if declared in SUPPORTED_FORMATS else ""


def validate_bytes(filename: str, content: bytes) -> tuple[bool, str | None]:
    if not content:
        return False, "empty_file"
    if len(content) > MAX_UPLOAD_BYTES:
        return False, "file_too_large"
    extension = detect_extension(filename)
    if not extension:
        return False, "unsupported_extension"
    if extension == ".pdf" and not content.startswith(b"%PDF"):
        return False, "invalid_pdf_signature"
    if extension == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        return False, "invalid_png_signature"
    if extension == ".jpeg" and not content.startswith(b"\xff\xd8\xff"):
        return False, "invalid_jpeg_signature"
    if extension == ".webp" and not (content.startswith(b"RIFF") and content[8:12] == b"WEBP"):
        return False, "invalid_webp_signature"
    if extension == ".xlsx" and not (content.startswith(b"PK") and b"xl/workbook.xml" in content[:2_000_000]):
        return False, "invalid_xlsx_signature"
    if extension in {".csv", ".txt", ".md"}:
        if b"\x00" in content:
            return False, "binary_text_file"
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            return False, "invalid_utf8"
    if extension in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
        except Exception:
            return False, "invalid_image"
    return True, None


def checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


async def read_upload(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError("file_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


def build_storage_key(merchant_id: str, document_id: str, filename: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", merchant_id) and not re.fullmatch(
        r"[0-9a-fA-F-]{36}", merchant_id
    ):
        merchant_id = hashlib.sha256(merchant_id.encode("utf-8")).hexdigest()[:32]
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", document_id):
        document_id = str(uuid.uuid4())
    return f"{merchant_id}/{document_id}/{sanitize_filename(filename)}"


def path_for_key(storage_key: str) -> Path:
    parts = [part for part in Path(storage_key).parts if part not in {"", ".", ".."}]
    if len(parts) != 3:
        raise ValueError("invalid_storage_key")
    path = UPLOAD_ROOT.joinpath(*parts).resolve()
    root = UPLOAD_ROOT.resolve()
    if root not in path.parents:
        raise ValueError("invalid_storage_key")
    return path


def write_file(storage_key: str, content: bytes) -> None:
    private_storage.write("uploads", UPLOAD_ROOT, storage_key, content)


def read_file(storage_key: str) -> bytes:
    return private_storage.read("uploads", UPLOAD_ROOT, storage_key)


def delete_file(storage_key: str) -> None:
    private_storage.remove("uploads", UPLOAD_ROOT, storage_key)


@contextmanager
def materialize(storage_key: str):
    if settings.storage_backend == "local":
        path = path_for_key(storage_key)
        if not path.is_file():
            raise FileNotFoundError()
        yield path
        return
    with TemporaryDirectory(prefix="finsight-document-") as directory:
        path = Path(directory) / sanitize_filename(storage_key.rsplit("/", 1)[-1])
        path.write_bytes(read_file(storage_key))
        yield path


def download_name(filename: str) -> str:
    return sanitize_filename(filename).replace('"', "")
