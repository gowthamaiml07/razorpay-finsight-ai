from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any

from phase17_common import (
    API_URL,
    BACKEND_URL,
    FRONTEND_URL,
    ResponseData,
    json_body,
)

APP_VERSION = "1.0.0-phase18"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Document processing results are deterministic demonstrations for review and "
    "do not create real financial records, tax filings, bank instructions or accounting advice."
)
EXTRACTION_VERSION = "phase18-document-extraction-v1"
CLASSIFIER_VERSION = "phase18-classifier-v1"
MATCHING_VERSION = "phase18-matching-v1"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def idempotency_key(prefix: str) -> str:
    return f"phase18-{prefix}-{uuid.uuid4().hex}"


def upload_document(client: Any, filename: str, content: bytes, content_type: str = "text/plain") -> ResponseData:
    boundary = f"----phase18{uuid.uuid4().hex}"
    safe_name = filename.replace('"', "").replace("\r", "").replace("\n", "")
    parts = [
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'.encode(),
        f"Content-Type: {content_type}\r\n\r\n".encode(),
        content,
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ]
    body = b"".join(parts)
    url = f"{API_URL}/documents/upload"
    headers = {
        "Accept": "application/json",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Origin": FRONTEND_URL,
        "X-Requested-With": "Phase18Verifier",
        "User-Agent": "finsight-phase18-verifier",
    }
    if getattr(client, "csrf_token", None):
        headers["X-CSRF-Token"] = client.csrf_token
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    started = datetime.now(timezone.utc)
    try:
        response = client.opener.open(request, timeout=180)
    except urllib.error.HTTPError as exc:
        response = exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{getattr(client, 'label', 'client')} upload could not reach the backend") from exc
    status = int(getattr(response, "status", None) or response.code)
    raw = response.read(4_000_000)
    response_headers = {str(key).lower(): str(value) for key, value in response.headers.items()}
    elapsed_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000
    response.close()
    result = ResponseData(
        status=status,
        body=raw,
        headers=response_headers,
        elapsed_ms=round(elapsed_ms, 2),
        url=url,
        method="POST",
    )
    if status == 200:
        payload = json_body(result)
        rotated = payload.get("csrf_token")
        if isinstance(rotated, str) and rotated:
            client.csrf_token = rotated
    return result
