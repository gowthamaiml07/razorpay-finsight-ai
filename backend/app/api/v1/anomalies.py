from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query

from app.api.v1.deps import DbSession
from app.schemas.alerts import (
    AnomalyPageOut,
    AnomalySummaryOut,
    DetectionExecutionOut,
    DetectionIn,
    ModelMetricsOut,
    ModelStatusOut,
    TrainIn,
)
from app.services import alert_ml
from app.services import alerts as alerts_service
from app.services.alert_rules import SYNTHETIC_NOTICE

router = APIRouter(prefix="/anomalies", tags=["anomalies"])


@router.post(
    "/detect",
    response_model=DetectionExecutionOut,
    operation_id="anomalies_detect",
    description=SYNTHETIC_NOTICE,
)
def detect(db: DbSession, payload: DetectionIn) -> DetectionExecutionOut:
    return DetectionExecutionOut(
        **alerts_service.detect(
            db,
            trigger_type=payload.trigger_type,
            rule_keys=None if not payload.rule_keys else payload.rule_keys,
            include_ml=payload.include_ml,
            limit_records=payload.limit_records,
        )
    )


@router.get(
    "",
    response_model=AnomalyPageOut,
    operation_id="anomalies_list",
    description=SYNTHETIC_NOTICE,
)
def list_anomalies(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    detection_kind: str | None = Query(default=None, max_length=16),
    category: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=16),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    sort_by: str = Query(default="occurred_at", max_length=40),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> AnomalyPageOut:
    return AnomalyPageOut(
        **alerts_service.list_anomalies(
            db,
            page=page,
            page_size=page_size,
            detection_kind=detection_kind,
            category=category,
            severity=severity,
            start_date=start_date,
            end_date=end_date,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    )


@router.get(
    "/summary",
    response_model=AnomalySummaryOut,
    operation_id="anomalies_summary",
    description=SYNTHETIC_NOTICE,
)
def summary(db: DbSession) -> AnomalySummaryOut:
    return AnomalySummaryOut(**alerts_service.anomaly_summary(db))


@router.get(
    "/model/status",
    response_model=ModelStatusOut,
    operation_id="anomalies_model_status",
    description=SYNTHETIC_NOTICE,
)
def model_status(db: DbSession) -> ModelStatusOut:
    return ModelStatusOut(**alert_ml.model_status(db))


@router.get(
    "/model/metrics",
    response_model=ModelMetricsOut,
    operation_id="anomalies_model_metrics",
    description=SYNTHETIC_NOTICE,
)
def model_metrics() -> ModelMetricsOut:
    return ModelMetricsOut(**alert_ml.model_metrics())


@router.post(
    "/model/train",
    response_model=ModelStatusOut,
    operation_id="anomalies_model_train",
    description=SYNTHETIC_NOTICE,
)
def train_model(db: DbSession, payload: TrainIn) -> ModelStatusOut:
    metadata = alert_ml.train_model(db, limit=payload.limit_records)
    alerts_service.publish_event(
        "detection.completed",
        metadata["model_version"],
        {
            "model_version": metadata["model_version"],
            "algorithm": metadata["algorithm"],
            "training_completed": True,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
    )
    return ModelStatusOut(**alert_ml.model_status(db))
