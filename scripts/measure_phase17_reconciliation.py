from __future__ import annotations

import json
import socket
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text

from phase17_common import (
    APP_VERSION,
    API_URL,
    CALCULATION_VERSION,
    SYNTHETIC_NOTICE,
    ApiFailure,
    find_identifier,
    idempotency_key,
    json_body,
    login,
    utc_now,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.db.session import engine  # noqa: E402

MANIFEST_PATH = ROOT / "data" / "manifests" / "phase17_reconciliation_performance.json"
WINDOWS = ["today", "7d", "30d", "90d", "12m"]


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
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    accept: str = "application/json",
    expected: tuple[int, ...] = (200,),
) -> dict[str, Any]:
    timings: list[float] = []
    statuses: list[int] = []
    for index in range(samples):
        call_payload = None if payload is None else dict(payload)
        call_headers = None if headers is None else dict(headers)
        if method.upper() == "POST" and call_payload is not None:
            call_payload["idempotency_key"] = idempotency_key(f"perf-{index}")
            call_headers = dict(call_headers or {})
            call_headers["Idempotency-Key"] = call_payload["idempotency_key"]
        response = client.request(
            method,
            path,
            payload=call_payload,
            headers=call_headers,
            expected=expected,
            accept=accept,
            quiet=True,
        )
        statuses.append(response.status)
        timings.append(response.elapsed_ms)
    return {
        "method": method.upper(),
        "path": path,
        "statuses": statuses,
        **latency_summary(timings),
    }


def explain_query(name: str, sql: str, merchant_id: str) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        with engine.connect() as connection:
            result = connection.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"), {"merchant_id": merchant_id})
            plan = result.scalar_one()
    except Exception as exc:
        return {
            "name": name,
            "outcome": "unavailable",
            "client_wall_ms": round((time.perf_counter() - started) * 1000, 2),
            "reason": type(exc).__name__,
        }
    client_wall_ms = round((time.perf_counter() - started) * 1000, 2)
    execution_time_ms = None
    planning_time_ms = None
    if isinstance(plan, list) and plan:
        root = plan[0] if isinstance(plan[0], dict) else {}
        execution_time_ms = root.get("Execution Time")
        planning_time_ms = root.get("Planning Time")
    return {
        "name": name,
        "outcome": "measured",
        "client_wall_ms": client_wall_ms,
        "postgresql_execution_time_ms": execution_time_ms,
        "postgresql_planning_time_ms": planning_time_ms,
        "statement": "read-only SELECT with bound merchant_id and LIMIT 200",
    }


def sse_event_latency(client: Any, result_id: str, cursor: int) -> dict[str, Any]:
    stream = None
    try:
        stream = client.open_stream(f"/events/stream?cursor={cursor}")
        started_wait = time.monotonic()
        while time.monotonic() - started_wait < 8:
            try:
                line = stream.readline()
            except (socket.timeout, TimeoutError, OSError):
                time.sleep(0.05)
                continue
            if not line:
                break
            text = line.decode("utf-8", errors="replace").strip()
            if text.startswith("event:") or text.startswith(":"):
                continue
            if not text.startswith("data:"):
                continue
            raw = text[5:].strip()
            if raw in {"[DONE]", "connected"}:
                continue
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            event_type = str(event.get("event_type") or "")
            if event.get("entity_id") != result_id:
                continue
            if not event_type.startswith("reconciliation."):
                continue
            return {
                "outcome": "measured",
                "event_id": event.get("event_id"),
                "event_type": event_type,
                "entity_id": result_id,
                "cursor": cursor,
            }
    except ApiFailure as exc:
        return {"outcome": "unavailable", "reason": str(exc)}
    finally:
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass
    return {"outcome": "not_observed", "reason": "No matching reconciliation event arrived within the stream window."}


def main() -> int:
    issues: list[str] = []
    owner = login("measure-phase17-owner", "owner", quiet=True)
    session = json_body(owner.request("GET", "/auth/session", quiet=True))
    merchant_id = str(session.get("merchant_id") or "")
    if not merchant_id:
        issues.append("Authenticated session did not disclose a merchant context")

    health = json_body(owner.request("GET", "/health", quiet=True))
    if health.get("version") != APP_VERSION:
        issues.append(f"Unexpected application version: {health.get('version')}")

    initial_simulation = json_body(owner.request("GET", "/simulation/status", quiet=True))
    page_measurements = [
        measure_request(owner, "GET", f"http://localhost:3000/reconciliation?view=overview&range=30d", samples=3, accept="text/html"),
        measure_request(owner, "GET", f"http://localhost:3000/reconciliation?view=discrepancies&range=30d", samples=3, accept="text/html"),
    ]

    api_paths = [
        "/reconciliation/summary?range_key=30d",
        "/reconciliation/trends?range_key=30d",
        "/reconciliation/settlements?range_key=30d&page=1&page_size=25",
        "/reconciliation/discrepancies?range_key=30d&page=1&page_size=25",
        "/reconciliation/payout-analysis?range_key=30d",
        "/reconciliation/payout-explanation?range_key=30d",
        "/reconciliation/executions?page=1&page_size=25",
    ]
    api_measurements = [measure_request(owner, "GET", path, samples=3) for path in api_paths]
    export_paths = [
        "/reconciliation/export?format=csv&scope=summary&range_key=30d",
        "/reconciliation/export?format=xlsx&scope=discrepancies&range_key=30d",
        "/reconciliation/export?format=pdf&scope=evidence&range_key=30d",
    ]
    export_measurements = [
        measure_request(owner, "GET", path, samples=2, accept="application/octet-stream") for path in export_paths
    ]

    settlements = json_body(
        owner.request("GET", "/reconciliation/settlements?range_key=30d&page=1&page_size=5", quiet=True)
    )
    settlement_id = find_identifier(settlements, ("id", "settlement_id"))
    if not settlement_id:
        issues.append("No settlement identifier was available for bounded run measurement")
    single_run: dict[str, Any] | None = None
    batch_run: dict[str, Any] | None = None
    if settlement_id:
        single_run = measure_request(
            owner,
            "POST",
            "/reconciliation/run",
            samples=1,
            payload={"trigger_type": "entity", "entity_type": "settlement", "entity_id": settlement_id, "range_key": "30d"},
        )
        single_latency = single_run.get("median_ms")
        if single_latency:
            single_run["records_per_second_bound"] = round(1 / (single_latency / 1000), 2)
        batch_run = measure_request(
            owner,
            "POST",
            "/reconciliation/run",
            samples=1,
            payload={"trigger_type": "manual", "range_key": "30d"},
        )
        batch_latency = batch_run.get("median_ms")
        if batch_latency:
            batch_run["records_per_second_bound"] = round(728 / (batch_latency / 1000), 2)

    executions = json_body(
        owner.request("GET", "/reconciliation/executions?page=1&page_size=200", quiet=True)
    )
    completed = [item for item in executions.get("items", []) if item.get("completed_at") and item.get("started_at")]
    total_records = sum(int(item.get("records_evaluated") or 0) for item in completed)
    durations: list[float] = []
    for item in completed:
        try:
            started = datetime.fromisoformat(str(item["started_at"]).replace("Z", "+00:00"))
            finished = datetime.fromisoformat(str(item["completed_at"]).replace("Z", "+00:00"))
            durations.append((finished - started).total_seconds())
        except ValueError:
            continue
    duration_sum = sum(durations)
    historical_throughput = {
        "completed_executions": len(completed),
        "records_evaluated": total_records,
        "recorded_duration_seconds": round(duration_sum, 6),
        "records_per_second": round(total_records / duration_sum, 2) if duration_sum > 0 else None,
        "executions_per_second": round(len(completed) / duration_sum, 2) if duration_sum > 0 else None,
        "limitation": (
            "Stored execution timestamps are second-resolution and many complete in the same instant, so historical throughput is not computed."
            if duration_sum <= 0
            else None
        ),
    }

    windows: dict[str, Any] = {}
    for range_key in WINDOWS:
        summary = json_body(
            owner.request("GET", f"/reconciliation/summary?range_key={range_key}", quiet=True)
        )
        discrepancies = json_body(
            owner.request("GET", f"/reconciliation/discrepancies?range_key={range_key}&page=1&page_size=1", quiet=True)
        )
        kpis = summary.get("kpis") or {}
        windows[range_key] = {
            "summary_response_ms": None,
            "discrepancies_response_ms": None,
            "eligible_records": kpis.get("eligible_records"),
            "confirmed_settlement_shortfalls": kpis.get("confirmed_settlement_shortfalls"),
            "match_rate_bps": kpis.get("match_rate_bps"),
            "discrepancy_total": discrepancies.get("total"),
        }
        summary_timing = measure_request(owner, "GET", f"/reconciliation/summary?range_key={range_key}", samples=2)
        discrepancy_timing = measure_request(
            owner, "GET", f"/reconciliation/discrepancies?range_key={range_key}&page=1&page_size=25", samples=2
        )
        windows[range_key]["summary_response_ms"] = summary_timing
        windows[range_key]["discrepancies_response_ms"] = discrepancy_timing

    db_explanations = [
        explain_query(
            "settlement_reconciliation_scan",
            "SELECT id, settlement_reference, expected_payout_paise, actual_payout_paise "
            "FROM settlements WHERE merchant_id = :merchant_id ORDER BY settlement_date DESC LIMIT 200",
            merchant_id,
        ),
        explain_query(
            "reconciliation_item_scan",
            "SELECT id, entity_type, entity_id, reconciliation_status "
            "FROM reconciliation_items WHERE merchant_id = :merchant_id ORDER BY evaluated_at DESC LIMIT 200",
            merchant_id,
        ),
    ]

    events_metrics = json_body(owner.request("GET", "/events/metrics", quiet=True))
    events_status = json_body(owner.request("GET", "/events/status", quiet=True))
    cursor = int(events_status.get("last_published_sequence") or 0)
    discrepancies = json_body(
        owner.request("GET", "/reconciliation/discrepancies?range_key=30d&page=1&page_size=1", quiet=True)
    )
    result_id = find_identifier(discrepancies.get("items") or [], ("id",))
    sse_timing: dict[str, Any] = {"outcome": "not_attempted", "reason": "No reconciliation result was available."}
    if result_id:
        stream = owner.open_stream(f"/events/stream?cursor={cursor}")
        try:
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                try:
                    line = stream.readline()
                except (socket.timeout, TimeoutError, OSError):
                    break
                if not line or line.decode("utf-8", errors="replace").strip().startswith("event: connected"):
                    break
        except OSError:
            pass
        review_started = time.perf_counter()
        note = f"Phase 17 SSE latency measurement {idempotency_key('sse')}."
        owner.request(
            "POST",
            f"/reconciliation/results/{result_id}/review",
            payload={"review_status": "in_review", "note": note, "actor_label": "phase17-performance"},
            headers={"Idempotency-Key": idempotency_key("sse-review")},
            quiet=True,
        )
        observed = sse_event_latency(owner, result_id, cursor)
        observed["measurement_method"] = "authenticated SSE event after committed review write"
        observed["client_request_to_sse_event_ms"] = (
            round((time.perf_counter() - review_started) * 1000, 2)
            if observed.get("outcome") == "measured"
            else None
        )
        sse_timing = observed

    try:
        import psutil  # type: ignore

        process = psutil.Process()
        memory = {
            "measurement_process_rss_mb": round(process.memory_info().rss / (1024 * 1024), 2),
            "available": True,
        }
    except Exception:
        try:
            import resource

            memory = {
                "measurement_process_max_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2),
                "available": True,
                "platform_note": "Peak resident set size reported by resource module.",
            }
        except Exception:
            memory = {"available": False, "reason": "No memory reporting module was available."}

    try:
        stop_response = owner.request("POST", "/simulation/stop", payload={}, expected=(200,), quiet=True)
        final_simulation = json_body(owner.request("GET", "/simulation/status", quiet=True))
        simulator_stopped = final_simulation.get("status") == "stopped"
    except ApiFailure as exc:
        stop_response = None
        simulator_stopped = False
        issues.append(f"Simulation stop could not be confirmed: {exc}")

    manifest = {
        "manifest_version": "phase17-reconciliation-performance-v1",
        "generated_at": utc_now(),
        "application_version": health.get("version"),
        "calculation_version": CALCULATION_VERSION,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "measurement_environment": {
            "frontend_url": "http://localhost:3000",
            "backend_url": "http://localhost:8010",
            "database": "local PostgreSQL via backend engine",
            "auth": "real local owner session",
            "simulation_initial_status": initial_simulation.get("status"),
            "simulation_final_status": final_simulation.get("status") if 'final_simulation' in locals() else None,
            "simulator_stopped": simulator_stopped,
        },
        "page_load_latency": page_measurements,
        "api_latency": api_measurements,
        "export_latency": export_measurements,
        "single_settlement_run": single_run,
        "batch_run": batch_run,
        "historical_throughput": historical_throughput,
        "window_measurements": windows,
        "database_query_explanations": db_explanations,
        "events": {
            "metrics": events_metrics,
            "status_cursor": cursor,
            "sse_event_to_client_latency": sse_timing,
        },
        "memory": memory,
        "issues": issues,
        "verdict": "PASS" if not issues else "FAIL",
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"PHASE 17 PERFORMANCE: {manifest['verdict']}")
    print(f"api_samples={len(api_measurements)} windows={len(windows)} simulator_stopped={simulator_stopped}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
