import asyncio
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.config import settings
from app.schemas.events import EventResyncMessage, EventResyncReason
from app.services.events.event_metrics import event_metrics

logger = logging.getLogger(__name__)

STREAM_END_SENTINEL = "\x00finsight-stream-end"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def format_sse_event(event: str, data: Mapping[str, Any] | str, event_id: int | str | None = None) -> str:
    payload = data if isinstance(data, str) else json.dumps(data, separators=(",", ":"), default=str)
    lines = [f"event: {event}"]
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"data: {payload}")
    return "\n".join(lines) + "\n\n"


def format_retry(retry_ms: int | None = None) -> str:
    return f"retry: {retry_ms or settings.sse_retry_ms}\n\n"


def format_resync(
    reason: EventResyncReason,
    cursor: int,
    server_cursor: int,
    server_time: datetime | None = None,
) -> str:
    message = EventResyncMessage(
        reason=reason,
        cursor=max(0, int(cursor)),
        server_cursor=max(0, int(server_cursor)),
        server_time=server_time or utcnow(),
    )
    return format_sse_event("resync", message.model_dump(mode="json"))


@dataclass(eq=False)
class EventSubscriber:
    queue: asyncio.Queue[str]
    merchant_id: str
    event_type: str | None = None
    cursor: int = 0
    subscriber_id: str = field(default_factory=lambda: uuid4().hex[:12])
    closed: bool = False


class ConnectionManager:
    def __init__(self) -> None:
        self._subscribers: set[EventSubscriber] = set()
        self._server_cursor = 0

    @property
    def active_count(self) -> int:
        return len(self._subscribers)

    @property
    def server_cursor(self) -> int:
        return self._server_cursor

    def set_server_cursor(self, sequence: int) -> None:
        self._server_cursor = max(self._server_cursor, int(sequence or 0))

    def subscribe(
        self,
        merchant_id: str,
        event_type: str | None = None,
        cursor: int = 0,
    ) -> EventSubscriber | None:
        if len(self._subscribers) >= settings.sse_max_connections:
            event_metrics.record_connection_rejected()
            logger.warning(
                "sse connection rejected",
                extra={"merchant_id": merchant_id, "active_connections": self.active_count},
            )
            return None
        subscriber = EventSubscriber(
            queue=asyncio.Queue(maxsize=settings.sse_queue_size),
            merchant_id=merchant_id,
            event_type=event_type,
            cursor=max(0, int(cursor or 0)),
        )
        self._subscribers.add(subscriber)
        logger.info(
            "sse connection opened",
            extra={
                "subscriber_id": subscriber.subscriber_id,
                "merchant_id": merchant_id,
                "active_connections": self.active_count,
            },
        )
        return subscriber

    def unsubscribe(self, subscriber: EventSubscriber) -> None:
        if subscriber not in self._subscribers:
            return
        self._subscribers.discard(subscriber)
        subscriber.closed = True
        event_metrics.record_connection_closed()
        logger.info(
            "sse connection closed",
            extra={
                "subscriber_id": subscriber.subscriber_id,
                "merchant_id": subscriber.merchant_id,
                "active_connections": self.active_count,
            },
        )

    def publish(self, event: Mapping[str, Any]) -> int:
        sequence = int(event.get("event_sequence") or 0)
        if sequence <= 0:
            return 0
        merchant_id = str(event.get("merchant_id") or "")
        event_type = str(event.get("event_type") or "")
        frame = format_sse_event("financial", dict(event), event_id=sequence)
        self.set_server_cursor(sequence)
        delivered = 0
        for subscriber in tuple(self._subscribers):
            if subscriber.closed:
                continue
            if merchant_id and subscriber.merchant_id != merchant_id:
                continue
            if subscriber.event_type and subscriber.event_type != event_type:
                continue
            if sequence <= subscriber.cursor:
                continue
            try:
                subscriber.queue.put_nowait(frame)
            except asyncio.QueueFull:
                self._drop_slow_subscriber(subscriber)
                continue
            subscriber.cursor = sequence
            delivered += 1
        return delivered

    @staticmethod
    def _force_put(queue: asyncio.Queue[str], frame: str) -> None:
        while True:
            try:
                queue.put_nowait(frame)
                return
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

    def _drop_slow_subscriber(self, subscriber: EventSubscriber) -> None:
        while True:
            try:
                subscriber.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        self._force_put(subscriber.queue, format_resync("slow_client", subscriber.cursor, self._server_cursor))
        self._force_put(subscriber.queue, STREAM_END_SENTINEL)
        event_metrics.record_connection_dropped()
        logger.warning(
            "sse slow client dropped",
            extra={
                "subscriber_id": subscriber.subscriber_id,
                "merchant_id": subscriber.merchant_id,
                "server_cursor": self._server_cursor,
            },
        )
        self.unsubscribe(subscriber)

    async def close_all(self) -> None:
        for subscriber in tuple(self._subscribers):
            self._force_put(subscriber.queue, STREAM_END_SENTINEL)
            self.unsubscribe(subscriber)


connection_manager = ConnectionManager()
