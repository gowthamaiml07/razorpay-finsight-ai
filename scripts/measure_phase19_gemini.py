from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any, Callable

from phase17_common import ApiFailure, login
from phase19_common import AI_ENDPOINTS, APP_VERSION, SYNTHETIC_NOTICE, assert_notice, get_json, parse_sse, post_json

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "storage" / "reports" / "phase19_performance.json"


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 2)


def retry_transient(operation: Callable[[], Any]) -> Any:
    transient_markers = ("503 (timeout)", "504 (gateway timeout)", "503 (provider_unavailable)")
    last_error: ApiFailure | None = None
    for attempt in range(3):
        try:
            return operation()
        except ApiFailure as exc:
            last_error = exc
            if attempt == 2 or not any(marker in str(exc) for marker in transient_markers):
                raise
            time.sleep(1.5 * (attempt + 1))
    raise last_error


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
    owner = login("phase19-performance", "owner", quiet=True)
    measurements: list[dict[str, Any]] = []

    def get_probe(path: str) -> float:
        response = owner.request("GET", path, purpose="performance probe")
        assert_notice(json.loads(response.body.decode("utf-8")), path)
        return response.elapsed_ms

    for path in AI_ENDPOINTS:
        measurements.append(measure(f"GET {path}", lambda selected=path: get_probe(selected), 3))

    measurements.append(
        measure(
            "POST /ai/test-connection",
            lambda: retry_transient(
                lambda: post_json(owner, "/ai/test-connection", {}, "performance connection probe")
            ).elapsed_ms,
            2,
        )
    )
    measurements.append(
        measure(
            "POST /ai/generate",
            lambda: retry_transient(
                lambda: post_json(
                    owner,
                    "/ai/generate",
                    {"prompt": "Summarize the latest settlement variance in one sentence."},
                    "performance generation probe",
                )
            ).elapsed_ms,
            3,
        )
    )

    def stream_probe() -> float:
        response = retry_transient(
            lambda: post_json(
                owner,
                "/ai/stream",
                {"prompt": "Stream a one sentence payout summary."},
                "performance stream probe",
            )
        )
        parse_sse(response.body)
        return response.elapsed_ms

    measurements.append(measure("POST /ai/stream", stream_probe, 2))

    diagnostics = get_json(owner, "/ai/diagnostics", "performance diagnostics")
    config = get_json(owner, "/ai/config", "performance configuration")
    assert_notice(diagnostics, "diagnostics")
    assert_notice(config, "configuration")
    summary = {
        "phase": 19,
        "app_version": APP_VERSION,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "verdict": "PASS",
        "model": config.get("model_id"),
        "request_limits": diagnostics.get("request_limits"),
        "rate_limits": diagnostics.get("rate_limits"),
        "cache": diagnostics.get("cache"),
        "concurrency": diagnostics.get("concurrency"),
        "error_counts": diagnostics.get("error_counts"),
        "measurements": measurements,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"verdict": "PHASE 19 PERFORMANCE PASS", "output": str(OUTPUT), "measurements": len(measurements)}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError) as exc:
        print(json.dumps({"verdict": "PHASE 19 PERFORMANCE FAIL", "error": str(exc)}))
        raise SystemExit(1)
