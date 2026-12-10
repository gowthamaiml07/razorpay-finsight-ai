# Event stream API

Base path: `/api/v1/events`. Interactive docs: `/docs`. App version: `1.0.0-phase05`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/stream` | SSE stream of committed financial events. |
| `GET` | `/recent` | Recent committed publication rows with cursor pagination. |
| `GET` | `/status` | Stream enablement, merchant, cursor, active connections, simulation status and data mode. |
| `GET` | `/metrics` | Connection, delivery, replay, publish latency and DB pool metrics. |

## Stream request

```http
GET /api/v1/events/stream?cursor=37380&event_type=payment.captured
Accept: text/event-stream
Cache-Control: no-cache
Last-Event-ID: 37380
```

`cursor` and `Last-Event-ID` are optional and safe integers. `event_type` is optional and max 64 characters. Merchant context is server-controlled. Response headers include `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-cache`, `Connection: keep-alive` and `X-Accel-Buffering: no`.

## Frame shapes

The first line is `retry: <ms>`. Subsequent named frames carry a JSON `data:` payload.

- `event: connected` — `merchant_id`, `replay_cursor`, `server_time`, `retry_ms`, `data_mode`.
- `event: financial`, `id: <publication_sequence>` — `event_id`, `event_sequence`, `sequence_number`, `event_type`, `merchant_id`, `entity_id`, `occurred_at`, `simulation_run_id`, `schema_version`, `payload`, `data_mode`.
- `event: heartbeat` — `server_time`, `last_event_sequence`, `active_connections`.
- `event: resync` — `reason`, `cursor`, `server_cursor`, `server_time`.

`financial` payloads deliberately have no `type` field; the SSE event name identifies the frame type. Payload amounts remain integer paise. All timestamps are UTC in the API and Asia/Kolkata in the frontend.

## Recent events

```http
GET /api/v1/events/recent?limit=5&cursor=0
```

Response: `{ items, next_cursor, has_more }`. `cursor=0` returns the newest window. A positive cursor returns records older than that publication sequence.

## Errors and recovery

Validation errors use the standard versioned FastAPI error shape. A closed stream is not a fake success: the frontend marks the connection reconnecting and refetches authoritative APIs after replay or resync. `resync` reasons include `setup_timeout`, `setup_failed`, `sequence_gap`, `cursor_behind`, `connection_limit`, `replay_limit`, `schema_mismatch`, `database_unavailable` and `queue_overflow`.

Live verification result: stream status `200`, expected content type/cache control, connected frame received, replayed financial frames delivered after committed simulation events.
