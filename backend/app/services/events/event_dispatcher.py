import asyncio
import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.db.session import SessionLocal
import app.services.events.event_repository as event_repository
from app.services.events.connection_manager import connection_manager
from app.services.events.event_metrics import event_metrics
from app.services.events.event_serializer import serialize_event

logger = logging.getLogger(__name__)


class EventDispatcher:
    def __init__(self) -> None:
        self.session_factory: Callable[[], Session] = SessionLocal
        self.poll_interval_seconds: float = settings.sse_poll_interval_ms / 1000
        self.batch_size: int = settings.sse_batch_size
        self.retry_attempts: int = 3
        self._process_guard = threading.Lock()
        self._guard_held = False
        self._state_lock = threading.Lock()
        self._stop_event: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._shutting_down = False

    @property
    def active_connections(self) -> int:
        return connection_manager.active_count

    async def startup(self) -> None:
        if not settings.sse_enabled:
            logger.info("sse dispatcher disabled")
            return
        with self._state_lock:
            if self._task is not None and not self._task.done():
                return
            if not self._process_guard.acquire(blocking=False):
                logger.warning("sse dispatcher already running in this process")
                return
            self._guard_held = True
            self._shutting_down = False
            self._stop_event = asyncio.Event()
            self._task = asyncio.create_task(self._poll_loop(), name="finsight-event-dispatcher")
        try:
            status = await asyncio.to_thread(self._load_initial_status)
            connection_manager.set_server_cursor(status["last_published_sequence"])
        except SQLAlchemyError:
            logger.warning("sse dispatcher initial status unavailable", exc_info=True)
        logger.info(
            "sse dispatcher started",
            extra={
                "poll_interval_ms": int(self.poll_interval_seconds * 1000),
                "batch_size": self.batch_size,
            },
        )

    async def shutdown(self) -> None:
        with self._state_lock:
            self._shutting_down = True
            stop_event = self._stop_event
            task = self._task
        if stop_event is not None:
            stop_event.set()
        if task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        with self._state_lock:
            self._task = None
            self._stop_event = None
            if self._guard_held and self._process_guard.locked():
                self._process_guard.release()
            self._guard_held = False
        logger.info("sse dispatcher stopped")

    def _load_initial_status(self) -> dict[str, object]:
        db = self.session_factory()
        try:
            return event_repository.get_publication_status(db, tenant_context.get_merchant_id())
        finally:
            db.close()

    async def _poll_loop(self) -> None:
        while True:
            with self._state_lock:
                stop_event = self._stop_event
                shutting_down = self._shutting_down
            if stop_event is None or shutting_down:
                return
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=max(0.001, self.poll_interval_seconds))
                return
            except asyncio.TimeoutError:
                pass
            try:
                await self._publish_cycle()
            except asyncio.CancelledError:
                return
            except Exception:
                logger.exception("sse dispatcher cycle failed")

    def _drain_once_sync(self) -> list[dict[str, object]]:
        for attempt in range(self.retry_attempts):
            db = self.session_factory()
            try:
                events = event_repository.publish_batch(db, tenant_context.get_merchant_id(), self.batch_size)
                return list(events)
            except SQLAlchemyError as exc:
                db.rollback()
                logger.warning(
                    "sse outbox drain failed",
                    extra={"attempt": attempt + 1, "error_type": type(exc).__name__},
                )
                if attempt >= self.retry_attempts - 1:
                    return []
                delay = settings.sse_db_retry_backoff_seconds * (2**attempt)
                time.sleep(delay)
            finally:
                db.close()
        return []

    async def _publish_cycle(self) -> int:
        events = await asyncio.to_thread(self._drain_once_sync)
        for event in events:
            published_at = event.get("published_at")
            latency: float | None = None
            if isinstance(published_at, datetime):
                latency = max(0.0, (datetime.now(timezone.utc) - published_at).total_seconds())
            wire_event = serialize_event(event)
            delivered = connection_manager.publish(wire_event)
            event_metrics.record_published(1, latency)
            event_metrics.record_delivered(delivered)
            if isinstance(published_at, datetime):
                event_metrics.set_last_published(int(event["event_sequence"]), published_at)
            logger.debug(
                "sse event published",
                extra={
                    "event_id": wire_event["event_id"],
                    "event_sequence": wire_event["event_sequence"],
                    "delivered": delivered,
                },
            )
        return len(events)

    async def publish_pending(self) -> int:
        return await self._publish_cycle()


event_dispatcher = EventDispatcher()
