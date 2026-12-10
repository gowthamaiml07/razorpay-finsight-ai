# Guard performance report

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Script: `scripts/measure_phase22_guard.py`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Measurement design

The performance script is bounded and GET-only. It does not call `POST /api/v1/guard/validate`, `POST /api/v1/guard/evaluation/run` or `PATCH /api/v1/guard/policies`. It does not start, stop, reset or change the simulator. It sends a fixed number of GET probes to:

- `/api/v1/guard/status`
- `/api/v1/guard/capabilities`
- `/api/v1/guard/policies`
- `/api/v1/guard/summary?days=7`
- `/api/v1/guard/analytics?days=7`
- `/api/v1/guard/validations?page=1&page_size=10`
- `/api/v1/guard/evaluation/dataset?limit=5`
- `/api/v1/guard/evaluation/runs?limit=5`
- `/api/v1/guard/diagnostics`
- `/guard`
- `/assistant`

## Metrics recorded

For each endpoint the script records sample count, status codes, `p50_ms`, `p95_ms`, `max_ms` and `mean_ms`. Each probe uses a short timeout and a bounded response-body read. The manifest contains `app_version`, `guard_version`, `policy_version`, measured endpoints and explicit limitations.

## Output

Live output path: `data/manifests/phase22_guard_performance_manifest.json`. Dry-run manifests can be written to a caller-supplied path with `--dry-run`; the dry run performs no network calls.

## Current evidence

The script passed `compileall`, printed valid `--help` output and completed a dry run. The bounded live run completed 9 GET-only measurements, 3 iterations each, all status 200, with simulator lifecycle `stopped`. Backend GET p50 values were approximately 2.06–2.09 s, frontend `/guard` p50 was 31.17 ms and frontend `/assistant` p50 was 27.29 ms. Evidence: `data/manifests/phase22_guard_performance_manifest.json`, `storage/logs/phase22_guard_performance.log`.

## Boundaries

Latency results are local-development measurements only, not production SLAs. They do not include Gemini generation time, full Playwright timing or write-path cost. Browser rendering latency was not measured here; DOM, console, failed-network and responsive verification were completed separately in Playwright.
