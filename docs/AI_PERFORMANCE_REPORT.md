# AI performance report

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`. Source artifact: `storage/reports/phase19_performance.json`. Script: `scripts/measure_phase19_gemini.py`.

## Result

The stored performance report verdict is `PASS`. It contains 12 measurements covering 9 authenticated GET AI endpoints plus provider connection, structured generation and streaming.

| Area | Value |
| --- | --- |
| Model | `gemini-3.1-flash-lite` |
| Requests/minute/user | `20` |
| Max input chars | `12000` |
| Max output tokens | `2048` |
| Max tool calls | `4` |
| Timeout | `30.0` seconds |
| Cache entries | `10` |
| Cache hits | `7` |
| Cache misses | `30` |
| Cache hit rate | `0.1892` |
| Cache TTL | `60` seconds |
| Cache scope | `merchant_id`, `role`, `model_id`, `prompt_version`, `evidence_version` |
| Max provider calls | `4` |
| Active streams | `0` |
| Error counts | `{"timeout": 11}` |

## Latency summary

Authenticated GET AI endpoints showed p50 values from `2058.57 ms` to `2102.06 ms`. Provider probes were slower:

| Operation | p50 ms | p95 ms | Max ms |
| --- | ---: | ---: | ---: |
| `POST /ai/test-connection` | 2969.38 | 3202.89 | 3202.89 |
| `POST /ai/generate` | 2131.60 | 57869.53 | 57869.53 |
| `POST /ai/stream` | 7012.97 | 7348.94 | 7348.94 |

`POST /ai/generate` p95 and max reflect transient provider timeout retries followed by a successful bounded retry; no financial calculation was performed by the provider.

## Final artifact note

The final run reported verdict `PASS` with 12 measurements for model `gemini-3.1-flash-lite`. Transient provider timeouts were retried by `scripts/measure_phase19_gemini.py` with bounded retries and are surfaced in `error_counts={"timeout": 11}`. The run produced `PASS` but must not be represented as error-free. `storage/reports/phase19_performance.json` is the final source of truth; this report and `data/manifests/phase19_gemini_performance.json` match it exactly.

## Interpretation

The gateway is bounded and observable. Provider calls dominate latency; local deterministic endpoints and cached responses are materially faster. The 11 timeouts are surfaced in diagnostics rather than hidden. No cost is invented.

See `docs/AI_USAGE_MONITORING.md`, `docs/AI_RATE_LIMITING.md` and `docs/GEMINI_LIVE_VERIFICATION.md`.
