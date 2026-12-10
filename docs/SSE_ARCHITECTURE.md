# SSE architecture

Phase 05 uses PostgreSQL as the sole source of truth. The simulator writes `financial_events` and `event_outbox` rows in the same transaction. Only after that transaction commits does the single backend dispatcher claim unpublished outbox rows, allocate `event_publications.publication_sequence`, insert publication rows and mark the outbox rows published. The SSE stream reads only committed publication rows; no financial state is derived from an uncommitted event.

## Delivery path

1. Phase 04 simulator commits a financial event and an outbox row.
2. `EventDispatcher` polls at `SSE_POLL_INTERVAL_MS` (250 ms default) using `FOR UPDATE SKIP LOCKED`.
3. `EventRepository` allocates the next value from `event_publications_publication_sequence_seq1`, inserts the public replay row and marks the outbox row published in one transaction.
4. `ConnectionManager` fans the serialized frame out to merchant-scoped subscriber queues. Slow or overflowing subscribers receive a `resync` frame instead of silently losing ordering.
5. `event_stream()` emits `retry`, `connected`, replayed `financial` frames, live `financial` frames and `heartbeat` frames.

## Ordering and cursors

`publication_sequence` is the browser-facing cursor and SSE `id`. It is allocated only by the committed-outbox drainer, so it cannot race with pre-commit financial sequence allocation. The `Last-Event-ID` header and `cursor` query parameter both feed the same replay logic. Replay is bounded by `SSE_REPLAY_LIMIT` (200 default); batch size is `SSE_BATCH_SIZE` (100 default).

## Resync cases

The stream emits `resync` for setup timeout, setup failure, cursor behind oldest retained publication, cursor ahead of server, connection limit, replay limit, schema mismatch, database unavailability and queue overflow. The frontend treats resync as authoritative-refetch intent and reconnects from the returned cursor.

## Operational limits

- `SSE_ENABLED=true`; max connections `SSE_MAX_CONNECTIONS=20`.
- Queue depth `SSE_QUEUE_SIZE=100`; heartbeat `SSE_HEARTBEAT_SECONDS=15`; browser reconnect `SSE_RETRY_MS=3000`.
- Setup timeout `SSE_SETUP_TIMEOUT_SECONDS=5`; DB retry backoff `SSE_DB_RETRY_BACKOFF_SECONDS=0.5`.
- Merchant ID is resolved from backend settings; browser-supplied merchant IDs are never trusted.

## Phase boundaries

Phase 05 does not add Redis fan-out, WebSocket transport, authentication, RAG, document extraction or Gemini answers. The `/api/v1/events/metrics` response is a local operational view backed by in-process counters and publication aggregates; it is not a durable billing or audit source.
