from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import SecurityEvent


def record_event(
    db: Session,
    *,
    merchant_id: str,
    event_type: str,
    outcome: str,
    user_id: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> SecurityEvent:
    event = SecurityEvent(
        merchant_id=merchant_id,
        user_id=user_id,
        event_type=event_type,
        outcome=outcome,
        details=details or {},
    )
    db.add(event)
    if commit:
        db.commit()
    return event


def failure_count(
    db: Session,
    *,
    merchant_id: str,
    event_type: str,
    email: str,
    within_seconds: int,
    user_id: str | None = None,
) -> int:
    since = datetime.now(timezone.utc) - timedelta(seconds=within_seconds)
    statement = select(func.count(SecurityEvent.id)).where(
        SecurityEvent.merchant_id == merchant_id,
        SecurityEvent.event_type == event_type,
        SecurityEvent.created_at >= since,
        SecurityEvent.details["email"].astext == email,
    )
    if user_id is not None:
        statement = statement.where(SecurityEvent.user_id == user_id)
    return int(db.scalar(statement) or 0)


def list_events(
    db: Session,
    merchant_id: str,
    *,
    limit: int = 100,
    offset: int = 0,
    event_type: str | None = None,
) -> tuple[list[SecurityEvent], int]:
    filters = [SecurityEvent.merchant_id == merchant_id]
    if event_type:
        filters.append(SecurityEvent.event_type == event_type)
    total = int(db.scalar(select(func.count(SecurityEvent.id)).where(*filters)) or 0)
    items = list(
        db.scalars(
            select(SecurityEvent)
            .where(*filters)
            .order_by(SecurityEvent.created_at.desc(), SecurityEvent.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return items, total
