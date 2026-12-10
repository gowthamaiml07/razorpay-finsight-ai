from __future__ import annotations

import json
import statistics
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://localhost:8010/api/v1/reports"
PREVIEW_CONFIG = {
    "config": {
        "template_id": "transaction_report",
        "name": "Phase 13 performance preview",
        "range_key": "90d",
        "date_basis": "captured_at",
        "grouping": "month",
        "export_format": "csv",
        "filters": {},
        "columns": [],
    },
    "page": 1,
    "page_size": 25,
}


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))
    return ordered[index]


def request_json(path: str) -> Any:
    with urllib.request.urlopen(f"{BASE}{path}", timeout=180) as response:
        return json.loads(response.read())


def measure(name: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, float]:
    samples: list[float] = []
    for _ in range(5):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{BASE}{path}",
            data=body,
            headers={"Content-Type": "application/json"} if body else {},
            method="POST" if body else "GET",
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=180) as response:
            response.read()
            assert response.status == 200
        samples.append((time.perf_counter() - started) * 1000)
    result = {
        "avg_ms": round(statistics.mean(samples), 2),
        "min_ms": round(min(samples), 2),
        "p95_ms": round(percentile(samples, 0.95), 2),
        "max_ms": round(max(samples), 2),
    }
    print(
        f"{name}: avg={result['avg_ms']:.2f} ms "
        f"p95={result['p95_ms']:.2f} ms max={result['max_ms']:.2f} ms"
    )
    return result


def main() -> None:
    results: dict[str, dict[str, float]] = {
        "templates": measure("templates", "/templates"),
        "summary": measure("summary", "/summary"),
        "history": measure("history", "/history?page=1&page_size=25&sort_by=created_at&sort_order=desc"),
        "preview_transaction_90d": measure("preview_transaction_90d", "/preview", PREVIEW_CONFIG),
    }
    history = request_json("/history?page=1&page_size=1&report_status=completed")
    report_id = (history.get("items") or [{}])[0].get("id")
    if report_id:
        detail_paths = {
            "detail": f"/{report_id}",
            "snapshot": f"/{report_id}/snapshot",
            "records": f"/{report_id}/records?page=1&page_size=25",
            "evidence": f"/{report_id}/evidence",
            "audit": f"/{report_id}/audit",
            "assistant_context": f"/{report_id}/assistant-context",
            "download": f"/{report_id}/download",
        }
        for name, path in detail_paths.items():
            results[name] = measure(name, path)
    output = ROOT / "data/manifests/phase13_reports_performance.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"report={output.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
