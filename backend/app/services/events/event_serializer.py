import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any

from app.schemas.events import FinancialStreamEvent


def _occurred_at(row: Mapping[str, Any]) -> datetime:
    value = row.get("occurred_at")
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return datetime.now(timezone.utc)


def _payload(row: Mapping[str, Any]) -> dict[str, Any]:
    value = row.get("payload")
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        decoded = json.loads(value)
        if isinstance(decoded, dict):
            return decoded
    return {}


def serialize_event(row: Mapping[str, Any]) -> dict[str, Any]:
    event_sequence = int(row.get("event_sequence") or row.get("publication_sequence") or 0)
    sequence_number = int(row.get("sequence_number") or event_sequence)
    event = FinancialStreamEvent(
        event_id=str(row["event_id"]),
        event_sequence=event_sequence,
        sequence_number=sequence_number,
        event_type=str(row["event_type"]),
        merchant_id=str(row["merchant_id"]),
        entity_id=str(row.get("entity_id") or ""),
        occurred_at=_occurred_at(row),
        simulation_run_id=row.get("simulation_run_id"),
        schema_version=str(row.get("schema_version") or "1.0"),
        payload=_payload(row),
    )
    return event.model_dump(mode="json")


def serialize_many(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [serialize_event(row) for row in rows]
