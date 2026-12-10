from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import (
    PaymentMethod,
    SimulationOperationStatus,
    SimulationOperationType,
    SimulationRunStatus,
    SimulationStateStatus,
)
from app.schemas.settings import SYNTHETIC_NOTICE


class ORMModel(BaseModel):
    model_config = {"from_attributes": True}


class SimulationStatusOut(ORMModel):
    status: SimulationStateStatus
    speed: Literal[1, 2, 5]
    event_interval_ms: int
    total_events_generated: int
    last_event_at: datetime | None
    active_run_id: str | None
    worker_id: str | None
    queued_operations: int
    generated_transactions: int
    generated_operations: int
    failed_operations: int
    circuit_breaker_state: Literal["closed", "open", "half_open"]
    last_error_message: str | None
    started_at: datetime | None
    paused_at: datetime | None
    stopped_at: datetime | None
    interval_ms: int | None = None
    supported_event_types: tuple[str, ...] = ()
    phase_label: str = "Phase 04 simulation engine"
    failure_count: int = 0
    recovery_status: Literal["healthy", "recovering", "cooldown"] = "healthy"
    last_successful_operation_at: datetime | None = None
    generated_refunds: int = 0
    generated_settlements: int = 0
    generated_invoices: int = 0
    generated_alerts: int = 0
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class SimulationStartIn(BaseModel):
    speed: Literal[1, 2, 5] | None = None
    max_transactions: int | None = Field(default=None, ge=1, le=100000)


class SimulationConfigIn(BaseModel):
    speed: Literal[1, 2, 5]


class SimulationAnomalyTriggerIn(BaseModel):
    scenario: Literal["settlement_discrepancy", "refund_spike", "fee_variance"] = "settlement_discrepancy"


class SimulationAnomalyTriggerOut(BaseModel):
    scheduled: bool
    operation_id: str | None
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class DatabasePoolOut(BaseModel):
    size: int
    checked_in: int
    checked_out: int
    overflow: int


class SimulationMetricsOut(BaseModel):
    status: SimulationStateStatus
    speed: Literal[1, 2, 5]
    uptime_seconds: int
    total_events_generated: int
    generated_transactions: int
    generated_operations: int
    failed_operations: int
    queued_operations: int
    operations_per_minute: float
    events_per_minute: float
    active_runs: int
    last_event_at: datetime | None
    db_pool: DatabasePoolOut
    circuit_breaker_state: Literal["closed", "open", "half_open"]
    max_transactions: int
    failure_count: int = 0
    recovery_status: Literal["healthy", "recovering", "cooldown"] = "healthy"
    last_successful_operation_at: datetime | None = None
    generated_refunds: int = 0
    generated_settlements: int = 0
    generated_invoices: int = 0
    generated_alerts: int = 0
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class SimulationEventOut(ORMModel):
    event_id: str
    event_type: str
    merchant_id: str
    occurred_at: datetime
    entity_id: str
    sequence_number: int
    schema_version: str
    simulation_run_id: str | None
    payload: dict[str, Any]


class SimulationEventsOut(BaseModel):
    items: list[SimulationEventOut]
    next_cursor: str | None
    total: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class SimulationRunOut(ORMModel):
    id: str
    status: SimulationStateStatus
    speed_multiplier: int
    started_at: datetime
    paused_at: datetime | None
    resumed_at: datetime | None
    stopped_at: datetime | None
    generated_transactions: int
    generated_operations: int
    generated_events: int
    failed_operations: int
    max_transactions: int
    stop_reason: str | None
    last_error_message: str | None


class SimulationRunsOut(BaseModel):
    items: list[SimulationRunOut]
    total: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class SimulationOperationOut(ORMModel):
    id: str
    operation_type: SimulationOperationType
    status: SimulationOperationStatus
    due_at: datetime
    attempts: int
    run_id: str
    last_error: str | None
    created_at: datetime


class SimulationOperationsOut(BaseModel):
    items: list[SimulationOperationOut]
    total: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PaymentMethodTargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: PaymentMethod
    target_bps: int = Field(ge=0, le=10000)


class SimulationConfigPatchIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    speed: Literal[1, 2, 5] | None = None
    min_amount_paise: int | None = Field(default=None, ge=100, le=10_000_000)
    max_amount_paise: int | None = Field(default=None, ge=100, le=10_000_000)
    payment_success_bps: int | None = Field(default=None, ge=0, le=10000)
    payment_failure_bps: int | None = Field(default=None, ge=0, le=10000)
    payment_pending_bps: int | None = Field(default=None, ge=0, le=10000)
    payment_methods: list[PaymentMethodTargetIn] | None = None
    settlement_batch_size: int | None = Field(default=None, ge=1, le=20)
    settlement_delay_seconds: int | None = Field(default=None, ge=0, le=60)
    settlement_discrepancy_bps: int | None = Field(default=None, ge=0, le=5000)
    refund_probability_bps: int | None = Field(default=None, ge=0, le=10000)
    full_refund_bps: int | None = Field(default=None, ge=0, le=10000)
    partial_refund_min_bps: int | None = Field(default=None, ge=0, le=10000)
    partial_refund_max_bps: int | None = Field(default=None, ge=0, le=10000)
    refund_failure_bps: int | None = Field(default=None, ge=0, le=10000)
    invoice_probability_bps: int | None = Field(default=None, ge=0, le=10000)
    invoice_due_days: int | None = Field(default=None, ge=1, le=90)
    invoice_paid_bps: int | None = Field(default=None, ge=0, le=10000)
    invoice_overdue_bps: int | None = Field(default=None, ge=0, le=10000)
    tax_rates_bps: list[int] | None = Field(default=None, min_length=1, max_length=8)
    max_queued_operations: int | None = Field(default=None, ge=20, le=2000)

    @field_validator("tax_rates_bps")
    @classmethod
    def _validate_tax_rates(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if any(rate < 0 or rate > 5000 for rate in value):
            raise ValueError("tax rates must be between 0 and 5000 bps")
        return value


class CircuitBreakerResetIn(StrictInput):
    confirm: Literal[True]


class SimulationSessionOut(ORMModel):
    id: str
    status: SimulationRunStatus
    speed_multiplier: int
    started_at: datetime
    stopped_at: datetime | None
    generated_transactions: int
    generated_operations: int
    generated_events: int
    failed_operations: int
    generated_refunds: int = 0
    generated_settlements: int = 0
    generated_invoices: int = 0
    generated_alerts: int = 0
    phase15_metrics_tracked: bool = False
    legacy_metrics: bool = True
    stop_reason: str | None = None
    last_error_message: str | None = None
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class SimulationSessionsOut(BaseModel):
    items: list[SimulationSessionOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class ScenarioRunIn(StrictInput):
    scenario_type: Literal[
        "normal_business",
        "high_volume",
        "payment_failure_spike",
        "increased_refunds",
        "settlement_delay",
        "settlement_discrepancy",
        "overdue_invoices",
        "unusual_amounts",
        "fee_variance",
        "tax_data_quality_review",
        "mixed_anomalies",
    ]
    duration_seconds: int | None = Field(default=None, ge=10, le=300)
    max_operations: int | None = Field(default=None, ge=1, le=1000)
    speed: Literal[1, 2, 5] | None = None
    confirm: bool = False
    expected_version: int | None = Field(default=None, ge=1)

