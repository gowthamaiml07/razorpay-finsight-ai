from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any, Callable

from phase17_common import BACKEND_URL, FRONTEND_URL, ApiFailure, Client, json_body
from phase22_common import (
    APP_VERSION,
    GUARD_GET_ENDPOINTS,
    GUARD_VERSION,
    PERFORMANCE_MANIFEST_PATH,
    SYNTHETIC_NOTICE,
    assert_notice,
    authorized_client,
    request_json,
    safe_error,
    utc_iso,
    write_manifest,
)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 22 guard bounded GET-only performance measurement")
    parser.add_argument("--backend-url", default=BACKEND_URL)
    parser.add_argument("--frontend-url", default=FRONTEND_URL)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--manifest", type=Path, default=PERFORMANCE_MANIFEST_PATH)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def measure(name: str, operation: Callable[[], tuple[float, int]], iterations: int) -> dict[str, Any]:
    samples: list[float] = []
    status_codes: list[int] = []
    for _ in range(iterations):
        elapsed, status = operation()
        samples.append(elapsed)
        status_codes.append(status)
    return {
        "operation": name,
        "sample_count": len(samples),
        "p50_ms": percentile(samples, 0.5),
        "p95_ms": percentile(samples, 0.95),
        "max_ms": round(max(samples), 2),
        "mean_ms": round(statistics.fmean(samples), 2),
        "status_codes": status_codes,
        "all_200": all(code == 200 for code in status_codes),
    }


def main() -> int:
    args = build_parser().parse_args()
    limitations = [
        "GET-only probes with a bounded iteration count; no POST, PATCH, simulator control or authoritative financial mutation was performed.",
        "Local single-process timings are not production latency guarantees.",
        "Browser rendering latency was not measured; Playwright DOM and responsive verification was executed separately after these bounded probes.",
    ]
    if args.dry_run:
        write_manifest(
            args.manifest,
            {
                "phase": 22,
                "manifest_type": "performance_dry_run",
                "generated_at": utc_iso(),
                "app_version": APP_VERSION,
                "notice": SYNTHETIC_NOTICE,
                "network_used": False,
                "planned_operations": [f"GET {path}" for path in GUARD_GET_ENDPOINTS]
                + [f"GET {args.frontend_url}/guard", f"GET {args.frontend_url}/assistant"],
                "limitations": limitations,
            },
        )
        print(json.dumps({"status": "DRY_RUN", "manifest": str(args.manifest)}, ensure_ascii=False))
        return 0

    if args.iterations < 1 or args.iterations > 10:
        raise AssertionError("--iterations must be between 1 and 10")

    owner = authorized_client("phase22-performance")
    frontend_client = Client("phase22-frontend-performance", quiet=True)
    health_response, health = request_json(owner, "GET", "/health", purpose="performance app version")
    if health.get("version") != APP_VERSION:
        raise AssertionError(f"Unexpected backend version: {health.get('version')}")

    measurements: list[dict[str, Any]] = []

    def probe_guard(path: str) -> tuple[float, int]:
        response = owner.request("GET", path, expected=(200,), purpose="guard GET performance", quiet=True)
        if not path.startswith("/guard/export"):
            payload = json.loads(response.body.decode("utf-8"))
            assert_notice(payload, path)
        return response.elapsed_ms, response.status

    for path in GUARD_GET_ENDPOINTS:
        measurements.append(measure(f"GET {path}", lambda selected=path: probe_guard(selected), args.iterations))

    def probe_frontend(path: str) -> tuple[float, int]:
        response = frontend_client.request("GET", path, expected=(200,), purpose="frontend GET performance", quiet=True)
        return response.elapsed_ms, response.status

    for path in (f"{args.frontend_url.rstrip('/')}/guard", f"{args.frontend_url.rstrip('/')}/assistant"):
        measurements.append(measure(f"GET {path}", lambda selected=path: probe_frontend(selected), args.iterations))

    diagnostics_response, diagnostics = request_json(owner, "GET", "/guard/diagnostics", purpose="guard diagnostics metadata")
    assert_notice(diagnostics, "/guard/diagnostics")
    event_response, event_metrics = request_json(owner, "GET", "/events/metrics", purpose="event metrics metadata")
    simulation_response, simulation = request_json(owner, "GET", "/simulation/status", purpose="simulator status")

    if not all(item["all_200"] for item in measurements):
        raise AssertionError("At least one bounded GET probe returned a non-200 status")

    manifest = {
        "phase": 22,
        "manifest_type": "performance",
        "generated_at": utc_iso(),
        "status": "COMPLETED",
        "app_version": APP_VERSION,
        "guard_version": GUARD_VERSION,
        "notice": SYNTHETIC_NOTICE,
        "method": "bounded GET-only probes; no POST, PATCH, simulation control or authoritative financial mutation",
        "backend_url": BACKEND_URL,
        "frontend_url": FRONTEND_URL,
        "health_version": health.get("version"),
        "iterations_per_operation": args.iterations,
        "measurement_count": len(measurements),
        "measurements": measurements,
        "status_codes": {item["operation"]: item["status_codes"] for item in measurements},
        "sample_counts": {item["operation"]: item["sample_count"] for item in measurements},
        "diagnostics": {
            "status": diagnostics_response.status,
            "policy_version": diagnostics.get("policy_version"),
            "validation_count": diagnostics.get("validation_count"),
            "evaluation_runs": diagnostics.get("evaluation_runs"),
        },
        "event_metrics_status": event_response.status,
        "simulation": {"status": simulation_response.status, "lifecycle": simulation.get("status")},
        "limitations": limitations,
        "secrets_exposed": False,
    }
    write_manifest(args.manifest, manifest)
    print(json.dumps({"status": "COMPLETED", "manifest": str(args.manifest), "measurements": len(measurements)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ApiFailure, AssertionError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAILED", "error": safe_error(exc)}, ensure_ascii=False))
        raise SystemExit(1)
