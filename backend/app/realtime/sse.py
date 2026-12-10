from collections.abc import AsyncIterator, Callable

from fastapi.responses import StreamingResponse

from app.core import tenant_context
from app.core.config import settings
from app.schemas.events import FinancialEventPayload
from app.services.events.connection_manager import STREAM_END_SENTINEL, connection_manager


class EventBroadcaster:
    async def subscribe(self) -> AsyncIterator[str]:
        subscriber = connection_manager.subscribe(merchant_id=tenant_context.get_merchant_id())
        if subscriber is None:
            return
        try:
            while True:
                frame = await subscriber.queue.get()
                if frame == STREAM_END_SENTINEL:
                    return
                yield frame
        finally:
            connection_manager.unsubscribe(subscriber)

    async def publish(self, event: FinancialEventPayload) -> None:
        payload = event.model_dump(mode="json")
        payload.setdefault("event_sequence", connection_manager.server_cursor + 1)
        connection_manager.publish(payload)

    @property
    def subscriber_count(self) -> int:
        return connection_manager.active_count


broadcaster = EventBroadcaster()


def sse_response(subscribe: Callable[[], AsyncIterator[str]]) -> StreamingResponse:
    return StreamingResponse(
        subscribe(),
        headers={
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
