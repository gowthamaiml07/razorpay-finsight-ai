# Phase 15 performance report

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Measurement method

Exact command executed from `C:\Users\gowth\razorpay-finsight-ai`:

```powershell
backend\.venv\Scripts\python.exe -u scripts\measure_phase15_settings.py
```

`scripts/measure_phase15_settings.py` is GET-only and non-destructive. It reads simulation status before and after, samples 23 browser/API surfaces three times each, verifies 11 scenario definitions, verifies the session CSV response and writes `data/manifests/phase15_settings_performance.json`. It never starts, pauses, resumes or stops the simulator.

## Environment

| Field | Value |
| --- | --- |
| Generated at | `2026-11-28T02:27:45.020042+00:00` |
| Python | `3.12.10` |
| Platform | `Windows-11-10.0.26200-SP0` |
| Frontend | `http://localhost:3000` |
| Backend | `http://localhost:8010/api/v1` |
| Sample count | `3` |
| App version | `1.0.0-phase15` |
| Backend health | `ok` |
| Simulation before/after | `stopped` / `stopped` |
| Simulation unchanged | `true` |

## Results

All values are milliseconds.

| Surface | p50 | p95 | Avg |
| --- | ---: | ---: | ---: |
| `settings_page_simulation` | 16.81 | 37.03 | 23.11 |
| `settings_page_financial` | 4.09 | 22.03 | 9.90 |
| `settings_aggregate` | 2076.36 | 2090.02 | 2079.51 |
| `settings_general` | 2051.26 | 2068.94 | 2057.01 |
| `settings_financial` | 2064.89 | 2106.53 | 2077.78 |
| `settings_notifications` | 2067.15 | 2083.90 | 2066.47 |
| `settings_activity` | 2060.79 | 2074.67 | 2061.62 |
| `settings_system_health` | 2092.43 | 2110.84 | 2092.90 |
| `settings_data_summary` | 2070.89 | 2072.34 | 2061.94 |
| `settings_diagnostics` | 2091.18 | 2092.19 | 2088.68 |
| `settings_model_management` | 2074.28 | 2089.55 | 2073.43 |
| `settings_check` | 2086.11 | 2090.09 | 2074.10 |
| `simulation_status` | 2067.26 | 2073.55 | 2058.87 |
| `simulation_config` | 2062.60 | 2068.60 | 2063.29 |
| `simulation_metrics` | 2052.16 | 2056.06 | 2053.37 |
| `simulation_live_monitor` | 2083.06 | 2102.03 | 2082.01 |
| `simulation_sessions` | 2063.75 | 2073.51 | 2056.58 |
| `simulation_scenarios` | 2049.50 | 2087.95 | 2059.37 |
| `simulation_scenario_executions` | 2053.89 | 2084.69 | 2058.16 |
| `simulation_events` | 2077.67 | 2078.83 | 2074.30 |
| `simulation_runs` | 2053.16 | 2056.30 | 2052.77 |
| `simulation_operations` | 2070.58 | 2135.29 | 2088.86 |
| `simulation_sessions_export` | 2053.15 | 2081.35 | 2058.05 |

The API surfaces show a consistent ~2.0–2.1 s local response baseline, matching the pre-Phase 15 localhost baseline recorded in earlier phase measurements. Browser view requests were 4.09–37.03 ms. No optimization was applied or claimed.

## Verification captured with the measurements

- Scenario definitions: `status=200`, `total=11`, `item_count=11`, no missing required fields.
- Scenario ids: `normal_business`, `high_volume`, `payment_failure_spike`, `increased_refunds`, `settlement_delay`, `settlement_discrepancy`, `overdue_invoices`, `unusual_amounts`, `fee_variance`, `tax_data_quality_review`, `mixed_anomalies`.
- Exact notice returned: `Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.`
- Session CSV: `status=200`, `content_type=text/csv; charset=utf-8`, `content_disposition=attachment; filename="phase15-simulation-sessions.csv"`, `filename=phase15-simulation-sessions.csv`, `row_count=50`, `verified=true`.
- Simulator remained stopped throughout.

## Interpretation

These are three-sample local verification figures, not production benchmarks. The script proves that Phase 15 settings and simulation reads are reachable, bounded and non-destructive, and that the simulator state is unchanged after measurement. Phase 14.5 special performance optimization has no explicit completion evidence; it remains `UNVERIFIED`/pending legacy follow-up and is not a Phase 15 blocker.
