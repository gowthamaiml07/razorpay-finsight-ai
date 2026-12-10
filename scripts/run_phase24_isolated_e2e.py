"""Run Playwright with a restored PostgreSQL database and copied app workspace."""

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import settings  # noqa: E402

BACKEND_PORT, FRONTEND_PORT = 8011, 3001
TABLES = (
    "alembic_version", "merchants", "transactions", "settlements", "settlement_items",
    "settlement_adjustments", "invoices", "invoice_items", "refunds", "tax_records",
    "event_publications", "auth_sessions",
)


def fingerprint(options, database, storage):
    results = {}
    with psycopg.connect(**options, dbname=database) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for table in TABLES:
            statement = sql.SQL(
                "SELECT count(*), md5(string_agg(digest, '' ORDER BY digest)) "
                "FROM (SELECT md5(row_to_json(t)::text) AS digest FROM {} AS t) AS hashes"
            ).format(sql.Identifier(table))
            results[table] = conn.execute(statement).fetchone()
    for folder in ("uploads", "reports"):
        source = storage / folder
        results[folder] = {
            path.relative_to(source).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(source.rglob("*")) if path.is_file()
        }
    return results


def wait_identity(port, token, process, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(f"http://localhost:{port}/api/v1/__phase24_isolation", timeout=2) as response:
                if response.read().decode() != token:
                    raise RuntimeError("Isolation identity mismatch")
                return
        except (OSError, URLError):
            time.sleep(0.5)
    raise RuntimeError(f"Isolated listener {port} failed its identity check")


def copy_workspace(scratch, token):
    for relative in ("backend/app", "tests", "frontend/app", "frontend/components", "frontend/lib",
                     "frontend/public", "frontend/node_modules", "node_modules",
                     "storage/uploads", "storage/reports", "storage/models", "storage/synthetic",
                     "data/manifests", "data/evaluation"):
        source = ROOT / relative
        if source.is_dir():
            shutil.copytree(source, scratch / relative,
                            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for relative in ("package.json", "package-lock.json", "storage/local/phase16_demo_credentials.json"):
        target = scratch / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
    for source in (ROOT / "frontend").iterdir():
        if source.is_file() and not source.name.startswith(".env") and source.suffix != ".tsbuildinfo":
            shutil.copy2(source, scratch / "frontend" / source.name)
    for path in (scratch / "tests").rglob("*.ts"):
        original = path.read_text(encoding="utf-8")
        updated = re.sub(r"(?<=:)8010\b", str(BACKEND_PORT), original)
        updated = re.sub(r"(?<=:)3000\b", str(FRONTEND_PORT), updated)
        path.write_text(updated, encoding="utf-8")
        if re.search(r"(?:localhost|127\.0\.0\.1):(3000|8010)\b", updated):
            raise RuntimeError("Development port found in isolated test sources")
    setup = scratch / "tests/auth/global-setup.ts"
    contents = setup.read_text(encoding="utf-8")
    marker = "  prepareScreenshotDirectory();"
    if contents.count(marker) != 1:
        raise RuntimeError("Could not install the Playwright isolation preflight")
    guard = f"""
  if (process.env.PHASE24_E2E_ID !== "{token}") throw new Error("Missing isolated run identity");
  for (const port of [{BACKEND_PORT}, {FRONTEND_PORT}]) {{
    const response = await fetch(`http://localhost:${{port}}/api/v1/__phase24_isolation`);
    if (!response.ok || await response.text() !== process.env.PHASE24_E2E_ID)
      throw new Error("Refusing to run mutation tests outside the isolated application");
  }}
"""
    setup.write_text(contents.replace(marker, guard + marker), encoding="utf-8")


def main():
    token = uuid4().hex[:12]
    database = f"finsight_ai_phase24_e2e_{token}"
    scratch = ROOT / f".phase24-e2e-{token}"
    evidence = ROOT / "storage" / "logs" / f"phase24_isolated_{token}"
    url = make_url(settings.database_url)
    if url.host not in {"localhost", "127.0.0.1", "::1"} or url.database != "finsight_ai":
        raise RuntimeError("Expected the local development database as a read-only source")
    for port in (BACKEND_PORT, FRONTEND_PORT):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    options = dict(host=url.host, port=url.port or 5432, user=url.username, password=url.password, connect_timeout=5)
    pg_env = dict(os.environ, PGPASSWORD=url.password or "", PGCONNECT_TIMEOUT="5")
    pg_args = ["--host", url.host, "--port", str(options["port"]), "--username", url.username, "--no-password"]
    tools = Path("C:/Program Files/PostgreSQL/17/bin")
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required")
    scratch.mkdir()
    evidence.mkdir(parents=True)
    processes = []
    created = False
    baseline = None
    result = 1

    def pg(tool, *args):
        completed = subprocess.run([str(tools / f"{tool}.exe"), *pg_args, *args],
                                   env=pg_env, capture_output=True, timeout=480)
        if completed.returncode:
            raise RuntimeError(f"{tool} failed with exit code {completed.returncode}")

    def launch(name, command, cwd):
        with (evidence / f"{name}.log").open("wb") as log:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        processes.append(process)
        return process

    print("Isolation run", token, "database", database, "evidence", evidence, flush=True)
    try:
        baseline = fingerprint(options, url.database, ROOT / "storage")
        (evidence / "development-before.json").write_text(json.dumps(baseline, indent=2), encoding="utf-8")
        print("Development database and storage baseline captured", flush=True)
        dump = scratch / "source.dump"
        pg("pg_dump", "--format=custom", "--file", str(dump), "--dbname", url.database)
        with psycopg.connect(**options, dbname="postgres", autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
            created = True
        pg("pg_restore", "--exit-on-error", "--single-transaction", "--no-owner",
           "--no-privileges", "--dbname", database, str(dump))
        dump.unlink()
        copy_workspace(scratch, token)
        restored = fingerprint(options, database, scratch / "storage")
        if restored != baseline:
            raise RuntimeError("Initial restored fingerprints differ from the development baseline")
        marker_path = scratch / "backend" / "phase24_launcher.py"
        marker_path.write_text(f"""
from pathlib import Path
import uvicorn
from sqlalchemy import text
from app.db.session import engine
from app.documents.storage import UPLOAD_ROOT
from app.services.reporting import REPORTS_ROOT
from app.main import app

root = Path(__file__).resolve().parents[1]
if root.name != ".phase24-e2e-{token}":
    raise RuntimeError("Unexpected isolated workspace")
if UPLOAD_ROOT.resolve() != root / "storage/uploads" or REPORTS_ROOT.resolve() != root / "storage/reports":
    raise RuntimeError("Unexpected isolated storage")
with engine.connect() as db:
    if db.scalar(text("select current_database()")) != "{database}":
        raise RuntimeError("Unexpected isolated database")

async def verified_app(scope, receive, send):
    if scope["type"] == "http" and scope["path"] == "/api/v1/__phase24_isolation":
        await send({{"type": "http.response.start", "status": 200, "headers": []}})
        await send({{"type": "http.response.body", "body": b"{token}"}})
        return
    await app(scope, receive, send)

if __name__ == "__main__":
    uvicorn.run(verified_app, host="127.0.0.1", port={BACKEND_PORT})
""", encoding="utf-8")
        backend = f"http://localhost:{BACKEND_PORT}"
        frontend = f"http://localhost:{FRONTEND_PORT}"
        env = dict(os.environ,
                   PYTHONPATH=str(scratch / "backend"),
                   DATABASE_URL=url.set(database=database).render_as_string(hide_password=False),
                   BACKEND_CORS_ORIGINS=f"{frontend},http://127.0.0.1:{FRONTEND_PORT}",
                   NEXT_PUBLIC_API_BASE_URL=backend, E2E_API_BASE_URL=backend,
                   NEXT_TELEMETRY_DISABLED="1",
                   SIMULATION_ENABLE_ON_STARTUP="false", AUTH_COOKIE_SECURE="false",
                   GEMINI_API_KEY=settings.gemini_api_key or "",
                   GEMINI_TIMEOUT_SECONDS=str(settings.gemini_timeout_seconds),
                   GEMINI_MODEL=settings.gemini_model, GEMINI_EMBEDDING_MODEL=settings.gemini_embedding_model,
                   GEMINI_MAX_RETRIES=str(settings.gemini_max_retries), PHASE24_E2E_ID=token,
                   PHASE24_E2E_PYTHON=sys.executable,
                   PLAYWRIGHT_JSON_OUTPUT_FILE=str(evidence / "initial.json"))
        next_cli = str(scratch / "frontend/node_modules/next/dist/bin/next")
        backend_proc = launch("backend", [sys.executable, str(marker_path)], scratch / "backend")
        wait_identity(BACKEND_PORT, token, backend_proc)
        if launch("frontend-build", [node, next_cli, "build"], scratch / "frontend").wait(timeout=300):
            raise RuntimeError("Isolated production build failed")
        frontend_proc = launch("frontend", [node, next_cli, "start", "--hostname", "127.0.0.1",
                                           "--port", str(FRONTEND_PORT)], scratch / "frontend")
        wait_identity(FRONTEND_PORT, token, frontend_proc)
        print("Isolation verified via both listeners. Backend PID", backend_proc.pid,
              "frontend PID", frontend_proc.pid, flush=True)
        playwright = scratch / "node_modules/@playwright/test/cli.js"
        filters = sys.argv[1:]
        if any(not re.fullmatch(r"[a-z0-9-]+\.spec\.ts(?::[0-9]+)?", path) for path in filters):
            raise RuntimeError("Pass only spec basenames with optional line numbers as filters")
        command = [node, str(playwright), "test", "--config", "tests/playwright.config.ts",
                   "--reporter=list,json", "--retries=1", *filters]
        result = launch("initial", command, scratch).wait()
        for name in ("initial.log", "initial.json"):
            report = evidence / name
            if report.is_file():
                sanitized = re.sub(
                    r"(?i)(finsight_(?:session|csrf)=|x-csrf-token:\s*)[A-Za-z0-9_.-]+",
                    r"\1[redacted]", report.read_text(encoding="utf-8"),
                )
                report.write_text(sanitized, encoding="utf-8")
        for phase in ("phase24_1a", "phase24_1b"):
            screenshots = scratch / "storage" / "screenshots" / phase
            if screenshots.is_dir():
                shutil.copytree(screenshots, ROOT / "storage" / "screenshots" / phase, dirs_exist_ok=True)
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   capture_output=True, check=False)
                else:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        try:
            if baseline is not None:
                after = fingerprint(options, url.database, ROOT / "storage")
                (evidence / "development-after.json").write_text(json.dumps(after, indent=2), encoding="utf-8")
                changed = [name for name in baseline if baseline[name] != after[name]]
                protection = {
                    "unchanged": not changed, "changed": changed,
                    "database_counts": {name: baseline[name][0] for name in TABLES},
                    "database_counts_after": {name: after[name][0] for name in TABLES},
                    "upload_files": len(baseline["uploads"]), "report_files": len(baseline["reports"]),
                }
                (evidence / "data-protection.json").write_text(json.dumps(protection, indent=2), encoding="utf-8")
                print("Development protection", protection, flush=True)
                if changed:
                    result = 1
        finally:
            if created:
                if not re.fullmatch(r"finsight_ai_phase24_e2e_[0-9a-f]{12}", database):
                    raise RuntimeError("Refusing to drop an unexpected database")
                with psycopg.connect(**options, dbname="postgres", autocommit=True) as admin:
                    admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))
            if scratch.resolve().parent != ROOT or scratch.name != f".phase24-e2e-{token}":
                raise RuntimeError("Refusing to remove an unexpected path")
            for attempt in range(6):
                try:
                    shutil.rmtree(scratch)
                    break
                except PermissionError:
                    if attempt == 5:
                        raise
                    time.sleep(1)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
