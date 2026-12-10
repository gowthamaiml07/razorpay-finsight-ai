"""Run Neon-only Phase 25C checks without exporting or printing credentials."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import certifi
from dotenv import dotenv_values
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "neondb"
ROLE = "neondb_owner"
EXPECTED_COUNTS = {
    "transactions": 8000, "settlements": 157, "refunds": 480, "invoices": 600,
    "reviewed_documents": 10, "knowledge_chunks": 10, "knowledge_embeddings": 0,
}


def connection_url():
    raw = dotenv_values(ROOT / "backend/.env.neon.local", interpolate=False).get("DATABASE_URL")
    if not raw:
        raise SystemExit("The ignored Neon file has no DATABASE_URL value.")
    url = make_url(raw)
    if (
        url.drivername not in {"postgresql", "postgresql+psycopg"}
        or url.database != DATABASE or url.username != ROLE or not url.password
        or not re.fullmatch(r"ep-[a-z0-9-]+\.(?:c-\d+\.)?ap-southeast-1\.aws\.neon\.tech", url.host or "")
        or "-pooler." in url.host or url.port not in {None, 5432}
        or set(url.query) - {"sslmode", "channel_binding", "sslrootcert", "connect_timeout"}
    ):
        raise SystemExit("The saved URL does not match the direct Singapore Neon target for Phase 25C.")
    return url.set(drivername="postgresql+psycopg", query={
        "sslmode": "verify-full", "sslrootcert": certifi.where(), "channel_binding": "require",
        "connect_timeout": "15",
    })


def verify_identity(connection):
    database, role = connection.execute(text("SELECT current_database(), current_user")).one()
    tls = connection.connection.driver_connection.pgconn.ssl_in_use
    if (database, role, tls) != (DATABASE, ROLE, True):
        raise SystemExit("The connection does not match the expected Neon database, role and TLS state.")
    print(f"Verified {database}, role {role}, direct Singapore endpoint and client TLS.", flush=True)


def migrate(engine, env):
    with engine.connect() as connection:
        verify_identity(connection)
        versions = connection.scalar(text("SELECT to_regclass('public.alembic_version') IS NOT NULL"))
        if not versions:
            tables = connection.scalar(text("""
                SELECT count(*) FROM pg_tables WHERE schemaname = 'public'
            """))
            if tables:
                raise SystemExit("The unversioned target already has application tables; migration stopped.")
    migration = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                               cwd=ROOT / "backend", env=env, capture_output=True)
    if migration.returncode:
        raise SystemExit("Neon Alembic upgrade failed; credential-bearing diagnostics were suppressed.")
    with engine.connect() as connection:
        verify_identity(connection)
        revision = connection.scalar(text("SELECT version_num FROM public.alembic_version"))
        if not revision or not re.fullmatch(r"[a-f0-9]{12}", revision):
            raise SystemExit("The Neon migration revision could not be verified.")
        print(f"Neon Alembic revision: {revision}.")


def seed_snapshot(engine):
    with engine.connect() as connection:
        counts = connection.execute(text("""
            SELECT (SELECT count(*) FROM transactions) AS transactions,
                   (SELECT count(*) FROM settlements) AS settlements,
                   (SELECT count(*) FROM refunds) AS refunds,
                   (SELECT count(*) FROM invoices) AS invoices,
                   (SELECT count(*) FROM documents WHERE review_status = 'accepted') AS reviewed_documents,
                   (SELECT count(*) FROM knowledge_chunks) AS knowledge_chunks,
                   (SELECT count(*) FROM knowledge_embeddings) AS knowledge_embeddings
        """)).mappings().one()
        runs = connection.execute(text("""
            SELECT id, run_key FROM dataset_runs
            WHERE run_key IN ('finsight-cloud-reduced-v1', 'finsight-cloud-reduced-v1-reviewed')
            ORDER BY run_key
        """)).all()
        if counts != EXPECTED_COUNTS or len(runs) != 2:
            raise SystemExit("The seeded database does not match the expected cloud counts or run markers.")
        return dict(counts), runs


def execute_script(env, arguments, failure):
    result = subprocess.run([sys.executable, *arguments], cwd=ROOT, env=env, capture_output=True)
    if result.returncode:
        raise SystemExit(failure)


def seed_and_verify(engine, url, env):
    seed = ["scripts/seed_cloud_demo.py", "--database", DATABASE, "--neon-database-only"]
    with engine.connect() as connection:
        verify_identity(connection)
    execute_script(env, seed, "Neon reduced seeding failed; credential-bearing diagnostics were suppressed.")
    first = seed_snapshot(engine)
    print(f"Expected seed counts verified: {first[0]}.", flush=True)
    execute_script(env, seed, "The second Neon reduced seed run failed.")
    if seed_snapshot(engine) != first:
        raise SystemExit("Counts or run identities changed after the second seed invocation.")
    print("Second seed invocation retained the same counts and run identities.", flush=True)

    report = ROOT / "data/manifests/validation_report_phase25c.json"
    execute_script(env, ["scripts/validate_dataset.py", "--run-key", "finsight-cloud-reduced-v1",
                         "--output", str(report)], "The financial validator failed; review the local report if generated.")
    checks = json.loads(report.read_text(encoding="utf-8"))["checks"]
    if len(checks) != 23:
        raise SystemExit("The financial validator did not produce 23 checks.")
    print("Financial integrity: 23/23 checks passed.", flush=True)

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.update(DATABASE_URL=env["DATABASE_URL"], GEMINI_API_KEY="")
    from verify_cloud_seed import verify_keyword_evidence

    verify_keyword_evidence(url)
    print("Keyword retrieval, untrusted evidence and tenant isolation verified.", flush=True)

    with engine.connect() as connection:
        total = connection.scalar(text("SELECT pg_database_size(current_database())"))
        relations = connection.execute(text("""
            SELECT relname, pg_table_size(relid), pg_indexes_size(relid)
            FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC
        """)).all()
        if total >= 500_000_000:
            raise SystemExit("The remote database exceeds the reduced seed size target.")
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        version = connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        distance = connection.scalar(text("SELECT '[1,2,3]'::vector <-> '[1,2,3]'::vector"))
        if not version or distance != 0:
            raise SystemExit("The pgvector compatibility probe failed.")
        connection.rollback()
    summary = {
        "database_bytes": total, "relation_table_and_index_bytes": [list(row) for row in relations],
        "counts": first[0], "financial_checks": len(checks), "idempotent": True, "pgvector_probe_version": version,
    }
    (ROOT / "data/manifests/phase25c_neon_verification.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Neon database size: {total} bytes. pgvector {version} compatibility verified in a rolled-back transaction.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "migrate", "seed-verify"))
    args = parser.parse_args()
    url = connection_url()
    engine = create_engine(url, poolclass=NullPool, hide_parameters=True)
    env = dict(os.environ, DATABASE_URL=url.render_as_string(hide_password=False), GEMINI_API_KEY="",
               STORAGE_BACKEND="local", SIMULATION_ENABLE_ON_STARTUP="false")
    env["FINSIGHT_MIGRATION_DATABASE_URL"] = env["DATABASE_URL"]
    if args.action == "migrate":
        migrate(engine, env)
    elif args.action == "seed-verify":
        seed_and_verify(engine, url, env)
    else:
        with engine.connect() as connection:
            verify_identity(connection)
            print(f"Database bytes: {connection.scalar(text('SELECT pg_database_size(current_database())'))}.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        original = getattr(error, "orig", error)
        code = getattr(original, "sqlstate", None)
        diagnostic = str(original).lower()
        reason = next((label for phrase, label in (
            ("password authentication failed", "database authentication failed"),
            ("certificate", "TLS certificate validation failed"),
            ("timeout", "connection timed out"),
            ("translate host name", "DNS resolution failed"),
        ) if phrase in diagnostic), "details suppressed")
        raise SystemExit(f"Neon check failed ({type(original).__name__}, {code or 'no SQLSTATE'}): {reason}.") from None
