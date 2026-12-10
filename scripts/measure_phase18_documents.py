from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text

from phase17_common import (
    API_URL,
    BACKEND_URL,
    FRONTEND_URL,
    ApiFailure,
    find_identifier,
    json_body,
    login,
)
from phase18_common import (
    APP_VERSION,
    CLASSIFIER_VERSION,
    EXTRACTION_VERSION,
    MATCHING_VERSION,
    SYNTHETIC_NOTICE,
    utc_now,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.db.session import engine  # noqa: E402

MANIFEST_PATH = ROOT / "data" / "manifests" / "phase18_documents_performance.json"


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 2)


def latency_summary(samples: list[float]) -> dict[str, Any]:
    return {
        "samples": len(samples),
        "min_ms": round(min(samples), 2) if samples else None,
        "median_ms": round(statistics.median(samples), 2) if samples else None,
        "p95_ms": percentile(samples, 0.95),
        "max_ms": round(max(samples), 2) if samples else None,
    }


def measure_request(
    client: Any,
    method: str,
    path: str,
    *,
    samples: int = 3,
    accept: str = "application/json",
    expected: tuple[int, ...] = (200,),
) -> dict[str, Any]:
    timings: list[float] = []
    statuses: list[int] = []
    for _ in range(samples):
        response = client.request(method, path, expected=expected, accept=accept, quiet=True)
        statuses.append(response.status)
        timings.append(response.elapsed_ms)
    return {"method": method.upper(), "path": path, "statuses": statuses, **latency_summary(timings)}


def explain_query(name: str, sql: str, merchant_id: str) -> dict[str, Any]:
    started = __import__("time").perf_counter()
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"), {"merchant_id": merchant_id}
            )
            plan = result.scalar_one()
    except Exception as exc:
        return {
            "name": name,
            "outcome": "unavailable",
            "client_wall_ms": round((__import__("time").perf_counter() - started) * 1000, 2),
            "reason": type(exc).__name__,
        }
    root = plan[0] if isinstance(plan, list) and plan and isinstance(plan[0], dict) else {}
    return {
        "name": name,
        "outcome": "measured",
        "client_wall_ms": round((__import__("time").perf_counter() - started) * 1000, 2),
        "postgresql_execution_time_ms": root.get("Execution Time"),
        "postgresql_planning_time_ms": root.get("Planning Time"),
        "statement": "read-only SELECT with bound merchant_id and LIMIT 200",
    }


def historical_processing_throughput(jobs: dict[str, Any]) -> dict[str, Any]:
    durations: list[float] = []
    for item in jobs.get("items", []):
        if item.get("status") != "completed" or not item.get("started_at") or not item.get("completed_at"):
            continue
        try:
            started = datetime.fromisoformat(str(item["started_at"]).replace("Z", "+00:00"))
            finished = datetime.fromisoformat(str(item["completed_at"]).replace("Z", "+00:00"))
            durations.append((finished - started).total_seconds())
        except ValueError:
            continue
    duration_sum = sum(durations)
    return {
        "completed_jobs_with_duration": len(durations),
        "recorded_duration_seconds": round(duration_sum, 6),
        "jobs_per_second": round(len(durations) / duration_sum, 2) if duration_sum > 0 else None,
        "limitation": (
            "Processing jobs complete in milliseconds; throughput is derived from recorded job timestamps rather than a synthetic workload."
            if duration_sum <= 0
            else None
        ),
    }


def main() -> int:
    issues: list[str] = []
    owner = login("measure-phase18-owner", "owner", quiet=True)
    session = json_body(owner.request("GET", "/auth/session", quiet=True))
    merchant_id = str(session.get("merchant_id") or "")
    if not merchant_id:
        issues.append("Authenticated session did not disclose a merchant context")
    health = json_body(owner.request("GET", "/health", quiet=True))
    if health.get("version") != APP_VERSION:
        issues.append(f"Unexpected application version: {health.get('version')}")
    simulation = json_body(owner.request("GET", "/simulation/status", quiet=True))
    if simulation.get("status") != "stopped":
        issues.append(f"Simulator was not stopped at performance measurement start: {simulation.get('status')}")

    page_measurements = [
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=library", accept="text/html"),
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=upload", accept="text/html"),
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=processing", accept="text/html"),
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=review", accept="text/html"),
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=evidence", accept="text/html"),
        measure_request(owner, "GET", f"{FRONTEND_URL}/documents?view=templates", accept="text/html"),
    ]
    api_paths = [
        "/documents/capabilities",
        "/documents/templates",
        "/documents/analytics",
        "/documents?view=library&page=1&page_size=25",
        "/documents?view=upload&page=1&page_size=25",
        "/documents?view=processing&page=1&page_size=25",
        "/documents?view=review&page=1&page_size=25",
        "/documents?view=templates&page=1&page_size=25",
        "/documents?view=evidence&page=1&page_size=25",
        "/documents/jobs?limit=200",
    ]
    api_measurements = [measure_request(owner, "GET", path) for path in api_paths]
    export_measurements = [
        measure_request(owner, "GET", "/documents/export?format=csv", accept="application/octet-stream"),
        measure_request(owner, "GET", "/documents/export?format=xlsx", accept="application/octet-stream"),
        measure_request(owner, "GET", "/documents/export?format=pdf", accept="application/octet-stream"),
    ]

    documents = json_body(owner.request("GET", "/documents?page=1&page_size=5", quiet=True))
    document_id = find_identifier(documents.get("items") or [], ("id",))
    detail_measurements: list[dict[str, Any]] = []
    if document_id:
        detail_paths = [
            f"/documents/{document_id}",
            f"/documents/{document_id}/evidence",
            f"/documents/{document_id}/fields",
            f"/documents/{document_id}/chunks",
            f"/documents/{document_id}/financial-matches",
            f"/documents/{document_id}/assistant-context",
            f"/documents/{document_id}/audit",
        ]
        detail_measurements = [measure_request(owner, "GET", path) for path in detail_paths]
    else:
        issues.append("No document identifier was available for bounded detail measurements")

    jobs = json_body(owner.request("GET", "/documents/jobs?limit=200", quiet=True))
    throughput = historical_processing_throughput(jobs)
    db_explanations = [
        explain_query(
            "document_library_scan",
            "SELECT id, document_type, processing_status, review_status, uploaded_at "
            "FROM documents WHERE merchant_id = :merchant_id ORDER BY uploaded_at DESC LIMIT 200",
            merchant_id,
        ),
        explain_query(
            "document_evidence_scan",
            "SELECT id, document_id, page_number, chunk_index, created_at FROM document_chunks "
            "WHERE merchant_id = :merchant_id ORDER BY created_at DESC LIMIT 200",
            merchant_id,
        ),
        explain_query(
            "document_job_scan",
            "SELECT id, document_id,status,stage,queued_at,completed_at FROM document_processing_jobs "
            "WHERE merchant_id = :merchant_id ORDER BY queued_at DESC LIMIT 200",
            merchant_id,
        ),
        explain_query(
            "document_audit_scan",
            "SELECT id, document_id, event_type, occurred_at FROM document_audit_events "
            "WHERE merchant_id = :merchant_id ORDER BY occurred_at DESC LIMIT 200",
            merchant_id,
        ),
    ]

    events_metrics = json_body(owner.request("GET", "/events/metrics", quiet=True))
    events_status = json_body(owner.request("GET", "/events/status", quiet=True))
    try:
        import psutil  # type: ignore

        process = psutil.Process()
        memory = {
            "measurement_process_rss_mb": round(process.memory_info().rss / (1024 * 1024), 2),
            "available": True,
        }
    except Exception:
        memory = {"available": False, "reason": "No memory reporting module was available."}

    final_simulation = json_body(owner.request("GET", "/simulation/status", quiet=True))
    simulator_stopped = final_simulation.get("status") == "stopped"
    if not simulator_stopped:
        issues.append("Simulator was not stopped at performance measurement end")

    manifest = {
        "manifest_version": "phase18-documents-performance-v1",
        "generated_at": utc_now(),
        "application_version": health.get("version"),
        "versions": {
            "extraction": EXTRACTION_VERSION,
            "classifier": CLASSIFIER_VERSION,
            "matching": MATCHING_VERSION,
        },
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "measurement_environment": {
            "frontend_url": FRONTEND_URL,
            "backend_url": BACKEND_URL,
            "api_url": API_URL,
            "database": "local PostgreSQL via backend engine",
            "auth": "real local owner session",
            "simulation_initial_status": simulation.get("status"),
            "simulation_final_status": final_simulation.get("status"),
            "simulator_stopped": simulator_stopped,
        },
        "page_load_latency": page_measurements,
        "api_latency": api_measurements,
        "detail_latency": detail_measurements,
        "export_latency": export_measurements,
        "historical_processing_throughput": throughput,
        "database_query_explanations": db_explanations,
        "events": {"metrics": events_metrics, "status": events_status},
        "memory": memory,
        "issues": issues,
        "verdict": "PASS" if not issues else "FAIL",
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"PHASE 18 PERFORMANCE: {manifest['verdict']}")
    print(
        f"api_samples={len(api_measurements)} detail_samples={len(detail_measurements)} "
        f"exports={len(export_measurements)} simulator_stopped={simulator_stopped}"
    )
    for issue in issues:
        print(f"ISSUE {issue}")
    print(f"manifest={MANIFEST_PATH}")
    return 0 if not issues else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiFailure as exc:
        print(f"PHASE 18 PERFORMANCE: FAIL")
        print(f"ISSUE {exc}")
        raise SystemExit(1)
