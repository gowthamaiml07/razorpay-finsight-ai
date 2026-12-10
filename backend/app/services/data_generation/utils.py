import hashlib
import random
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session


def deterministic_rng(seed: int, *parts: object) -> random.Random:
    digest = hashlib.sha256(":".join(str(part) for part in (seed, *parts)).encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generated_id(prefix: str, merchant_index: int, sequence: int) -> str:
    return f"gen-{prefix}-{merchant_index:02d}-{sequence:05d}"


def chunked(items: Sequence[Mapping[str, Any]], size: int) -> Iterable[Sequence[Mapping[str, Any]]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def missing_ids(db: Session, model: Any, ids: Sequence[str]) -> set[str]:
    id_column = getattr(model, "id", None) or getattr(model, "event_id")
    found: set[str] = set()
    for start in range(0, len(ids), 1000):
        batch = ids[start : start + 1000]
        found.update(db.scalars(select(id_column).where(id_column.in_(batch))).all())
    return set(ids) - found


def insert_rows(db: Session, table: Any, rows: Sequence[Mapping[str, Any]], batch_size: int = 1000) -> int:
    if not rows:
        return 0
    for batch in chunked(rows, batch_size):
        db.execute(table.insert(), [dict(row) for row in batch])
    return len(rows)


def weighted_choice(rng: random.Random, values: Sequence[Any], weights: Sequence[int]) -> Any:
    return rng.choices(list(values), weights=list(weights), k=1)[0]
