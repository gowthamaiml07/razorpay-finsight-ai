# Live payment feed

Phase 09 reuses the Phase 05 committed-outbox SSE stream; it does not add a second connection or a browser-side simulator.

## One shared stream

- `EventStreamManager` remains the only creator of `EventSource`.
- `EventStreamProvider` starts the stream once at shell level.
- Dashboard and transaction tabs share that one connection through the same browser context.
- Event IDs and sequence numbers are deduplicated; cursors advance only on accepted frames.
- Reconnect uses `Last-Event-ID`/cursor replay with backoff and resync handling.
- Heartbeats update diagnostics only and do not invalidate financial queries.

## Transaction event handling

Payment, refund, settlement, adjustment and anomaly events invalidate these transaction query families through the shared 300 ms debounced path:

- `summary`, `trends`, `payment-methods`, `failures` and `explorer`
- `detail`, `timeline`, `breakdown`, `settlements`, `refunds`, `invoice` and `evidence`
- cross-page `metrics`, dashboard overview and settlement explorer/detail families where the event is relevant

SSE payloads are change signals only. The browser refetches authoritative API responses and never adds event amounts to visible totals.

## Filtered views

- An unrestricted default explorer view refetches immediately after a debounced invalidation.
- A filtered, sorted or paginated view keeps the user's URL state and shows `New transactions available. Current filters and page are preserved.`
- The indicator does not silently reset status filters, date basis, custom range, sort or page.
- Payment status and live-feed category filters are separate controls; pausing the display feed does not pause the simulator or the stream.

## Visible status and evidence

- The shell shows stream state, heartbeat/error, data mode and server cursor.
- The explorer shows a `Stream connected` status and a labelled live activity feed.
- Event evidence is linked to `/events/recent`; detail evidence cites committed `financial_events` alongside persisted record fields.
- Simulated events remain labelled and are never presented as live merchant activity.

## Verification scope

Playwright covers one EventSource, SSE headers, connected/reconnecting states, committed financial delivery, multi-tab synchronization, cursor replay without duplicate rows, filtered-view indicators, fallback polling after stream failure and simulation status propagation. Phase 09 additionally verifies that new-record indicators do not trigger explorer refetches that would reset filters or pagination.
