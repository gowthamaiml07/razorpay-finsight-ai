from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any, Callable

from phase17_common import ROOT, ApiFailure, Client, json_body, login
from phase21_common import ASSISTANT_ENDPOINTS, APP_VERSION, SYNTHETIC_NOTICE, assert_notice, get_json

REPORT = ROOT / "storage" / "reports" / "phase21_assistant_performance.json"
MANIFEST = ROOT / "data" / "manifests" / "phase21_assistant_performance.json"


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
    owner = login("phase21-performance", "owner", quiet=True)
    measurements: list[dict[str, Any]] = []

    def probe(path: str, require_notice: bool) -> float:
        response = owner.request("GET", path, purpose="performance probe")
        if require_notice:
            payload = json.loads(response.body.decode("utf-8"))
            if isinstance(payload, dict):
                assert_notice(payload, path)
        return response.elapsed_ms

    for path in ASSISTANT_ENDPOINTS:
        measurements.append(measure(f"GET {path}", lambda selected=path: probe(selected, True), 3))

    for path in (
        "/events/status",
        "/events/metrics",
        "/events/recent?limit=5",
        "/simulation/status",
        "/health",
    ):
        measurements.append(measure(f"GET {path}", lambda selected=path: probe(selected, False), 2))

    diagnostics = get_json(owner, "/assistant/diagnostics", "performance diagnostics")
    capabilities = get_json(owner, "/assistant/capabilities", "performance capabilities")
    events = get_json(owner, "/events/metrics", "performance event metrics")
    if diagnostics.get("notice") != SYNTHETIC_NOTICE:
        raise AssertionError("Assistant diagnostics did not carry the exact notice")
    if capabilities.get("mutation_tools") is not False:
        raise AssertionError("Assistant capabilities exposed mutation tools")

    report = {
        "phase": 21,
        "app_version": APP_VERSION,
        "verdict": "PASS",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "method": "bounded GET-only probes; no simulator state changes and no mutating assistant calls",
        "events": events,
        "measurements": measurements,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "phase": 21,
        "verdict": "PASS",
        "app_version": APP_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "method": "bounded GET-only probes; no simulator state changes and no mutating assistant calls",
        "report": str(REPORT),
        "measurement_count": len(measurements),
        "measurements": measurements,
        "issues": [],
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "verdict": "PHASE 21 PERFORMANCE PASS",
                "report": str(REPORT),
                "manifest": str(MANIFEST),
                "measurements": len(measurements),
            }
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"verdict": "PHASE 21 PERFORMANCE FAIL", "error": str(exc)}))
        raise SystemExit(1)
