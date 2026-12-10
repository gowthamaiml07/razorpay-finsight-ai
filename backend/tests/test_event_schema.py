from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.events import FinancialEventPayload, FinancialStreamEvent


def test_financial_event_schema() -> None:
    event = FinancialEventPayload(
        event_id=str(uuid4()),
        event_type="payment.captured",
        merchant_id="merchant_finsight_demo",
        occurred_at=datetime.now(timezone.utc),
        entity_id="pay_demo_0001",
        payload={"amount_paise": 125000, "currency": "INR"},
    )
    assert event.event_type == "payment.captured"
    assert event.payload["amount_paise"] == 125000


def test_financial_event_rejects_unknown_type() -> None:
    with pytest.raises(ValidationError):
        FinancialEventPayload(
            event_id=str(uuid4()),
            event_type="payment.unknown",
            merchant_id="merchant_finsight_demo",
            occurred_at=datetime.now(timezone.utc),
            entity_id="pay_demo_0001",
        )


def test_financial_stream_event_includes_required_fields() -> None:
    event = FinancialStreamEvent(
        event_id=str(uuid4()),
        event_sequence=42,
        sequence_number=17,
        event_type="settlement.completed",
        merchant_id="merchant_finsight_demo",
        entity_id="settle_demo_0001",
        occurred_at=datetime.now(timezone.utc),
        simulation_run_id=None,
        schema_version="1.0",
        payload={"amount_paise": 99000, "currency": "INR"},
    )
    assert event.event_sequence == 42
    assert event.sequence_number == 17
    assert event.schema_version == "1.0"
    assert event.data_mode == "synthetic"
    assert event.payload == {"amount_paise": 99000, "currency": "INR"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"event_id": ""},
        {"event_sequence": 0},
        {"sequence_number": 0},
        {"event_type": "payment.unknown"},
        {"merchant_id": ""},
        {"entity_id": ""},
        {"payload": ["not-a-dict"]},
        {"data_mode": "live"},
    ],
)
def test_financial_stream_event_rejects_malformed_fields(overrides: dict[str, object]) -> None:
    values: dict[str, object] = {
        "event_id": str(uuid4()),
        "event_sequence": 1,
        "sequence_number": 1,
        "event_type": "payment.captured",
        "merchant_id": "merchant_finsight_demo",
        "entity_id": "pay_demo_0001",
        "occurred_at": datetime.now(timezone.utc),
        "schema_version": "1.0",
        "payload": {"amount_paise": 100},
    }
    values.update(overrides)
    with pytest.raises(ValidationError):
        FinancialStreamEvent(**values)
