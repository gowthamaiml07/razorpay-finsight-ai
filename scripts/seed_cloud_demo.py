"""Generate the reduced synthetic dataset in an explicitly isolated database."""

import argparse
import getpass
import hashlib
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import make_url, select, text

from app.auth.password import hash_password
from app.core.config import settings
from app.core.enums import UserRole
from app.documents import storage
from app.models.common import new_id
from app.models.dataset import DatasetRun
from app.models.document import Document
from app.models.knowledge import KnowledgeChunk, KnowledgeSource
from app.models.merchant import Merchant, User
from app.services.data_generation.config import CLOUD_RUN_KEY, CLOUD_SPECS
from app.services.data_generation.generator import DatasetGenerator


def synthetic_documents(db, merchant: str):
    return db.scalars(select(Document).where(
        Document.merchant_id == merchant,
        Document.storage_path.like("storage/synthetic/%"),
    ))


def checked_content(doc: Document) -> bytes:
    content = (ROOT / doc.storage_path).read_bytes()
    if storage.checksum(content) != doc.checksum:
        raise RuntimeError("Synthetic document checksum mismatch.")
    return content


def publish_synthetic_documents(db, merchant: str) -> None:
    for doc in synthetic_documents(db, merchant):
        content = checked_content(doc)
        doc.storage_key = f"{merchant}/{doc.id}/{storage.sanitize_filename(doc.original_filename)}"
        storage.write_file(doc.storage_key, content)


def seed_reviewed_documents(db, merchant: str) -> None:
    for doc in synthetic_documents(db, merchant):
        checked_content(doc)
        doc.review_status = "accepted"
        source = KnowledgeSource(
            id=new_id(), merchant_id=merchant, source_type="document", source_ref=doc.id,
            document_id=doc.id, title=doc.original_filename, content_checksum=doc.checksum,
            verification_status="unverified", index_status="completed", chunk_count=1,
            source_metadata={"keyword_only": True, "review_status": "accepted", "synthetic": True},
        )
        db.add(source)
        db.flush()
        excerpt = (
            f"This reviewed synthetic {doc.document_type.value.replace('_', ' ')} identifies the demo merchant "
            "and document type. It is a demonstration reference. Financial values come from the application ledger."
        )
        db.add(KnowledgeChunk(
            merchant_id=merchant, source_id=source.id, chunk_index=0, content=excerpt,
            content_checksum=hashlib.sha256(excerpt.encode()).hexdigest(), chunk_size=len(excerpt),
            source_metadata={"page": 1, "synthetic": True}, untrusted=True,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--isolated-local", action="store_true")
    modes.add_argument("--neon-database-only", action="store_true")
    args = parser.parse_args()
    url = make_url(os.environ.get("DATABASE_URL") or "sqlite://")
    loopback = (
        args.isolated_local and url.host in {"localhost", "127.0.0.1"}
        and re.fullmatch(r"finsight_phase25a1_[0-9a-f]{12}", args.database)
    )
    neon = (url.host or "").endswith(".neon.tech") and url.query.get("sslmode") == "verify-full"
    production = args.database == "neondb" and url.username == "neondb_owner" and bool(
        re.fullmatch(r"ep-[a-z0-9-]+\.(?:c-\d+\.)?ap-southeast-1\.aws\.neon\.tech", url.host or "")
    ) and "-pooler." not in (url.host or "")
    database_only = args.neon_database_only and production and neon
    cloud = (
        not (args.isolated_local or args.neon_database_only)
        and (args.database == "finsight_cloud_demo" or production) and neon
        and settings.storage_backend == "supabase"
    )
    if url.drivername != "postgresql+psycopg" or url.database != args.database or not (loopback or cloud or database_only):
        raise SystemExit("Use the dedicated verified Neon target or a disposable Phase 25A.1 loopback database.")

    from app.db.session import SessionLocal

    if loopback:
        storage.UPLOAD_ROOT = ROOT / "storage" / "synthetic" / args.database / "uploads"
    merchant = CLOUD_SPECS[0].id
    with SessionLocal() as guard:
        if guard.scalar(text("SELECT current_database()")) != args.database:
            raise SystemExit("Database identity does not match.")
        if not guard.scalar(text("SELECT pg_try_advisory_xact_lock(250001)")):
            raise SystemExit("A cloud seed is already running.")
        if set(guard.scalars(select(Merchant.id))) - {merchant}:
            raise SystemExit("The target contains unrelated merchants.")
        with SessionLocal() as db:
            existing = db.scalar(select(DatasetRun).where(DatasetRun.run_key == CLOUD_RUN_KEY))
            if existing is None:
                from app.services.financial import MerchantService

                MerchantService(db).ensure_demo_merchant()
                result = DatasetGenerator(
                    db, merchant_specs=CLOUD_SPECS, run_key=CLOUD_RUN_KEY,
                    document_subdirectory="phase25c-neondb" if production else args.database,
                ).generate()
                print("Seed counts:", result["counts"])
            else:
                print("Existing seed retained:", existing.counts)
            ready = db.scalar(select(DatasetRun.id).where(DatasetRun.run_key == f"{CLOUD_RUN_KEY}-reviewed"))
            if not database_only:
                unstored = any(not doc.storage_key for doc in synthetic_documents(db, merchant))
                if unstored:
                    publish_synthetic_documents(db, merchant)
            if not ready:
                seed_reviewed_documents(db, merchant)
                base = db.scalar(select(DatasetRun).where(DatasetRun.run_key == CLOUD_RUN_KEY))
                db.add(DatasetRun(
                    id=new_id(), run_key=f"{CLOUD_RUN_KEY}-reviewed", seed=base.seed,
                    anchor_date=base.anchor_date, started_at=base.started_at, completed_at=base.completed_at,
                    status="completed",
                ))
            email = "viewer@demo.finsight.local"
            if cloud and not db.scalar(select(User.id).where(User.email == email, User.merchant_id == merchant)):
                password = getpass.getpass("Choose a private demo viewer password: ")
                if len(password) < 16:
                    raise SystemExit("Use at least sixteen characters.")
                db.add(User(id=new_id(), merchant_id=merchant, email=email, full_name="Synthetic demo viewer",
                            role=UserRole.VIEWER.value, password_hash=hash_password(password), is_active=True))
            db.commit()


if __name__ == "__main__":
    main()
