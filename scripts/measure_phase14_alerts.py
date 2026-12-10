from __future__ import annotations

import json
import math
import platform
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
OUTPUT = ROOT / "data/manifests/phase14_alerts_performance.json"
SAMPLE_COUNT = 5
MUTATION_SAMPLE_COUNT = 3
DETECTION_PAYLOAD = {
    "trigger_type": "manual",
    "rule_keys": ["overdue_invoice"],
    "include_ml": False,
    "limit_records": 40,
}
TRAIN_PAYLOAD = {"limit_records": 80}


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = max(0, min(len(ordered) - 1, math.ceil(len(ordered) * fraction) - 1))
    return ordered[index]


def request(url: str, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request_object = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"} if body else {},
        method=method,
    )
    with urllib.request.urlopen(request_object, timeout=240) as response:
        raw = response.read()
        if response.status != 200:
            raise RuntimeError(f"{method} {url} returned {response.status}")
        content_type = response.headers.get("Content-Type", "")
        if "application/json" in content_type:
            return json.loads(raw)
        return raw.decode("utf-8", errors="replace")


def measure(
    name: str,
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    samples: int = SAMPLE_COUNT,
) -> dict[str, Any]:
    timings: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        request(url, method=method, payload=payload)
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


def main() -> None:
    alerts = request(f"{API}/alerts?page=1&page_size=1&sort_by=created_at&sort_order=desc")
    items = alerts.get("items") or []
    alert_id = items[0]["id"] if items else None
    simulation = request("http://localhost:8010/api/v1/simulation/status")

    environment = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "frontend_url": FRONTEND,
        "backend_url": API,
        "sample_count": SAMPLE_COUNT,
        "mutation_sample_count": MUTATION_SAMPLE_COUNT,
        "simulation_status": simulation.get("status"),
        "alert_record_count": alerts.get("total"),
    }

    results: dict[str, dict[str, Any]] = {
        "alerts_page": measure("alerts_page", f"{FRONTEND}/alerts?view=overview&range=365d"),
        "summary": measure("summary", f"{API}/alerts/summary"),
        "alerts_list": measure("alerts_list", f"{API}/alerts?page=1&page_size=25&sort_by=created_at&sort_order=desc"),
        "trends": measure("trends", f"{API}/alerts/trends?granularity=day"),
        "categories": measure("categories", f"{API}/alerts/categories"),
        "severity": measure("severity", f"{API}/alerts/severity"),
        "rules": measure("rules", f"{API}/alerts/rules"),
        "anomalies": measure("anomalies", f"{API}/anomalies?page=1&page_size=25&sort_by=occurred_at&sort_order=desc"),
        "anomaly_summary": measure("anomaly_summary", f"{API}/anomalies/summary"),
        "model_status": measure("model_status", f"{API}/anomalies/model/status"),
        "model_metrics": measure("model_metrics", f"{API}/anomalies/model/metrics"),
        "export_csv": measure(
            "export_csv",
            f"{API}/alerts/export?category=integrity&severity=high&status=open&sort_by=created_at&sort_order=desc",
        ),
        "bounded_manual_detection": measure(
            "bounded_manual_detection",
            f"{API}/anomalies/detect",
            method="POST",
            payload=DETECTION_PAYLOAD,
            samples=MUTATION_SAMPLE_COUNT,
        ),
        "bounded_model_train": measure(
            "bounded_model_train",
            f"{API}/anomalies/model/train",
            method="POST",
            payload=TRAIN_PAYLOAD,
            samples=MUTATION_SAMPLE_COUNT,
        ),
    }

    if alert_id:
        result_paths = {
            "alert_detail": f"{API}/alerts/{alert_id}",
            "alert_evidence": f"{API}/alerts/{alert_id}/evidence",
            "alert_timeline": f"{API}/alerts/{alert_id}/timeline",
            "alert_assistant_context": f"{API}/alerts/{alert_id}/assistant-context",
        }
        for name, url in result_paths.items():
            results[name] = measure(name, url)

    manifest = {"environment": environment, "results": results}
    OUTPUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"manifest={OUTPUT.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
