from __future__ import annotations

import json
import math
import platform
import re
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
API = "http://localhost:8010/api/v1"
FRONTEND = "http://localhost:3000"
OUTPUT = ROOT / "data/manifests/phase15_settings_performance.json"
SAMPLE_COUNT = 3
REQUIRED_SCENARIO_FIELDS = (
    "id",
    "name",
    "description",
    "category",
    "default_max_operations",
    "default_speed",
    "config_patch",
    "supported_effects",
    "expected_behavior",
    "estimated_operations",
    "limitations",
    "confirmation_required",
    "anomaly_required",
    "synthetic_data_notice",
)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = max(0, min(len(ordered) - 1, math.ceil(len(ordered) * fraction) - 1))
    return ordered[index]


def fetch(url: str, *, method: str = "GET", payload: dict[str, Any] | None = None, accept: str = "application/json", timeout: int = 60) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": accept}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
        status = int(response.status)
        content_type = str(response.headers.get("Content-Type", ""))
        content_disposition = str(response.headers.get("Content-Disposition", ""))
    if status != 200:
        raise RuntimeError(f"{method} {url} returned {status}")
    text = raw.decode("utf-8", errors="replace")
    parsed = None
    if "application/json" in content_type and text:
        parsed = json.loads(text)
    return {
        "status": status,
        "content_type": content_type,
        "content_disposition": content_disposition,
        "text": text,
        "json": parsed,
    }


def measure(name: str, url: str, *, accept: str = "application/json") -> dict[str, Any]:
    timings: list[float] = []
    for _ in range(SAMPLE_COUNT):
        started = time.perf_counter()
        fetch(url, accept=accept)
        timings.append((time.perf_counter() - started) * 1000)
    result = {
        "samples_ms": [round(value, 2) for value in timings],
        "p50_ms": round(percentile(timings, 0.50), 2),
        "p95_ms": round(percentile(timings, 0.95), 2),
        "avg_ms": round(statistics.mean(timings), 2),
        "min_ms": round(min(timings), 2),
        "max_ms": round(max(timings), 2),
    }
    print(f"{name}: p50={result['p50_ms']:.2f} ms p95={result['p95_ms']:.2f} ms avg={result['avg_ms']:.2f} ms")
    return result


def verify_scenarios() -> dict[str, Any]:
    response = fetch(f"{API}/simulation/scenarios")
    payload = response["json"] or {}
    items = payload.get("items") or []
    missing_by_item = {
        item.get("id", f"index-{index}"): [field for field in REQUIRED_SCENARIO_FIELDS if field not in item]
        for index, item in enumerate(items)
        if any(field not in item for field in REQUIRED_SCENARIO_FIELDS)
    }
    return {
        "status": response["status"],
        "total": payload.get("total"),
        "item_count": len(items),
        "ids": [item.get("id") for item in items],
        "required_fields": list(REQUIRED_SCENARIO_FIELDS),
        "missing_fields_by_item": missing_by_item,
        "all_required_fields_present": len(items) == 11 and not missing_by_item,
        "synthetic_data_notice": payload.get("synthetic_data_notice"),
    }


def verify_export() -> dict[str, Any]:
    response = fetch(
        f"{API}/simulation/sessions/export?limit=50",
        accept="text/csv",
    )
    text = response["text"]
    first_line = text.splitlines()[0] if text else ""
    match = re.search(r'filename="?([^";]+)"?', response["content_disposition"], flags=re.IGNORECASE)
    return {
        "status": response["status"],
        "content_type": response["content_type"],
        "content_disposition": response["content_disposition"],
        "filename": match.group(1) if match else None,
        "header": first_line,
        "row_count": max(0, len(text.splitlines()) - 1),
        "verified": (
            response["status"] == 200
            and response["content_type"] == "text/csv; charset=utf-8"
            and (match.group(1) if match else None) == "phase15-simulation-sessions.csv"
            and first_line.startswith("id,status,speed_multiplier")
        ),
    }


def main() -> None:
    status_before = (fetch(f"{API}/simulation/status")["json"] or {}).get("status")
    health = fetch("http://localhost:8010/health")["json"] or {}
    scenarios = verify_scenarios()
    export = verify_export()

    environment = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "frontend_url": FRONTEND,
        "backend_url": API,
        "sample_count": SAMPLE_COUNT,
        "app_version": health.get("version"),
        "backend_health": health.get("status"),
        "simulation_status_before": status_before,
        "scenario_count": scenarios["item_count"],
    }

    results: dict[str, dict[str, Any]] = {
        "settings_page_simulation": measure("settings_page_simulation", f"{FRONTEND}/settings?view=simulation", accept="text/html"),
        "settings_page_financial": measure("settings_page_financial", f"{FRONTEND}/settings?view=financial", accept="text/html"),
        "settings_aggregate": measure("settings_aggregate", f"{API}/settings"),
        "settings_general": measure("settings_general", f"{API}/settings/general"),
        "settings_financial": measure("settings_financial", f"{API}/settings/financial"),
        "settings_notifications": measure("settings_notifications", f"{API}/settings/notifications"),
        "settings_activity": measure("settings_activity", f"{API}/settings/activity?page=1&page_size=25"),
        "settings_system_health": measure("settings_system_health", f"{API}/settings/system-health"),
        "settings_data_summary": measure("settings_data_summary", f"{API}/settings/data-summary"),
        "settings_diagnostics": measure("settings_diagnostics", f"{API}/settings/diagnostics"),
        "settings_model_management": measure("settings_model_management", f"{API}/settings/model-management"),
        "settings_check": measure("settings_check", f"{API}/settings-check"),
        "simulation_status": measure("simulation_status", f"{API}/simulation/status"),
        "simulation_config": measure("simulation_config", f"{API}/simulation/config"),
        "simulation_metrics": measure("simulation_metrics", f"{API}/simulation/metrics"),
        "simulation_live_monitor": measure("simulation_live_monitor", f"{API}/simulation/live-monitor"),
        "simulation_sessions": measure("simulation_sessions", f"{API}/simulation/sessions?page=1&page_size=25"),
        "simulation_scenarios": measure("simulation_scenarios", f"{API}/simulation/scenarios"),
        "simulation_scenario_executions": measure("simulation_scenario_executions", f"{API}/simulation/scenarios/executions?page=1&page_size=25"),
        "simulation_events": measure("simulation_events", f"{API}/simulation/events?limit=50"),
        "simulation_runs": measure("simulation_runs", f"{API}/simulation/runs?limit=20"),
        "simulation_operations": measure("simulation_operations", f"{API}/simulation/operations?limit=50"),
        "simulation_sessions_export": measure("simulation_sessions_export", f"{API}/simulation/sessions/export?limit=50", accept="text/csv"),
    }

    status_after = (fetch(f"{API}/simulation/status")["json"] or {}).get("status")
    environment["simulation_status_after"] = status_after
    environment["simulation_unchanged"] = status_before == status_after

    manifest = {
        "environment": environment,
        "verification": {
            "scenarios": scenarios,
            "simulation_sessions_export_csv": export,
        },
        "results": results,
    }
    OUTPUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"manifest={OUTPUT.relative_to(ROOT).as_posix()}")
    print(f"simulation_status={status_before}->{status_after} unchanged={environment['simulation_unchanged']}")
    print(f"scenarios={scenarios['item_count']} all_required_fields_present={scenarios['all_required_fields_present']}")
    print(f"export_csv_verified={export['verified']}")


if __name__ == "__main__":
    main()
