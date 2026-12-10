import asyncio
from types import SimpleNamespace
from uuid import uuid4

from app.realtime.publisher import TransactionalEventPublisher
from app.realtime.sse import EventBroadcaster
from app.schemas.events import FinancialEventPayload


def test_publisher_commits_before_publishing() -> None:
    order: list[str] = []
    db = SimpleNamespace(commit=lambda: order.append("commit"))
    broadcaster = EventBroadcaster()
    publisher = TransactionalEventPublisher(broadcaster)
    event = FinancialEventPayload(
        event_id=str(uuid4()),
        event_type="payment.captured",
        merchant_id="merchant_finsight_demo",
        occurred_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        entity_id="pay_demo_0001",
    )

    original_publish = broadcaster.publish

    async def tracked_publish(item: FinancialEventPayload) -> None:
        order.append("publish")
        await original_publish(item)

    broadcaster.publish = tracked_publish
    asyncio.run(publisher.commit_and_publish(db, event))
    assert order == ["commit", "publish"]
