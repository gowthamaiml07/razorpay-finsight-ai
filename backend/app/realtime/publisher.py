from sqlalchemy.orm import Session

from app.realtime.sse import EventBroadcaster
from app.schemas.events import FinancialEventPayload


class TransactionalEventPublisher:
    def __init__(self, broadcaster: EventBroadcaster) -> None:
        self.broadcaster = broadcaster

    async def commit_and_publish(self, db: Session, event: FinancialEventPayload) -> None:
        db.commit()
        await self.broadcaster.publish(event)
