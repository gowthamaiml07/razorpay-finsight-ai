"""Private application files. Callers authorize database records before using keys."""

import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit

import httpx

from app.core.config import settings
from app.core.errors import APIError


def object_key(namespace: str, key: str) -> str:
    parts = key.replace("\\", "/").split("/")
    if namespace not in {"uploads", "reports"} or len(parts) != 3 or any(
        not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,159}", part) for part in parts
    ):
        raise ValueError("invalid_storage_key")
    return "/".join((namespace, *parts))


def _remote() -> tuple[str, dict[str, str]]:
    base = (settings.supabase_url or "").rstrip("/")
    origin = urlsplit(base)
    bucket = settings.supabase_storage_bucket
    secret = settings.supabase_secret_key
    key = secret or settings.supabase_service_role_key
    if (
        origin.scheme != "https" or not origin.hostname or origin.netloc != origin.hostname
        or origin.path or origin.query or origin.fragment or not key
        or (secret and not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+", secret))
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bucket)
    ):
        raise APIError(503, "storage_configuration_invalid", "Private file storage is unavailable.")
    headers = {"apikey": key}
    if not secret:
        headers["Authorization"] = f"Bearer {key}"
    return f"{base}/storage/v1/object", headers


def _failure() -> APIError:
    return APIError(503, "storage_unavailable", "Private file storage is temporarily unavailable.")


def write(namespace: str, root: Path, key: str, content: bytes) -> None:
    name = object_key(namespace, key)
    if settings.storage_backend == "local":
        path = root / Path(name).relative_to(namespace)
        resolved = path.resolve()
        if not resolved.is_relative_to(root.resolve()):
            raise ValueError("invalid_storage_key")
        resolved.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=resolved.parent, delete=False) as temporary:
            staged = Path(temporary.name)
            try:
                temporary.write(content)
                temporary.close()
                os.replace(staged, resolved)
            finally:
                staged.unlink(missing_ok=True)
        return
    if len(content) > settings.storage_max_object_bytes:
        raise APIError(413, "storage_object_too_large", "The file exceeds the configured storage limit.")
    base, headers = _remote()
    url = f"{base}/{settings.supabase_storage_bucket}/{quote(name, safe='/')}"
    try:
        response = httpx.post(url, content=content, headers={
            **headers, "Content-Type": "application/octet-stream", "x-upsert": "true",
        }, timeout=20)
        response.raise_for_status()
    except httpx.HTTPError:
        raise _failure() from None


def _local_path(namespace: str, root: Path, key: str) -> Path:
    path = (root / Path(object_key(namespace, key)).relative_to(namespace)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("invalid_storage_key")
    return path


def read(namespace: str, root: Path, key: str) -> bytes:
    if settings.storage_backend == "local":
        return _local_path(namespace, root, key).read_bytes()
    name = object_key(namespace, key)
    base, headers = _remote()
    url = f"{base}/authenticated/{settings.supabase_storage_bucket}/{quote(name, safe='/')}"
    try:
        with httpx.stream("GET", url, headers=headers, timeout=20) as response:
            if response.status_code in {400, 404}:
                raise FileNotFoundError()
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                if len(content) + len(chunk) > settings.storage_max_object_bytes:
                    raise _failure()
                content.extend(chunk)
            return bytes(content)
    except httpx.HTTPError:
        raise _failure() from None


def remove(namespace: str, root: Path, key: str) -> None:
    if settings.storage_backend == "local":
        _local_path(namespace, root, key).unlink(missing_ok=True)
        return
    name = object_key(namespace, key)
    base, headers = _remote()
    try:
        with httpx.Client(timeout=20) as client:
            response = client.request("DELETE", f"{base}/{settings.supabase_storage_bucket}",
                                      headers=headers, json={"prefixes": [name]})
            response.raise_for_status()
    except httpx.HTTPError:
        raise _failure() from None
