from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "simulation.started",
    "simulation.paused",
    "simulation.resumed",
    "simulation.stopped",
    "simulation.speed_changed",
    "payment.created",
    "payment.authorized",
    "payment.captured",
    "payment.failed",
    "payment.pending",
    "refund.created",
    "refund.pending",
    "refund.processed",
    "refund.failed",
    "refund.reservation_released",
    "refund.settlement_deducted",
    "refund.invoice_adjusted",
    "settlement.created",
    "settlement.processing",
    "settlement.pending",
    "settlement.completed",
    "settlement.failed",
    "invoice.created",
    "invoice.updated",
    "invoice.issued",
    "invoice.cancelled",
    "invoice.paid",
    "invoice.overdue",
    "invoice.payment_allocated",
    "invoice.reminder_created",
    "invoice.credit_adjusted",
    "adjustment.created",
    "alert.created",
    "alert.updated",
    "alert.acknowledged",
    "alert.resolved",
    "alert.dismissed",
    "alert.reopened",
    "alert.note_added",
    "anomaly.generated",
    "anomaly.detected",
    "rule.updated",
    "detection.completed",
    "notification.updated",
    "report.queued",
    "report.processing",
    "report.completed",
    "report.failed",
    "report.cancelled",
    "report.scheduled",
    "settings.updated",
    "merchant.updated",
    "notification.preferences_updated",
    "simulation.config_updated",
    "ai.request.completed",
    "ai.request.failed",
    "ai.usage.updated",
    "ai.configuration.updated",
    "ai.document.candidate.created",
    "knowledge.source.created",
    "knowledge.source.updated",
    "knowledge.source.indexed",
    "knowledge.source.excluded",
    "knowledge.embedding.completed",
    "knowledge.job.started",
    "knowledge.job.completed",
    "knowledge.job.failed",
    "rag.answer.generated",
    "rag.evaluation.completed",
    "simulation.scenario_started",
    "simulation.scenario_completed",
    "simulation.scenario_failed",
    "model.status_updated",
    "reconciliation.started",
    "reconciliation.completed",
    "reconciliation.failed",
    "reconciliation.result_evaluated",
    "reconciliation.discrepancy_detected",
    "reconciliation.review_updated",
    "reconciliation.note_added",
    "reconciliation.snapshot_created",
    "reconciliation.export_generated",
    "document.duplicate_upload",
    "document.uploaded",
    "document.sample_generated",
    "document.samples.generated",
    "document.processing.started",
    "document.processing.completed",
    "document.processing.failed",
    "document.reviewed",
    "assistant.conversation.created",
    "assistant.conversation.updated",
    "assistant.conversation.deleted",
    "assistant.message.completed",
    "assistant.message.failed",
    "assistant.message.cancelled",
    "guard.validation.completed",
    "guard.evidence.conflict.detected",
    "guard.evaluation.completed",
    "guard.policy.updated",
]

DataMode = Literal["synthetic"]
EventResyncReason = Literal[
    "invalid_cursor",
    "cursor_expired",
    "replay_limit",
    "slow_client",
    "connection_limit",
    "setup_timeout",
    "setup_failed",
    "database_unavailable",
]


class FinancialEventPayload(BaseModel):
    event_id: str = Field(min_length=1)
    event_type: EventType
    merchant_id: str = Field(min_length=1)
    occurred_at: datetime
    entity_id: str = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)


class FinancialStreamEvent(BaseModel):
    event_id: str = Field(min_length=1)
    event_sequence: int = Field(ge=1)
    sequence_number: int = Field(ge=1)
    event_type: EventType
    merchant_id: str = Field(min_length=1)
    entity_id: str = Field(min_length=1)
    occurred_at: datetime
    simulation_run_id: str | None = None
    schema_version: str = "1.0"
    payload: dict[str, Any] = Field(default_factory=dict)
    data_mode: DataMode = "synthetic"


class StreamEvent(BaseModel):
    event: str
    data: FinancialEventPayload


class EventConnectedMessage(BaseModel):
    type: Literal["connected"] = "connected"
    merchant_id: str
    replay_cursor: int = Field(ge=0)
    server_time: datetime
    retry_ms: int = Field(gt=0)
    data_mode: DataMode = "synthetic"


class EventHeartbeatMessage(BaseModel):
    type: Literal["heartbeat"] = "heartbeat"
    server_time: datetime
    last_event_sequence: int = Field(ge=0)
    active_connections: int = Field(ge=0)


class EventResyncMessage(BaseModel):
    type: Literal["resync"] = "resync"
    reason: EventResyncReason
    cursor: int = Field(ge=0)
    server_cursor: int = Field(ge=0)
    server_time: datetime
    refetch: Literal[True] = True


class EventLatencySample(BaseModel):
    count: int = Field(ge=0)
    min: float | None = None
    max: float | None = None
    avg: float | None = None
    p50: float | None = None
    p95: float | None = None
    last: float | None = None


class EventStreamStatus(BaseModel):
    enabled: bool
    transport: Literal["sse"] = "sse"
    merchant_id: str
    last_published_sequence: int = Field(ge=0)
    last_published_at: datetime | None = None
    active_connections: int = Field(ge=0)
    max_connections: int = Field(ge=1)
    simulation_status: str
    data_mode: DataMode = "synthetic"


class EventStreamMetrics(BaseModel):
    events_published_total: int = Field(ge=0)
    events_delivered_total: int = Field(ge=0)
    events_pending_total: int = Field(ge=0)
    replay_requests_total: int = Field(ge=0)
    replayed_events_total: int = Field(ge=0)
    connections_active: int = Field(ge=0)
    connections_total: int = Field(ge=0)
    connections_rejected_total: int = Field(ge=0)
    connections_dropped_total: int = Field(ge=0)
    connection_setup_seconds: EventLatencySample
    publish_latency_seconds: EventLatencySample
    heartbeat_latency_seconds: EventLatencySample
    last_heartbeat_at: datetime | None = None
    last_published_at: datetime | None = None
    last_publish_latency_seconds: float | None = None
    last_heartbeat_latency_seconds: float | None = None
    published_by_type: dict[str, int] = Field(default_factory=dict)
    db_pool: dict[str, int] = Field(default_factory=dict)
    data_mode: DataMode = "synthetic"


class RecentEventsResponse(BaseModel):
    items: list[FinancialStreamEvent]
    next_cursor: int | None = None
    total: int = Field(ge=0)
    has_more: bool = False
