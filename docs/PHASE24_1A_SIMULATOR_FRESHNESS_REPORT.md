# Phase 24.1A simulator freshness

The disposable-environment test compares a monthly revenue answer with an independent read-only PostgreSQL aggregate. It then waits for a committed capture event beyond the pre-run cursor, independently recomputes revenue, and submits a follow-up that refers to the previous amount. Test cleanup stops the simulator.

See the final sign-off for the observed values and outcome.

The first run stopped after reading older captures. The recent-events endpoint uses its cursor as an exclusive upper bound for backward pagination. That test run confirmed cleanup and an unchanged monthly calculation, so it did not establish freshness. The corrected check polls the newest captures and requires a publication sequence strictly above the baseline before measuring any delta.

## Verified run on 5 December 2026

The isolated simulator emitted a committed capture at publication sequence 80635. Independent PostgreSQL aggregation rose from 36,110,600 to 36,289,900 paise, a change of 179,300 paise. The original response cutoff was 13:21:54.071106 UTC. The follow-up cutoff was 13:22:03.526969 UTC.

The follow-up “Show this amount again.” kept the period and returned the current amount. It showed the previous snapshot and current PostgreSQL figure, included citations, and received ALLOW_SUPPORTED with origin gemini_generated. The original saved response retained 36,110,600 paise. The test stopped the disposable simulator and checked its status.

[Isolated browser evidence](../storage/logs/phase24_isolated_b292cf4c777a/initial.log)
