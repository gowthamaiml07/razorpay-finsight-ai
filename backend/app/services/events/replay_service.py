from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.services.events.event_repository import fetch_replay
from app.services.events.event_serializer import serialize_event


@dataclass
class ReplayBatch:
    items: list[dict[str, Any]]
    next_cursor: int
    has_more: bool


def resync_reason(
    cursor: int,
    server_cursor: int,
    oldest_sequence: int | None,
) -> str | None:
    if cursor < 0:
        return "invalid_cursor"
    if cursor > server_cursor:
        return "cursor_expired"
    if cursor > 0 and oldest_sequence is not None and oldest_sequence > 0 and cursor < oldest_sequence - 1:
        return "cursor_expired"
    return None


def is_duplicate(after_sequence: int, event: Mapping[str, Any]) -> bool:
    return int(event.get("event_sequence") or 0) <= after_sequence


def filter_duplicates(events: Sequence[Mapping[str, Any]], after_sequence: int) -> list[dict[str, Any]]:
    return [dict(event) for event in events if not is_duplicate(after_sequence, event)]


def load_replay_batch(
    db: Session,
    merchant_id: str,
    cursor: int,
    up_to_sequence: int | None,
    event_type: str | None,
    limit: int,
) -> ReplayBatch:
    rows = fetch_replay(db, merchant_id, cursor, limit + 1, up_to_sequence, event_type)
    has_more = len(rows) > limit
    items = [serialize_event(row) for row in rows[:limit]]
    next_cursor = int(items[-1]["event_sequence"]) if items else cursor
    return ReplayBatch(items=items, next_cursor=next_cursor, has_more=has_more)


def iter_replay_batches(
    session_factory: Callable[[], Session],
    merchant_id: str,
    cursor: int,
    up_to_sequence: int | None,
    event_type: str | None,
    total_limit: int,
    batch_size: int,
) -> Iterator[ReplayBatch]:
    after = cursor
    remaining = total_limit
    while remaining > 0:
        size = min(batch_size, remaining)
        db = session_factory()
        try:
            batch = load_replay_batch(db, merchant_id, after, up_to_sequence, event_type, size)
        finally:
            db.close()
        if not batch.items:
            return
        yield batch
        after = batch.next_cursor
        remaining -= len(batch.items)
        if not batch.has_more:
            return
