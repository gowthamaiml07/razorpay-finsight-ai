from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.alert_rules import (
    CATEGORIES,
    DETECTION_METHODS,
    EVALUATION_WINDOWS,
    OPERATORS,
    SEVERITIES,
    SYNTHETIC_NOTICE,
)

AlertStatusValue = Literal[
    "open",
    "monitoring",
    "acknowledged",
    "under_review",
    "resolved",
    "dismissed",
    "snoozed",
]
AlertSeverityValue = Literal["critical", "high", "medium", "low", "info"]
DetectionKind = Literal["rule", "statistical", "ml"]


class SyntheticNoticeOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class AlertOut(SyntheticNoticeOut):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    alert_type: str
    severity: str
    title: str
    description: str
    entity_type: str
    entity_id: str
    alert_status: AlertStatusValue
    category: str
    detection_method: str
    fingerprint: str | None = None
    rule_id: str | None = None
    rule_version: str | None = None
    anomaly_id: str | None = None
    severity_level: AlertSeverityValue
    observed_value_paise: int | None = None
    expected_value_paise: int | None = None
    deviation_bps: int | None = None
    threshold_value: int | None = None
    threshold_bps: int | None = None
    last_occurred_at: datetime | None = None
    occurrence_count: int
    snooze_until: datetime | None = None
    read_at: datetime | None = None
    resolved_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AlertPageOut(BaseModel):
    items: list[AlertOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AlertSummaryOut(SyntheticNoticeOut):
    total_alerts: int
    open_alerts: int
    acknowledged_alerts: int
    under_review_alerts: int
    resolved_alerts: int
    dismissed_alerts: int
    snoozed_alerts: int
    critical_alerts: int
    unread_notifications: int
    by_category: dict[str, int]
    by_severity: dict[str, int]
    by_detection_method: dict[str, int]
    rule_version: str
    model_version: str
    last_detection: dict[str, Any] | None = None
    generated_at: datetime


class AlertTrendOut(SyntheticNoticeOut):
    granularity: Literal["day", "week", "month"]
    points: list[dict[str, Any]]
    timezone: str = "Asia/Kolkata"


class CategoryCountOut(BaseModel):
    category: str
    count: int


class SeverityCountOut(BaseModel):
    severity: str
    count: int


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    rule_key: str
    name: str
    description: str
    category: str
    metric: str
    operator: str
    threshold_value: int
    threshold_bps: int | None = None
    evaluation_window: str
    min_sample_size: int
    severity: str
    cooldown_minutes: int
    enabled: bool
    rule_version: str
    config: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    last_evaluated_at: datetime | None = None
    last_triggered_at: datetime | None = None


class AlertRulePatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=2, max_length=1000)
    category: str | None = Field(default=None, max_length=40)
    metric: str | None = Field(default=None, max_length=80)
    operator: str | None = Field(default=None, max_length=8)
    threshold_value: int | None = Field(default=None, ge=0, le=100_000_000_000)
    threshold_bps: int | None = Field(default=None, ge=0, le=10_000)
    evaluation_window: str | None = Field(default=None, max_length=16)
    min_sample_size: int | None = Field(default=None, ge=1, le=10_000)
    severity: str | None = Field(default=None, max_length=16)
    cooldown_minutes: int | None = Field(default=None, ge=0, le=10_000)
    enabled: bool | None = None
    config: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_enums(self) -> "AlertRulePatchIn":
        checks = (
            ("category", self.category, CATEGORIES),
            ("operator", self.operator, OPERATORS),
            ("severity", self.severity, SEVERITIES),
            ("evaluation_window", self.evaluation_window, EVALUATION_WINDOWS),
        )
        for field, value, allowed in checks:
            if value is not None and value not in allowed:
                raise ValueError(f"Unsupported {field}.")
        return self


class RulePreviewOut(SyntheticNoticeOut):
    rule_id: str
    rule_key: str
    rule_version: str
    observations_evaluated: int
    matches: list[dict[str, Any]]


class RuleVersionOut(BaseModel):
    id: str
    rule_id: str
    version: int
    config: dict[str, Any]
    actor: str
    created_at: datetime


class DetectionExecutionOut(SyntheticNoticeOut):
    id: str
    merchant_id: str
    trigger_type: str
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    records_evaluated: int
    alerts_created: int
    alerts_updated: int
    errors: int
    model_version: str | None = None
    rule_versions: dict[str, str] = Field(default_factory=dict)
    details: dict[str, Any] = Field(default_factory=dict)


class DetectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trigger_type: Literal["manual", "scheduled", "event", "test"] = "manual"
    rule_keys: list[str] = Field(default_factory=list, max_length=32)
    include_ml: bool = True
    limit_records: int = Field(default=5000, ge=1, le=5000)

    @field_validator("rule_keys")
    @classmethod
    def normalize_rule_keys(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value and value.strip()][:32]


class TrainIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit_records: int = Field(default=5000, ge=1, le=5000)


class LifecycleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=2000)
    actor: str = Field(default="system", min_length=1, max_length=80)


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(min_length=1, max_length=2000)
    actor: str = Field(default="system", min_length=1, max_length=80)


class EvidenceOut(BaseModel):
    id: str
    alert_id: str
    evidence_id: str
    record_type: str
    entity_reference: str
    recorded_field: str
    observed_value: str | None = None
    baseline_value: str | None = None
    evaluation_period: str | None = None
    detection_method: str
    rule_or_model_version: str
    source_resource: str
    occurred_at: datetime | None = None
    created_at: datetime


class TimelineOut(BaseModel):
    id: str
    alert_id: str
    previous_status: str
    new_status: str
    note: str | None = None
    actor: str
    supporting_evidence: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AssistantContextOut(SyntheticNoticeOut):
    alert_id: str
    category: str
    severity: str
    alert_status: str
    suggested_questions: list[str]
    context: dict[str, Any]
    ai_status: str = "development_not_configured"


class NotificationOut(SyntheticNoticeOut):
    id: str
    alert_id: str
    title: str
    severity: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    group_key: str | None = None
    group_count: int | None = None
    grouped_alert_ids: list[str] | None = None


class NotificationReadOut(SyntheticNoticeOut):
    alert_id: str
    is_read: bool
    read_at: datetime | None = None


class NotificationReadAllOut(SyntheticNoticeOut):
    updated: int
    is_read: bool
    read_at: datetime


class AnomalyOut(BaseModel):
    id: str
    merchant_id: str
    detection_kind: DetectionKind
    category: str
    entity_type: str
    entity_id: str
    anomaly_score: float | None = None
    threshold: float | None = None
    severity: AlertSeverityValue
    model_version: str | None = None
    rule_version: str | None = None
    observed_value_paise: int | None = None
    baseline_value_paise: int | None = None
    deviation_bps: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime
    created_at: datetime


class AnomalyPageOut(BaseModel):
    items: list[AnomalyOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AnomalySummaryOut(SyntheticNoticeOut):
    total_detections: int
    by_kind: dict[str, int]
    by_severity: dict[str, int]
    by_category: dict[str, int]
    mean_anomaly_score: float | None = None
    model_version: str
    rule_version: str


class ModelStatusOut(SyntheticNoticeOut):
    trained: bool
    artifact_exists: bool
    model_version: str
    algorithm: str
    execution_backend: str
    feature_count: int
    training_samples: int
    evaluation_samples: int
    threshold: float
    last_trained_at: str | None = None
    database_metadata_id: str | None = None


class ModelMetricsOut(SyntheticNoticeOut):
    model_version: str
    algorithm: str
    metrics: dict[str, Any]
    score_distribution: dict[str, float]
    training_duration_ms: int
    inference_latency_ms: float
    threshold: float


class TrainingQueuedOut(SyntheticNoticeOut):
    status: Literal["queued"]
    model_version: str
    limit_records: int


class DeleteOut(BaseModel):
    status: str
    alert_id: str
