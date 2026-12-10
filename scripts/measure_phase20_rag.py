from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any, Callable

from phase17_common import ROOT, ApiFailure, Client, json_body, login
from phase20_common import ALL_ENDPOINTS, APP_VERSION, SYNTHETIC_NOTICE, VECTOR_BACKEND, assert_notice, get_json

REPORT = ROOT / "storage" / "reports" / "phase20_performance.json"
MANIFEST = ROOT / "data" / "manifests" / "phase20_rag_performance.json"


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 2)


def measure(name: str, operation: Callable[[], float], iterations: int) -> dict[str, Any]:
    samples: list[float] = []
    for _ in range(iterations):
        samples.append(operation())
    return {
        "operation": name,
        "iterations": iterations,
        "p50_ms": percentile(samples, 0.5),
        "p95_ms": percentile(samples, 0.95),
        "max_ms": round(max(samples), 2),
        "mean_ms": round(statistics.fmean(samples), 2),
    }


def main() -> int:
    owner = login("phase20-performance", "owner", quiet=True)
    measurements: list[dict[str, Any]] = []

    def probe(path: str, require_notice: bool) -> float:
        response = owner.request("GET", path, purpose="performance probe")
        if require_notice:
            payload = json.loads(response.body.decode("utf-8"))
            if isinstance(payload, dict):
                assert_notice(payload, path)
        return response.elapsed_ms

    for path in ALL_ENDPOINTS:
        measurements.append(measure(f"GET {path}", lambda selected=path: probe(selected, True), 3))

    for path in (
        "/events/status",
        "/events/metrics",
        "/events/recent?limit=5",
        "/simulation/status",
        "/health",
    ):
        measurements.append(measure(f"GET {path}", lambda selected=path: probe(selected, False), 2))

    diagnostics = get_json(owner, "/rag/diagnostics", "performance diagnostics")
    embedding = get_json(owner, "/knowledge/embeddings/status", "performance embedding status")
    events = get_json(owner, "/events/metrics", "performance event metrics")
    if diagnostics.get("vector_backend") != VECTOR_BACKEND:
        raise AssertionError("RAG diagnostics reported an unexpected vector backend")
    if embedding.get("vector_backend") != VECTOR_BACKEND:
        raise AssertionError("Embedding status reported an unexpected vector backend")

    report = {
        "phase": 20,
        "app_version": APP_VERSION,
        "verdict": "PASS",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "method": "bounded GET-only probes; no simulator state changes",
        "vector_backend": VECTOR_BACKEND,
        "events": events,
        "measurements": measurements,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "phase": 20,
        "verdict": "PASS",
        "app_version": APP_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "method": "bounded GET-only probes; no simulator state changes",
        "report": str(REPORT),
        "measurement_count": len(measurements),
        "measurements": measurements,
        "issues": [],
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"verdict": "PHASE 20 PERFORMANCE PASS", "report": str(REPORT), "manifest": str(MANIFEST), "measurements": len(measurements)}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"verdict": "PHASE 20 PERFORMANCE FAIL", "error": str(exc)}))
        raise SystemExit(1)
