"""Create, migrate, measure and drop the dedicated disposable reduced-seed database."""

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings
from app.knowledge.retrieval import RAGRetrievalService
from app.schemas.rag import RetrievalFiltersIn
from app.services.data_generation.config import CLOUD_SPECS


def verify_keyword_evidence(target):
    engine = create_engine(target)
    try:
        with Session(engine) as session:
            retrieval = RAGRetrievalService(session)
            merchant = CLOUD_SPECS[0].id
            eligible = RetrievalFiltersIn(source_type="document", verification_status="unverified")
            rows, count = retrieval._candidate_chunks(merchant, eligible, "synthetic", set())
            assert count == 10
            assert all(chunk.untrusted and source.document_id and embedding is None
                       for chunk, source, embedding in rows)
            scores = retrieval._keyword_scores(rows, "synthetic", set())
            assert len(scores) == count and all(score > 0 for score in scores.values())
            vector_scores, trace = retrieval._vector_scores(rows, "synthetic", "hybrid")
            assert not vector_scores and not trace["used"]
            verified = eligible.model_copy(update={"verification_status": "verified"})
            assert retrieval._candidate_chunks(merchant, verified, "synthetic", set())[1] == 0
            assert retrieval._candidate_chunks(str(uuid4()), eligible, "synthetic", set())[1] == 0
    finally:
        engine.dispose()


def main():
    source = make_url(settings.database_url)
    if source.host not in {"localhost", "127.0.0.1"}:
        raise SystemExit("A loopback PostgreSQL server is required.")
    name = f"finsight_phase25a1_{uuid4().hex[:12]}"
    options = dict(host=source.host, port=source.port or 5432, user=source.username, password=source.password)
    target = source.set(database=name)
    env = dict(os.environ, DATABASE_URL=target.render_as_string(hide_password=False), STORAGE_BACKEND="local")
    with psycopg.connect(**options, dbname="postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT / "backend", env=env, check=True)
            seed = [sys.executable, "scripts/seed_cloud_demo.py", "--database", name, "--isolated-local"]
            for _ in range(2):
                subprocess.run(seed, cwd=ROOT, env=env, check=True)
            subprocess.run([sys.executable, "scripts/validate_dataset.py", "--run-key", "finsight-cloud-reduced-v1",
                            "--output", "data/manifests/validation_report_phase25a1.json"], cwd=ROOT, env=env, check=True)
            verify_keyword_evidence(target)
            with psycopg.connect(**options, dbname=name) as db:
                assert db.execute("SELECT current_database()").fetchone()[0] == name
                total = db.execute("SELECT pg_database_size(current_database())").fetchone()[0]
                tables = db.execute("""
                    SELECT relname, pg_table_size(relid), pg_indexes_size(relid)
                    FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC
                """).fetchall()
                vectors = db.execute("SELECT count(*) FROM knowledge_embeddings").fetchone()[0]
                chunks = db.execute("SELECT count(*) FROM knowledge_chunks").fetchone()[0]
                evidence = {"database_bytes": total, "tables_table_and_index_bytes": tables,
                            "vector_rows": vectors, "keyword_evidence_chunks": chunks}
                print(json.dumps(evidence))
                (ROOT / "data/manifests/phase25a1_database_sizes.json").write_text(json.dumps(evidence, indent=2))
                assert total < 500_000_000 and chunks >= 10
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()
