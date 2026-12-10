"""Verify Phase 25D using the private Supabase bucket and Phase 25C Neon dataset."""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from unittest.mock import patch
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from run_phase25c_neon import ROOT, connection_url, verify_identity

BUCKET = "finsight-private"
OBJECT_LIMIT = 32 * 1024 * 1024


def configure_storage():
    config = dotenv_values(ROOT / "backend/.env.supabase.local", interpolate=False)
    origin = (config.get("SUPABASE_URL") or "").rstrip("/")
    parsed = urlsplit(origin)
    key = config.get("SUPABASE_SECRET_KEY") or ""
    if (
        parsed.scheme != "https"
        or not re.fullmatch(r"[a-z0-9]+\.supabase\.co", parsed.netloc)
        or parsed.path or parsed.query or parsed.fragment
        or not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+", key)
        or config.get("SUPABASE_STORAGE_BUCKET") != BUCKET
        or config.get("STORAGE_BACKEND") != "supabase"
        or config.get("STORAGE_MAX_OBJECT_BYTES") != str(OBJECT_LIMIT)
    ):
        raise SystemExit("The ignored Supabase file does not match the expected HTTPS project, secret key and bucket settings.")
    os.environ.update(
        SUPABASE_URL=origin, SUPABASE_SECRET_KEY=key, SUPABASE_SERVICE_ROLE_KEY="",
        STORAGE_BACKEND="supabase", SUPABASE_STORAGE_BUCKET=BUCKET, STORAGE_MAX_OBJECT_BYTES=str(OBJECT_LIMIT),
    )
    return origin, {"apikey": key}


def verify_bucket(client, origin, headers):
    response = client.get(f"{origin}/storage/v1/bucket/{BUCKET}", headers=headers)
    if response.status_code != 200:
        raise SystemExit(f"Supabase bucket metadata returned HTTP {response.status_code}.")
    info = response.json()
    if info.get("id") != BUCKET or info.get("public") is not False:
        raise SystemExit("The requested Supabase bucket could not be confirmed private.")
    limit = info.get("file_size_limit")
    if limit != OBJECT_LIMIT:
        raise SystemExit(f"The private bucket limit is {limit if isinstance(limit, int) else 'unset'} bytes; expected {OBJECT_LIMIT}.")
    mime_types = info.get("allowed_mime_types")
    if mime_types and "application/octet-stream" not in mime_types and "application/*" not in mime_types and "*/*" not in mime_types:
        raise SystemExit("The private bucket MIME restrictions do not permit backend uploads.")
    print(f"Verified private Supabase bucket, {limit} byte limit and compatible MIME configuration.", flush=True)


def verify_anonymous_denial(client, origin, namespace, key):
    object_path = quote(f"{namespace}/{key}", safe="/")
    for route in ("public/", "authenticated/", ""):
        response = client.get(f"{origin}/storage/v1/object/{route}{BUCKET}/{object_path}")
        if response.status_code not in {400, 401, 403, 404}:
            raise SystemExit(f"Anonymous object access returned unexpected HTTP {response.status_code}.")


def verify_cross_merchant_denial(read_operation):
    from app.core.errors import APIError

    with patch("app.core.private_storage.read", side_effect=RuntimeError("cross-merchant Storage request")):
        try:
            read_operation()
        except APIError as error:
            if error.status_code == 404:
                return
            raise
    raise SystemExit("Cross-merchant download was not denied.")


def publish_documents(engine, client, origin, merchant):
    from app.core.private_storage import object_key
    from app.documents import storage
    from app.documents.service import DocumentService
    from app.models.document import Document

    synthetic_root = (ROOT / "storage/synthetic/phase25c-neondb").resolve()
    scope = select(Document).where(
        Document.merchant_id == merchant,
        Document.review_status == "accepted",
        Document.storage_path.like("storage/synthetic/phase25c-neondb/%"),
    )
    with Session(engine) as db, db.begin():
        if not db.scalar(text("SELECT pg_try_advisory_xact_lock(250001)")):
            raise SystemExit("Another cloud seed or storage run is active.")
        documents = list(db.scalars(scope.with_for_update()))
        if len(documents) != 10:
            raise SystemExit("Expected exactly ten reviewed synthetic document rows in Neon.")
        for doc in documents:
            path = (ROOT / doc.storage_path).resolve()
            filename = storage.sanitize_filename(doc.original_filename)
            key = doc.storage_key or f"{merchant}/{doc.id}/{filename}"
            _, key_merchant, _, key_filename = object_key("uploads", key).split("/")
            if (
                not path.is_relative_to(synthetic_root)
                or path.suffix.lower() != ".pdf"
                or doc.mime_type != "application/pdf"
                or (key_merchant, key_filename) != (merchant, filename)
            ):
                raise SystemExit("Unexpected synthetic file path, MIME type or existing Neon mapping.")
            content = path.read_bytes()
            if not content.startswith(b"%PDF-") or len(content) != doc.file_size or sha256(content).hexdigest() != doc.checksum:
                raise SystemExit("A local synthetic PDF does not match its Neon metadata.")
            try:
                remote = storage.read_file(key)
            except FileNotFoundError:
                storage.write_file(key, content)
                remote = storage.read_file(key)
            if sha256(remote).hexdigest() != doc.checksum:
                raise SystemExit("A Supabase PDF does not match the checksum in Neon.")
            doc.storage_key = key
            verify_anonymous_denial(client, origin, "uploads", key)

    foreign_merchant = str(uuid4())
    with Session(engine) as db:
        documents = list(db.scalars(scope))
        service = DocumentService(db)
        for doc in documents:
            download, mime, _ = service.download(merchant, doc.id)
            if not doc.storage_key or mime != "application/pdf" or sha256(download).hexdigest() != doc.checksum:
                raise SystemExit("A persisted Neon document mapping failed the application download check.")
            verify_cross_merchant_denial(lambda: service.download(foreign_merchant, doc.id))
    print("Verified 10 persistent Neon mappings, matching PDF checksums and private document access.", flush=True)
    return len(documents)


def verify_reports(engine, client, origin, merchant):
    from app.core import private_storage, tenant_context
    from app.models.reporting import GeneratedReport
    from app.services import reporting
    from app.services.report_exports import export_bytes

    now = datetime.now(timezone.utc)
    foreign_merchant = str(uuid4())
    verified = []
    for format in ("csv", "xlsx", "pdf"):
        report_id = str(uuid4())
        file_name = f"phase25d-synthetic-verification.{format}"
        key = f"{merchant}/{report_id}/{file_name}"
        payload = export_bytes(
            format, [{"key": "label", "label": "Label"}], [{"label": "Synthetic storage probe"}],
            {}, {}, {}, {"label": "Phase 25D storage verification"}, [], [], [], "Synthetic storage verification",
        )
        try:
            private_storage.write("reports", reporting.REPORTS_ROOT, key, payload)
            verify_anonymous_denial(client, origin, "reports", key)
            with Session(engine) as db:
                db.add(GeneratedReport(
                    id=report_id, merchant_id=merchant, idempotency_key=report_id,
                    name="Phase 25D synthetic verification", template_id="storage-verification",
                    report_status="completed", export_format=format, period_start=now, period_end=now,
                    period_label="Storage verification", date_basis="generated_at", file_name=file_name,
                    storage_path=key, file_size=len(payload), checksum=sha256(payload).hexdigest(),
                ))
                db.flush()
                with tenant_context.merchant_scope(merchant):
                    content, report = reporting.download_content(db, report_id)
                    if sha256(content).hexdigest() != report.checksum:
                        raise SystemExit("A report read through the application did not match the exported bytes.")
                with tenant_context.merchant_scope(foreign_merchant):
                    verify_cross_merchant_denial(lambda: reporting.download_content(db, report_id))
                db.rollback()
        finally:
            private_storage.remove("reports", reporting.REPORTS_ROOT, key)
        try:
            private_storage.read("reports", reporting.REPORTS_ROOT, key)
        except FileNotFoundError:
            verified.append(format)
        else:
            raise SystemExit("A temporary report object remained after cleanup.")
    print("Verified CSV, XLSX and PDF report storage, owner downloads, merchant isolation and probe cleanup.", flush=True)
    return verified


def verify_storage(client, origin):
    url = connection_url()
    os.environ.update(DATABASE_URL=url.render_as_string(hide_password=False), GEMINI_API_KEY="")
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services.data_generation.config import CLOUD_SPECS

    engine = create_engine(url, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            verify_identity(connection)
        merchant = CLOUD_SPECS[0].id
        documents = publish_documents(engine, client, origin, merchant)
        formats = verify_reports(engine, client, origin, merchant)
    finally:
        engine.dispose()
    manifest = {
        "bucket": BUCKET, "private": True, "object_limit_bytes": OBJECT_LIMIT,
        "mapped_documents": documents, "pdf_checksums_passed": documents,
        "anonymous_access_denied": True, "cross_merchant_access_denied": True,
        "report_formats_verified": formats, "report_probes_removed": True,
    }
    (ROOT / "data/manifests/phase25d_supabase_verification.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    origin, headers = configure_storage()
    with httpx.Client(timeout=20) as client:
        verify_bucket(client, origin, headers)
        if not args.preflight:
            verify_storage(client, origin)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        original = getattr(error, "orig", error)
        status = getattr(getattr(error, "response", None), "status_code", None)
        if status is None:
            status = getattr(error, "status_code", None)
        suffix = f", HTTP {status}" if isinstance(status, int) else ""
        raise SystemExit(f"Phase 25D verification failed ({type(original).__name__}{suffix}); sensitive diagnostics suppressed.") from None
