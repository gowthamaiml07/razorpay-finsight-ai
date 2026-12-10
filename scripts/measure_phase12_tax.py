from __future__ import annotations

import json
import statistics
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://localhost:8010/api/v1/tax/intelligence"
CASES = {
    "summary": "/summary?range=365d&date_basis=created_at",
    "trends_month": "/trends?range=365d&date_basis=created_at&granularity=month",
    "breakdown": "/breakdown?range=365d&date_basis=created_at",
    "reconciliation": "/reconciliation?range=365d&date_basis=created_at",
    "filing_checklist": "/filing-checklist?range=365d&date_basis=created_at",
    "explorer": "/explorer?range=365d&date_basis=created_at&page_size=25",
    "detail": "/records/gen-tax-sale-00-00000/detail",
    "processing_fees": "/processing-fees?range=365d&date_basis=captured_at&page_size=25",
    "invoice_gst": "/invoice-gst?range=365d&date_basis=issued_at&page_size=25",
    "gst_components": "/gst-components?range=365d&date_basis=tax_period&page_size=25",
    "gst_rates": "/gst-rates?range=365d&date_basis=issued_at&page_size=25",
    "settlement_deductions": "/settlement-deductions?range=365d&date_basis=settlement_date&page_size=25",
    "refund_adjustments": "/refund-adjustments?range=365d&date_basis=processed_at&page_size=25",
    "credit_adjustments": "/credit-adjustments?range=365d&date_basis=created_at&page_size=25",
    "reconciliation_v2": "/reconciliation-v2?range=365d&date_basis=tax_period&page_size=25",
    "data_quality": "/data-quality?range=365d&date_basis=issued_at&page_size=25",
    "insights": "/insights?range=365d&date_basis=tax_period&page_size=25",
    "evidence_feed": "/evidence?range=365d&date_basis=tax_period&page_size=25",
}


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))
    return ordered[index]


def main() -> None:
    results: dict[str, dict[str, float]] = {}
    for name, path in CASES.items():
        samples: list[float] = []
        for _ in range(5):
            started = time.perf_counter()
            with urllib.request.urlopen(f"{BASE}{path}", timeout=120) as response:
                response.read()
                assert response.status == 200
            samples.append((time.perf_counter() - started) * 1000)
        results[name] = {
            "avg_ms": round(statistics.mean(samples), 2),
            "min_ms": round(min(samples), 2),
            "p95_ms": round(percentile(samples, 0.95), 2),
            "max_ms": round(max(samples), 2),
        }
        print(
            f"{name}: avg={results[name]['avg_ms']:.2f} ms "
            f"p95={results[name]['p95_ms']:.2f} ms max={results[name]['max_ms']:.2f} ms"
        )
    output = ROOT / "data/manifests/phase12_tax_performance.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"report={output.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
