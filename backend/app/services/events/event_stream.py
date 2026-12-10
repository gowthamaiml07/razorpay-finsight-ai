import asyncio
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any

from fastapi import Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.schemas.events import EventConnectedMessage, EventHeartbeatMessage, EventResyncReason
from app.services.events.connection_manager import (
    STREAM_END_SENTINEL,
    connection_manager,
    format_resync,
    format_retry,
    format_sse_event,
)
from app.services.events.event_dispatcher import event_dispatcher
from app.services.events.event_metrics import event_metrics
import app.services.events.event_repository as event_repository
import app.services.events.replay_service as replay_service

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_cursor(value: str | None) -> int | None:
    if value is None or not str(value).strip():
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return -1


def _load_status(merchant_id: str) -> dict[str, Any]:
    db: Session = event_dispatcher.session_factory()
    try:
        return dict(event_repository.get_publication_status(db, merchant_id))
    finally:
        db.close()


async def _resync(
    reason: EventResyncReason,
    cursor: int,
    server_cursor: int,
) -> AsyncIterator[str]:
    yield format_resync(reason, cursor, server_cursor)


async def event_stream(
    request: Request,
    cursor: int | None,
    event_type: str | None,
    last_event_id: str | None,
    merchant_id: str | None = None,
) -> AsyncIterator[str]:
    merchant_id = merchant_id or tenant_context.get_merchant_id()
    setup_started = time.monotonic()
    event_metrics.record_replay_request()
    requested_cursor = cursor if cursor is not None else parse_cursor(last_event_id)
    effective_cursor = 0 if requested_cursor is None else int(requested_cursor)
    yield format_retry(settings.sse_retry_ms)

    try:
        status = await asyncio.wait_for(
            asyncio.to_thread(_load_status, merchant_id),
            timeout=settings.sse_setup_timeout_seconds,
        )
    except asyncio.TimeoutError:
        async for frame in _resync("setup_timeout", effective_cursor, 0):
            yield frame
        return
    except SQLAlchemyError:
        logger.warning("sse stream setup failed", exc_info=True)
        async for frame in _resync("setup_failed", effective_cursor, 0):
            yield frame
        return

    server_cursor = int(status["last_published_sequence"] or 0)
    oldest_sequence = int(status["oldest_published_sequence"] or 0)
    if effective_cursor == 0 and server_cursor > settings.sse_replay_limit:
        effective_cursor = server_cursor - settings.sse_replay_limit
    reason = replay_service.resync_reason(effective_cursor, server_cursor, oldest_sequence)
    if reason is not None:
        async for frame in _resync(reason, effective_cursor, server_cursor):
            yield frame
        return

    subscriber = connection_manager.subscribe(
        merchant_id=merchant_id,
        event_type=event_type,
        cursor=server_cursor,
    )
    if subscriber is None:
        async for frame in _resync("connection_limit", effective_cursor, server_cursor):
            yield frame
        return
    event_metrics.record_connection_opened(time.monotonic() - setup_started)

    try:
        connected = EventConnectedMessage(
            merchant_id=merchant_id,
            replay_cursor=effective_cursor,
            server_time=utcnow(),
            retry_ms=settings.sse_retry_ms,
        )
        yield format_sse_event("connected", connected.model_dump(mode="json"))

        replay_count = 0
        last_sequence = effective_cursor
        replay_limited = False
        try:
            for batch in replay_service.iter_replay_batches(
                session_factory=event_dispatcher.session_factory,
                merchant_id=merchant_id,
                cursor=effective_cursor,
                up_to_sequence=server_cursor,
                event_type=event_type,
                total_limit=settings.sse_replay_limit,
                batch_size=min(settings.sse_batch_size, settings.sse_replay_limit),
            ):
                if await request.is_disconnected():
                    return
                for event in batch.items:
                    yield format_sse_event("financial", event, event_id=event["event_sequence"])
                    last_sequence = int(event["event_sequence"])
                    replay_count += 1
                    event_metrics.record_delivered(1)
                subscriber.cursor = max(subscriber.cursor, last_sequence)
                if batch.has_more and replay_count >= settings.sse_replay_limit:
                    replay_limited = True
            event_metrics.record_replayed(replay_count)
            if replay_limited:
                yield format_resync("replay_limit", last_sequence, server_cursor)
        except SQLAlchemyError:
            logger.warning("sse replay failed", exc_info=True)
            yield format_resync("database_unavailable", last_sequence, server_cursor)
        finally:
            subscriber.cursor = max(subscriber.cursor, server_cursor)

        heartbeat_seconds = max(1, settings.sse_heartbeat_seconds)
        last_heartbeat = time.monotonic()
        while True:
            if await request.is_disconnected():
                return
            remaining = max(0.001, heartbeat_seconds - (time.monotonic() - last_heartbeat))
            try:
                frame = await asyncio.wait_for(subscriber.queue.get(), timeout=remaining)
            except asyncio.TimeoutError:
                now = utcnow()
                delay = time.monotonic() - last_heartbeat
                last_heartbeat = time.monotonic()
                event_metrics.record_heartbeat(max(0.0, delay - heartbeat_seconds))
                heartbeat = EventHeartbeatMessage(
                    server_time=now,
                    last_event_sequence=subscriber.cursor,
                    active_connections=connection_manager.active_count,
                )
                yield format_sse_event("heartbeat", heartbeat.model_dump(mode="json"))
                continue
            if frame == STREAM_END_SENTINEL:
                return
            yield frame
            event_metrics.record_delivered(1)
    except asyncio.CancelledError:
        logger.info(
            "sse client disconnected",
            extra={"subscriber_id": subscriber.subscriber_id, "merchant_id": merchant_id},
        )
        raise
    finally:
        connection_manager.unsubscribe(subscriber)
