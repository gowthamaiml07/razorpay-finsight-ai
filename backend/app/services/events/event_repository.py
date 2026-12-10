from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.models import EventOutbox, EventPublication, FinancialEvent


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _wire_row(row: EventOutbox, publication_sequence: int) -> dict[str, Any]:
    return {
        "event_id": row.event_id,
        "event_sequence": int(publication_sequence),
        "sequence_number": int(row.sequence_number),
        "event_type": row.event_type,
        "merchant_id": row.merchant_id,
        "entity_id": row.entity_id,
        "occurred_at": row.occurred_at,
        "simulation_run_id": row.simulation_run_id,
        "schema_version": row.schema_version,
        "payload": row.payload,
        "published_at": row.created_at,
    }


def _replay_columns() -> tuple[Any, ...]:
    return (
        EventPublication.publication_sequence.label("event_sequence"),
        EventPublication.event_id.label("event_id"),
        EventPublication.event_type.label("event_type"),
        EventPublication.occurred_at.label("occurred_at"),
        EventPublication.merchant_id.label("merchant_id"),
        FinancialEvent.sequence_number.label("sequence_number"),
        FinancialEvent.entity_id.label("entity_id"),
        FinancialEvent.payload.label("payload"),
        FinancialEvent.schema_version.label("schema_version"),
        FinancialEvent.simulation_run_id.label("simulation_run_id"),
    )


def _replay_filters(
    merchant_id: str,
    after_sequence: int,
    up_to_sequence: int | None,
    event_type: str | None,
) -> list[Any]:
    filters: list[Any] = [
        EventPublication.merchant_id == merchant_id,
        EventPublication.publication_sequence > after_sequence,
    ]
    if up_to_sequence is not None:
        filters.append(EventPublication.publication_sequence <= up_to_sequence)
    if event_type:
        filters.append(EventPublication.event_type == event_type)
    return filters


def claim_unpublished(db: Session, merchant_id: str, batch_size: int) -> list[EventOutbox]:
    statement = (
        select(EventOutbox)
        .where(
            EventOutbox.merchant_id == merchant_id,
            EventOutbox.published_at.is_(None),
        )
        .order_by(EventOutbox.sequence_number.asc(), EventOutbox.id.asc())
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )
    return list(db.scalars(statement).all())


def publish_batch(db: Session, merchant_id: str, batch_size: int) -> list[dict[str, Any]]:
    rows = claim_unpublished(db, merchant_id, batch_size)
    if not rows:
        db.rollback()
        return []
    published_at = utcnow()
    records = [
        {
            "event_id": row.event_id,
            "merchant_id": row.merchant_id,
            "event_type": row.event_type,
            "occurred_at": row.occurred_at,
            "published_at": published_at,
        }
        for row in rows
    ]
    inserted: dict[str, int] = {}
    try:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            statement = (
                pg_insert(EventPublication.__table__)
                .values(records)
                .on_conflict_do_nothing(index_elements=["event_id"])
                .returning(
                    EventPublication.__table__.c.event_id,
                    EventPublication.__table__.c.publication_sequence,
                )
            )
            inserted = {
                str(result.event_id): int(result.publication_sequence)
                for result in db.execute(statement).all()
            }
        else:
            for record in records:
                publication = EventPublication(**record)
                db.add(publication)
                db.flush()
                inserted[str(publication.event_id)] = int(publication.publication_sequence)
        if inserted:
            db.execute(
                sa.update(EventOutbox)
                .where(
                    EventOutbox.merchant_id == merchant_id,
                    EventOutbox.event_id.in_(inserted.keys()),
                )
                .values(published_at=published_at)
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    published_events: list[dict[str, Any]] = []
    for row in rows:
        publication_sequence = inserted.get(row.event_id)
        if publication_sequence is None:
            continue
        item = _wire_row(row, publication_sequence)
        item["published_at"] = published_at
        published_events.append(item)
    return published_events


def fetch_replay(
    db: Session,
    merchant_id: str,
    after_sequence: int,
    limit: int,
    up_to_sequence: int | None = None,
    event_type: str | None = None,
) -> list[dict[str, Any]]:
    statement = (
        select(*_replay_columns())
        .join(
            FinancialEvent,
            sa.and_(
                FinancialEvent.event_id == EventPublication.event_id,
                FinancialEvent.merchant_id == EventPublication.merchant_id,
            ),
        )
        .where(*_replay_filters(merchant_id, after_sequence, up_to_sequence, event_type))
        .order_by(EventPublication.publication_sequence.asc())
        .limit(limit)
    )
    return [dict(result._mapping) for result in db.execute(statement).all()]


def fetch_recent(
    db: Session,
    merchant_id: str,
    limit: int,
    cursor: int = 0,
    event_type: str | None = None,
) -> dict[str, Any]:
    filters: list[Any] = [EventPublication.merchant_id == merchant_id]
    if cursor > 0:
        filters.append(EventPublication.publication_sequence < cursor)
    if event_type:
        filters.append(EventPublication.event_type == event_type)
    total = int(
        db.scalar(select(func.count()).select_from(EventPublication).where(*filters)) or 0
    )
    statement = (
        select(*_replay_columns())
        .join(
            FinancialEvent,
            sa.and_(
                FinancialEvent.event_id == EventPublication.event_id,
                FinancialEvent.merchant_id == EventPublication.merchant_id,
            ),
        )
        .where(*filters)
        .order_by(EventPublication.publication_sequence.desc())
        .limit(limit + 1)
    )
    rows = [dict(result._mapping) for result in db.execute(statement).all()]
    items = rows[:limit]
    has_more = len(rows) > limit
    return {
        "items": items,
        "next_cursor": int(items[-1]["event_sequence"]) if has_more and items else None,
        "total": total,
        "has_more": has_more,
    }


def get_publication_status(db: Session, merchant_id: str) -> dict[str, Any]:
    last_sequence, last_published_at = db.execute(
        select(
            func.max(EventPublication.publication_sequence),
            func.max(EventPublication.published_at),
        ).where(EventPublication.merchant_id == merchant_id)
    ).one()
    oldest_sequence = db.scalar(
        select(func.min(EventPublication.publication_sequence)).where(
            EventPublication.merchant_id == merchant_id
        )
    )
    return {
        "last_published_sequence": int(last_sequence or 0),
        "last_published_at": last_published_at,
        "oldest_published_sequence": int(oldest_sequence or 0),
    }


def get_publication_stats(db: Session, merchant_id: str) -> dict[str, Any]:
    published = int(
        db.scalar(
            select(func.count(EventPublication.publication_sequence)).where(
                EventPublication.merchant_id == merchant_id
            )
        )
        or 0
    )
    pending = int(
        db.scalar(
            select(func.count(EventOutbox.id)).where(
                EventOutbox.merchant_id == merchant_id,
                EventOutbox.published_at.is_(None),
            )
        )
        or 0
    )
    by_type = dict(
        db.execute(
            select(EventPublication.event_type, func.count(EventPublication.publication_sequence))
            .where(EventPublication.merchant_id == merchant_id)
            .group_by(EventPublication.event_type)
        ).all()
    )
    return {
        "total_published": published,
        "pending_publications": pending,
        "published_by_type": {str(key): int(value) for key, value in by_type.items()},
    }


def get_pending_count(db: Session, merchant_id: str | None = None) -> int:
    merchant_id = merchant_id or tenant_context.get_merchant_id()
    return int(
        db.scalar(
            select(func.count(EventOutbox.id)).where(
                EventOutbox.merchant_id == merchant_id,
                EventOutbox.published_at.is_(None),
            )
        )
        or 0
    )
