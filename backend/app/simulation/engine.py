from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

from app.schemas.events import EventType, FinancialEventPayload


class SimulationStatus(BaseModel):
    status: Literal["stopped", "running", "paused"]
    speed: Literal[1, 2, 5]
    interval_ms: int = Field(gt=0)
    supported_event_types: tuple[EventType, ...]


class SimulationConfig(BaseModel):
    status: Literal["stopped", "running", "paused"] = "stopped"
    speed: Literal[1, 2, 5] = 1
    interval_ms: int = Field(default=1000, gt=0)
    merchant_id: str = Field(min_length=1)
    event_types: tuple[EventType, ...] = (
        "payment.captured",
        "payment.pending",
        "payment.failed",
        "refund.created",
        "settlement.created",
        "adjustment.created",
        "anomaly.detected",
    )

    @model_validator(mode="after")
    def validate_interval(self) -> "SimulationConfig":
        if self.interval_ms < 100:
            raise ValueError("interval_ms must be at least 100")
        return self


class SimulationEngine:
    def __init__(self, config: SimulationConfig) -> None:
        self.config = config

    def start(self) -> SimulationStatus:
        self.config.status = "running"
        return self.status()

    def pause(self) -> SimulationStatus:
        if self.config.status == "running":
            self.config.status = "paused"
        return self.status()

    def resume(self) -> SimulationStatus:
        if self.config.status == "paused":
            self.config.status = "running"
        return self.status()

    def update_config(self, speed: Literal[1, 2, 5] | None = None, interval_ms: int | None = None) -> SimulationStatus:
        if speed is not None:
            self.config.speed = speed
        if interval_ms is not None:
            self.config.interval_ms = SimulationConfig(
                merchant_id=self.config.merchant_id,
                interval_ms=interval_ms,
            ).interval_ms
        return self.status()

    def next_occurrence(self, now: datetime | None = None) -> datetime:
        current = now or datetime.now(timezone.utc)
        return current + timedelta(milliseconds=self.config.interval_ms // self.config.speed)

    def build_event(self, event_type: EventType, entity_id: str) -> FinancialEventPayload:
        return FinancialEventPayload(
            event_id=str(uuid4()),
            event_type=event_type,
            merchant_id=self.config.merchant_id,
            occurred_at=datetime.now(timezone.utc),
            entity_id=entity_id,
            payload={"simulation": True, "speed": self.config.speed},
        )

    def status(self) -> SimulationStatus:
        return SimulationStatus(
            status=self.config.status,
            speed=self.config.speed,
            interval_ms=self.config.interval_ms,
            supported_event_types=self.config.event_types,
        )
