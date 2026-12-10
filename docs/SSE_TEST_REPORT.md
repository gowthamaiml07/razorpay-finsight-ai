# Phase 05 SSE test report

## Executed verification

```text
From backend:
.venv/Scripts/python -m pytest -q
54 passed, 1 Starlette anyio.abc.BlockingPortal deprecation warning in 13.65s

.venv/Scripts/python -m alembic current
2f6a9b1c4d80 (head)

.venv/Scripts/python -m alembic check
No new upgrade operations detected.
Known non-fatal warning: detected event_publications_publication_sequence_seq1 as SERIAL.

From repository root:
npm run test --prefix frontend
4 files passed, 29 tests passed

npm run typecheck --prefix frontend
exit 0

npm run lint --prefix frontend
exit 0

npm run build --prefix frontend
Compiled successfully; 14 static pages generated.

backend/.venv/Scripts/python scripts/validate_dataset.py
validation_passed=true; 23 checks PASS

npm run test:e2e
22 passed, 6 skipped, 0 failed (2.0m)
```

The six skips are intentional: one desktop skip of the mobile navigation test and five mobile skips of desktop/multi-tab scenarios. During verification, stale frontend unit expectations were aligned with the final 50 ms debounced snapshot notifications and targeted transaction handling; the final suite is green.

## Live DB/SSE demonstration

Before the live demo: transactions `27234`, event publications `37321`, cursor `37321`, simulation runs `45`.

A local run at speed 5 with `max_transactions=40` produced:

```text
start_status running speed 5 active_run_id 047d37b1-0b81-4b5b-88b8-a5f626c0067e
stream_status 200 text/event-stream; charset=utf-8 cache-control no-cache
connected_ms 2073.9 (includes client/urllib setup)
first_financial_ms 2080.3
financial_events_observed 8
frame_sample connected, settlement.processing, settlement.completed,
  payment.captured, settlement.processing, settlement.completed,
  settlement.processing, settlement.completed, payment.created
recent_count 5
recent_event_types payment.authorized, payment.captured, payment.created,
  payment.authorized, payment.captured
stop_status stopped total_events_generated 23126
```

Backend stream metrics during the demo: `events_pending_total=0`, connection setup avg `0.031361s`, p95 `0.11s`; publish latency avg `0.008815s`, p95 `0.014579s`; DB pool size `5`, checked in `4`, checked out `1`, overflow `0`. After the demo: transactions `27261`, event publications `37427`, cursor `37427`, simulation runs `47`. Simulator state was stopped.

## Screenshots and browser checks

- `storage/sse-connected-desktop.png`
- `storage/sse-connected-mobile.png`
- `storage/sse-reconnecting-desktop.png`
- `storage/sse-reconnecting-mobile.png`

Required local URLs were opened after both services were reachable: dashboard, transactions, settlements, settings, alerts, API docs, event status, event metrics and recent events. Browser automation cannot visually inspect screenshot pixels in this environment; human visual review is still recommended.

## Known issues

- Vitest warns that `vitest.config.ts` uses ESM syntax under a CommonJS-loaded config; tests pass.
- SQLAlchemy/Alembic emits a non-fatal sequence-as-SERIAL warning for `event_publications_publication_sequence_seq1`; no upgrade operations are missing.
- Redis fan-out, production authentication, RAG, document extraction, Gemini integration and public deployment remain out of scope for Phase 05.
