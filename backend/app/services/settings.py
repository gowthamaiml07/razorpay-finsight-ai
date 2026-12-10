from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from fastapi import BackgroundTasks
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import PROJECT_ROOT, settings
from app.core.errors import APIError
from app.core.version import APP_VERSION
from app.db.session import SessionLocal, engine
from app.models import (
    Alert,
    AlertModelMetadata,
    AlertRule,
    AnomalyDetection,
    ConfigurationAuditEvent,
    FinancialEvent,
    GeneratedReport,
    Invoice,
    Merchant,
    MerchantSetting,
    Refund,
    ReportConfiguration,
    ReportSchedule,
    TaxAdjustment,
    TaxRecord,
    Transaction,
    Settlement,
)
from app.models.common import new_id
from app.schemas.settings import (
    ANOMALY_DEFAULTS,
    APPEARANCE_DEFAULTS,
    FINANCIAL_DEFAULTS,
    GENERAL_DEFAULTS,
    NOTIFICATION_DEFAULTS,
    REPORT_DEFAULTS,
    SYNTHETIC_NOTICE,
    changed_fields,
    merge_preferences,
)
from app.services import alert_ml, alert_rules
from app.services.events import event_dispatcher, event_metrics, event_repository
from app.services.financial import EventService, MerchantService, not_found, utcnow
from app.services.simulation import simulation_manager

CACHE_TTL_SECONDS = 30.0
_secret_lock = threading.Lock()
_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_training_lock = threading.Lock()
_training_in_progress = False

PREFERENCE_FIELDS = {
    "general": "general_preferences",
    "appearance": "appearance_preferences",
    "financial": "financial_preferences",
    "notifications": "notification_preferences",
    "reports": "report_preferences",
    "anomaly-detection": "anomaly_preferences",
}
DEFAULTS_BY_CATEGORY = {
    "general": GENERAL_DEFAULTS,
    "appearance": APPEARANCE_DEFAULTS,
    "financial": FINANCIAL_DEFAULTS,
    "notifications": NOTIFICATION_DEFAULTS,
    "reports": REPORT_DEFAULTS,
    "anomaly-detection": ANOMALY_DEFAULTS,
}
IMMUTABLE_MERCHANT_FIELDS = {"id", "slug", "merchant_code"}
SAFE_VALUE_KEYS = ("key", "password", "secret", "token", "credential")


def _safe_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _safe_value(item)
            for key, item in value.items()
            if not any(token in str(key).lower() for token in SAFE_VALUE_KEYS)
        }
    if isinstance(value, list):
        return [_safe_value(item) for item in value]
    if isinstance(value, str):
        return value[:1000]
    return value


def record_audit_events(
    db: Session,
    *,
    category: str,
    before: dict[str, Any],
    after: dict[str, Any],
    version: int,
    source: str = "settings_api",
    actor: str = "local_demo",
) -> int:
    changes = changed_fields(before, after)
    for field, previous_value, new_value in changes:
        db.add(
            ConfigurationAuditEvent(
                id=new_id(),
                merchant_id=tenant_context.get_merchant_id(),
                category=category[:40],
                field=field[:120],
                previous_value=_safe_value(previous_value),
                new_value=_safe_value(new_value),
                actor=actor[:80],
                source=source[:80],
                configuration_version=int(version),
            )
        )
    return len(changes)


def _cached(key: str, producer: Any) -> dict[str, Any]:
    now = time.monotonic()
    with _secret_lock:
        entry = _cache.get(key)
        if entry is not None and entry[0] > now:
            return json.loads(json.dumps(entry[1]))
    payload = producer()
    with _secret_lock:
        _cache[key] = (now + CACHE_TTL_SECONDS, json.loads(json.dumps(payload, default=str)))
    return payload


def clear_settings_cache() -> None:
    with _secret_lock:
        _cache.clear()


def _pool_usage() -> dict[str, int]:
    pool = getattr(engine, "pool", None)
    if pool is None or not hasattr(pool, "size"):
        return {"size": 0, "checked_in": 0, "checked_out": 0, "overflow": 0}
    return {
        "size": int(pool.size()),
        "checked_in": int(pool.checkedin()) if hasattr(pool, "checkedin") else 0,
        "checked_out": int(pool.checkedout()) if hasattr(pool, "checkedout") else 0,
        "overflow": int(pool.overflow()) if hasattr(pool, "overflow") else 0,
    }


def _db_probe(db: Session) -> tuple[str, float]:
    started = time.perf_counter()
    try:
        db.execute(sa.text("SELECT 1"))
        return "healthy", round((time.perf_counter() - started) * 1000, 3)
    except Exception:
        db.rollback()
        return "disconnected", round((time.perf_counter() - started) * 1000, 3)


def _sse_state(db: Session) -> tuple[str, dict[str, Any]]:
    task = getattr(event_dispatcher, "_task", None)
    running = task is not None and not task.done()
    publication = event_repository.get_publication_stats(db, tenant_context.get_merchant_id())
    snapshot = event_metrics.snapshot()
    status = "stopped"
    if settings.sse_enabled:
        status = "healthy" if running else "degraded"
    return status, {**publication, "events_published_total": snapshot["events_published_total"]}


def _report_queue(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(GeneratedReport.id)).where(
                GeneratedReport.merchant_id == tenant_context.get_merchant_id(),
                GeneratedReport.report_status.in_(("queued", "processing", "generating")),
            )
        )
        or 0
    )


def _count(db: Session, model: Any) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


class SettingsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _setting(self) -> MerchantSetting:
        return MerchantService(self.db).get_settings()

    def _merchant(self) -> Merchant:
        return MerchantService(self.db).current()

    def _aux_counts(self) -> dict[str, int]:
        owner = tenant_context.get_merchant_id()
        return {
            "saved_configuration_count": int(
                self.db.scalar(
                    select(func.count(ReportConfiguration.id)).where(
                        ReportConfiguration.merchant_id == owner
                    )
                )
                or 0
            ),
            "scheduled_report_count": int(
                self.db.scalar(
                    select(func.count(ReportSchedule.id)).where(ReportSchedule.merchant_id == owner)
                )
                or 0
            ),
            "active_rules_count": int(
                self.db.scalar(
                    select(func.count(AlertRule.id)).where(
                        AlertRule.merchant_id == owner,
                        AlertRule.enabled.is_(True),
                    )
                )
                or 0
            ),
        }

    def _category_payload(self, category: str, setting: MerchantSetting | None = None) -> dict[str, Any]:
        setting = setting or self._setting()
        counts = self._aux_counts()
        if category == "merchant":
            merchant = self._merchant()
            payload: dict[str, Any] = {
                "id": merchant.id,
                "name": merchant.name,
                "slug": merchant.slug,
                "merchant_code": merchant.merchant_code,
                "business_name": merchant.business_name,
                "business_category": merchant.business_category,
                "email": merchant.email,
                "currency": merchant.currency,
                "timezone": merchant.timezone,
                "status": getattr(merchant.status, "value", str(merchant.status)),
            }
        elif category == "general":
            payload = merge_preferences(GENERAL_DEFAULTS, setting.general_preferences)
        elif category == "appearance":
            payload = merge_preferences(APPEARANCE_DEFAULTS, setting.appearance_preferences)
        elif category == "financial":
            payload = merge_preferences(FINANCIAL_DEFAULTS, setting.financial_preferences)
            payload["currency"] = setting.currency
            payload["timezone"] = setting.timezone
        elif category == "notifications":
            payload = merge_preferences(NOTIFICATION_DEFAULTS, setting.notification_preferences)
        elif category == "reports":
            payload = merge_preferences(REPORT_DEFAULTS, setting.report_preferences)
            payload.update(
                {
                    "saved_configuration_count": counts["saved_configuration_count"],
                    "scheduled_report_count": counts["scheduled_report_count"],
                }
            )
        elif category == "anomaly-detection":
            payload = merge_preferences(ANOMALY_DEFAULTS, setting.anomaly_preferences)
            payload["active_rules_count"] = counts["active_rules_count"]
        else:
            raise not_found("Settings category", category)
        payload["configuration_version"] = int(setting.configuration_version)
        payload["last_configured_by"] = setting.last_configured_by
        payload["last_configured_at"] = setting.last_configured_at
        payload["data_mode"] = "synthetic"
        payload["synthetic_data_notice"] = SYNTHETIC_NOTICE
        return payload

    def aggregate(self) -> dict[str, Any]:
        setting = self._setting()
        payload: dict[str, Any] = {
            "merchant": self._category_payload("merchant", setting),
        }
        for category in (
            "general",
            "appearance",
            "financial",
            "notifications",
            "reports",
            "anomaly-detection",
        ):
            payload[category.replace("-", "_")] = self._category_payload(category, setting)
        payload["configuration_version"] = int(setting.configuration_version)
        payload["last_configured_by"] = setting.last_configured_by
        payload["last_configured_at"] = setting.last_configured_at
        payload["data_mode"] = "synthetic"
        payload["synthetic_data_notice"] = SYNTHETIC_NOTICE
        payload["timezone"] = setting.timezone
        payload["currency"] = setting.currency
        payload["notification_preferences"] = merge_preferences(
            NOTIFICATION_DEFAULTS, setting.notification_preferences
        )
        payload["simulation_preferences"] = setting.simulation_preferences or {}
        return payload

    def category(self, name: str) -> dict[str, Any]:
        return self._category_payload(name)

    def _check_version(self, setting: MerchantSetting, expected_version: int | None) -> None:
        if expected_version is None:
            return
        if int(setting.configuration_version) != int(expected_version):
            raise APIError(
                409,
                "configuration_version_conflict",
                "The configuration changed since it was loaded.",
                {
                    "expected_version": int(expected_version),
                    "current_version": int(setting.configuration_version),
                },
            )

    def patch(self, name: str, raw: dict[str, Any]) -> dict[str, Any]:
        setting = self._setting()
        self._check_version(setting, raw.get("expected_version"))
        patch = {key: value for key, value in raw.items() if key != "expected_version"}
        if name == "merchant":
            if IMMUTABLE_MERCHANT_FIELDS.intersection(patch):
                raise APIError(422, "validation_error", "immutable merchant fields cannot be changed")
            before = self._category_payload("merchant", setting)
            merchant = self._merchant()
            merchant_fields = {"name", "business_name", "business_category", "email", "currency", "timezone"}
            for key, value in patch.items():
                if key in merchant_fields:
                    setattr(merchant, key, value)
                if key in {"currency", "timezone"}:
                    setattr(setting, key, value)
            self.db.flush()
            after = self._category_payload("merchant", setting)
        else:
            before = self._category_payload(name, setting)
            field = PREFERENCE_FIELDS[name]
            stored = getattr(setting, field) or {}
            defaults = DEFAULTS_BY_CATEGORY[name]
            merged = merge_preferences(defaults, stored, patch)
            setattr(setting, field, merged)
            if name == "financial":
                if "currency" in patch:
                    setting.currency = str(patch["currency"])
                    self._merchant().currency = setting.currency
                if "timezone" in patch:
                    setting.timezone = str(patch["timezone"])
                    self._merchant().timezone = setting.timezone
            self.db.flush()
            after = self._category_payload(name, setting)

        change_keys = [key for key in patch if before.get(key) != after.get(key)]
        version = int(setting.configuration_version)
        moment = utcnow()
        if change_keys:
            version += 1
            setting.configuration_version = version
            setting.last_configured_by = "local_demo"
            setting.last_configured_at = moment
            record_audit_events(
                self.db,
                category=name,
                before={key: before.get(key) for key in patch},
                after={key: after.get(key) for key in patch},
                version=version,
            )
            event_type = (
                "notification.preferences_updated" if name == "notifications" else "settings.updated"
            )
            EventService().record(
                self.db,
                event_type,
                name,
                {
                    "category": name,
                    "changed_fields": sorted(change_keys),
                    "configuration_version": version,
                    "synthetic_data_notice": SYNTHETIC_NOTICE,
                },
            )
        self.db.commit()
        payload = after if change_keys else before
        payload["configuration_version"] = version
        payload["updated_at"] = moment if change_keys else setting.last_configured_at
        return payload

    def restore_defaults(self, categories: list[str], confirm: bool) -> dict[str, Any]:
        if not confirm:
            raise APIError(422, "validation_error", "confirm must be true")
        setting = self._setting()
        restored: list[str] = []
        before_all: dict[str, Any] = {}
        after_all: dict[str, Any] = {}
        for category in categories:
            if category not in PREFERENCE_FIELDS:
                raise APIError(422, "validation_error", "unsupported restore category")
            before = self._category_payload(category, setting)
            field = PREFERENCE_FIELDS[category]
            merged = merge_preferences(DEFAULTS_BY_CATEGORY[category], {})
            setattr(setting, field, merged)
            if category == "financial":
                setting.currency = "INR"
                setting.timezone = "Asia/Kolkata"
                self._merchant().currency = "INR"
                self._merchant().timezone = "Asia/Kolkata"
            self.db.flush()
            after = self._category_payload(category, setting)
            changed = changed_fields(before, after)
            if changed:
                restored.append(category)
                before_all.update({f"{category}.{key}": value for key, value, _ in changed})
                after_all.update({f"{category}.{key}": value for key, _, value in changed})
        version = int(setting.configuration_version)
        moment = utcnow()
        if restored:
            version += 1
            setting.configuration_version = version
            setting.last_configured_by = "local_demo"
            setting.last_configured_at = moment
            for category in restored:
                record_audit_events(
                    self.db,
                    category=category,
                    before={
                        key.split(".", 1)[1]: value
                        for key, value in before_all.items()
                        if key.startswith(f"{category}.")
                    },
                    after={
                        key.split(".", 1)[1]: value
                        for key, value in after_all.items()
                        if key.startswith(f"{category}.")
                    },
                    version=version,
                    source="restore_defaults",
                )
            EventService().record(
                self.db,
                "settings.updated",
                "restore_defaults",
                {
                    "categories": restored,
                    "configuration_version": version,
                    "synthetic_data_notice": SYNTHETIC_NOTICE,
                },
            )
        self.db.commit()
        return {
            "restored_categories": restored,
            "configuration_version": version,
            "updated_at": moment if restored else setting.last_configured_at,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def export(self, categories: list[str] | None = None) -> dict[str, Any]:
        from app.services.simulation_config import get_config

        selected = categories or list(PREFERENCE_FIELDS)
        invalid = [category for category in selected if category not in PREFERENCE_FIELDS]
        if invalid:
            raise APIError(422, "validation_error", "unsupported export category")
        payload: dict[str, Any] = {
            "exported_at": utcnow(),
            "data_mode": "synthetic",
            "synthetic_data_notice": SYNTHETIC_NOTICE,
            "merchant": self._category_payload("merchant"),
        }
        for category in selected:
            payload[category.replace("-", "_")] = self._category_payload(category)
        payload["simulation_config"] = {
            key: value
            for key, value in get_config(self.db).items()
            if key not in {"observed_payment_methods", "synthetic_data_notice"}
        }
        return _safe_value(payload)

    def activity(
        self,
        *,
        page: int,
        page_size: int,
        category: str | None,
        start_date: Any,
        end_date: Any,
    ) -> dict[str, Any]:
        filters = [ConfigurationAuditEvent.merchant_id == tenant_context.get_merchant_id()]
        if category:
            filters.append(ConfigurationAuditEvent.category == category)
        if start_date is not None:
            filters.append(ConfigurationAuditEvent.created_at >= start_date)
        if end_date is not None:
            filters.append(ConfigurationAuditEvent.created_at <= end_date)
        total = int(
            self.db.scalar(
                select(func.count(ConfigurationAuditEvent.id)).where(*filters)
            )
            or 0
        )
        rows = list(
            self.db.scalars(
                select(ConfigurationAuditEvent)
                .where(*filters)
                .order_by(
                    desc(ConfigurationAuditEvent.created_at),
                    desc(ConfigurationAuditEvent.id),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return {
            "items": [self._serialize_audit(row) for row in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
        }

    @staticmethod
    def _serialize_audit(row: ConfigurationAuditEvent) -> dict[str, Any]:
        return {
            "id": row.id,
            "merchant_id": row.merchant_id,
            "category": row.category,
            "field": row.field,
            "previous_value": _safe_value(row.previous_value),
            "new_value": _safe_value(row.new_value),
            "actor": row.actor,
            "source": row.source,
            "configuration_version": int(row.configuration_version),
            "created_at": row.created_at,
        }

    def activity_detail(self, change_id: str) -> dict[str, Any]:
        row = self.db.scalar(
            select(ConfigurationAuditEvent).where(
                ConfigurationAuditEvent.id == change_id,
                ConfigurationAuditEvent.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if row is None:
            raise not_found("Configuration change", change_id)
        return self._serialize_audit(row)

    def system_health(self) -> dict[str, Any]:
        db_status, db_latency = _db_probe(self.db)
        sse_status, sse_info = _sse_state(self.db)
        simulation = simulation_manager.status(self.db)
        simulation_status = {
            "stopped": "stopped",
            "error": "degraded",
            "starting": "initializing",
            "pausing": "healthy",
            "paused": "healthy",
            "stopping": "healthy",
            "running": "healthy",
        }.get(str(simulation["status"]), "degraded")
        report_queue = _report_queue(self.db)
        model = alert_ml.model_status(self.db)
        checks = {
            "fastapi": {"status": "healthy", "latency_ms": 0.0},
            "database": {"status": db_status, "latency_ms": db_latency},
            "sse": {
                "status": sse_status,
                "latency_ms": None,
                "enabled": settings.sse_enabled,
                "events_pending": int(sse_info.get("pending_publications", 0)),
            },
            "simulation": {
                "status": simulation_status,
                "latency_ms": None,
                "state": str(simulation["status"]),
            },
            "outbox": {
                "status": "degraded" if int(sse_info.get("pending_publications", 0)) > 0 else "healthy",
                "latency_ms": None,
                "pending_publications": int(sse_info.get("pending_publications", 0)),
            },
            "report_scheduler": {
                "status": "degraded" if report_queue else "healthy",
                "latency_ms": None,
                "queued_reports": report_queue,
            },
            "anomaly_model": {
                "status": "healthy" if model.get("trained") else "unavailable",
                "latency_ms": None,
                "model_version": model.get("model_version"),
            },
        }
        now = utcnow()
        return {
            "status": "degraded" if any(item["status"] == "degraded" for item in checks.values()) else (
                "disconnected" if db_status == "disconnected" else "healthy"
            ),
            "checks": checks,
            "liveness": True,
            "readiness": db_status == "healthy",
            "version": APP_VERSION,
            "last_checked_at": now,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def data_summary(self) -> dict[str, Any]:
        def produce() -> dict[str, Any]:
            bounds = self.db.execute(
                select(func.min(Transaction.created_at), func.max(Transaction.created_at)).where(
                    Transaction.merchant_id == tenant_context.get_merchant_id()
                )
            ).one()
            report_path = PROJECT_ROOT / "data" / "manifests" / "validation_report_phase14_readiness.json"
            validator_result: dict[str, Any] = {
                "available": False,
                "reason": "validation report not present",
            }
            if report_path.exists():
                try:
                    validator_result = {
                        "available": True,
                        "path": str(report_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                        "report": json.loads(report_path.read_text(encoding="utf-8")),
                    }
                except (OSError, ValueError):
                    validator_result = {"available": False, "reason": "validation report unreadable"}
            return {
                "counts": {
                    "merchants": _count(self.db, Merchant),
                    "transactions": _count(self.db, Transaction),
                    "settlements": _count(self.db, Settlement),
                    "refunds": _count(self.db, Refund),
                    "invoices": _count(self.db, Invoice),
                    "tax_records": _count(self.db, TaxRecord),
                    "adjustments": _count(self.db, TaxAdjustment),
                    "alerts": _count(self.db, Alert),
                    "anomalies": _count(self.db, AnomalyDetection),
                    "reports": _count(self.db, GeneratedReport),
                    "events": _count(self.db, FinancialEvent),
                },
                "earliest_financial_record_at": bounds[0],
                "latest_financial_record_at": bounds[1],
                "dataset_mode": "synthetic",
                "validator_result": validator_result,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            }

        return _cached("data_summary", produce)

    def diagnostics(self) -> dict[str, Any]:
        db_status, db_latency = _db_probe(self.db)
        sse_status, sse_info = _sse_state(self.db)
        simulation = simulation_manager.metrics(self.db)
        latest_execution = self.db.scalar(
            select(AlertModelMetadata)
            .where(AlertModelMetadata.merchant_id == tenant_context.get_merchant_id())
            .order_by(desc(AlertModelMetadata.created_at), desc(AlertModelMetadata.id))
            .limit(1)
        )
        from app.models import DetectionExecution

        execution = self.db.scalar(
            select(DetectionExecution)
            .where(DetectionExecution.merchant_id == tenant_context.get_merchant_id())
            .order_by(desc(DetectionExecution.started_at), desc(DetectionExecution.id))
            .limit(1)
        )
        duration_ms: float | None = None
        if execution is not None and execution.completed_at is not None:
            duration_ms = round(
                (execution.completed_at - execution.started_at).total_seconds() * 1000, 3
            )
        return {
            "database": {"status": db_status, "probe_latency_ms": db_latency},
            "sse": {
                "status": sse_status,
                "events_published_total": int(sse_info.get("events_published_total", 0)),
                "pending_publications": int(sse_info.get("pending_publications", 0)),
                "published_by_type": sse_info.get("published_by_type", {}),
                "total_published": int(sse_info.get("total_published", 0)),
            },
            "simulation": {
                "status": str(simulation["status"]),
                "queued_operations": int(simulation["queued_operations"]),
                "failed_operations": int(simulation["failed_operations"]),
                "circuit_breaker_state": simulation["circuit_breaker_state"],
            },
            "report_queue_count": _report_queue(self.db),
            "anomaly_execution_duration_ms": duration_ms,
            "anomaly_execution_available": execution is not None and duration_ms is not None,
            "latest_model_metadata_id": latest_execution.id if latest_execution else None,
            "db_pool": _pool_usage(),
            "recent_request_errors": {
                "available": False,
                "count": None,
                "reason": "request_error_instrumentation_unavailable",
            },
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def model_management(self) -> dict[str, Any]:
        rows = list(
            self.db.scalars(
                select(AlertModelMetadata)
                .where(AlertModelMetadata.merchant_id == tenant_context.get_merchant_id())
                .order_by(desc(AlertModelMetadata.created_at), desc(AlertModelMetadata.id))
                .limit(50)
            ).all()
        )
        history = [
            {
                "id": row.id,
                "model_version": row.model_version,
                "algorithm": row.algorithm,
                "feature_count": int(row.feature_count),
                "training_samples": int(row.training_samples),
                "evaluation_samples": int(row.evaluation_samples),
                "training_duration_ms": int(row.training_duration_ms),
                "inference_latency_ms": float(row.inference_latency_ms),
                "threshold": float(row.threshold),
                "artifact_path": row.artifact_path,
                "is_active": bool(row.is_active),
                "created_at": row.created_at,
            }
            for row in rows
        ]
        with _training_lock:
            in_progress = _training_in_progress
        return {
            "status": alert_ml.model_status(self.db),
            "metrics": alert_ml.model_metrics(),
            "history": history,
            "training_job": {"in_progress": in_progress},
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def queue_model_training(
        self, background_tasks: BackgroundTasks, limit_records: int = 5000
    ) -> dict[str, Any]:
        global _training_in_progress
        with _training_lock:
            if _training_in_progress:
                raise APIError(422, "validation_error", "model_training_already_in_progress")
            _training_in_progress = True
        background_tasks.add_task(_train_model_background, limit_records)
        return {
            "status": "queued",
            "model_version": alert_rules.MODEL_VERSION,
            "limit_records": limit_records,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def _activate_model(self, metadata_id: str, action: str) -> dict[str, Any]:
        row = self.db.scalar(
            select(AlertModelMetadata).where(
                AlertModelMetadata.id == metadata_id,
                AlertModelMetadata.merchant_id == tenant_context.get_merchant_id(),
            )
        )
        if row is None:
            raise not_found("Model metadata", metadata_id)
        compatible = row.model_version == alert_rules.MODEL_VERSION and int(row.feature_count) == len(
            alert_ml.FEATURE_NAMES
        )
        artifact = (PROJECT_ROOT / row.artifact_path).resolve() if not Path(row.artifact_path).is_absolute() else Path(
            row.artifact_path
        )
        if not compatible:
            raise APIError(422, "validation_error", "incompatible model metadata")
        if not artifact.exists() or not artifact.is_file():
            raise APIError(422, "validation_error", "model artifact is not present")
        self.db.execute(
            sa.update(AlertModelMetadata)
            .where(
                AlertModelMetadata.merchant_id == tenant_context.get_merchant_id(),
                AlertModelMetadata.is_active.is_(True),
            )
            .values(is_active=False)
        )
        row.is_active = True
        EventService().record(
            self.db,
            "model.status_updated",
            row.id,
            {
                "action": action,
                "metadata_id": row.id,
                "model_version": row.model_version,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            },
        )
        self.db.commit()
        return {
            "metadata_id": row.id,
            "model_version": row.model_version,
            "is_active": True,
            "action": action,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }

    def activate_model(self, metadata_id: str) -> dict[str, Any]:
        return self._activate_model(metadata_id, "activated")

    def restore_model(self, metadata_id: str) -> dict[str, Any]:
        return self._activate_model(metadata_id, "restored")


def _train_model_background(limit_records: int) -> None:
    global _training_in_progress
    db = SessionLocal()
    try:
        metadata = alert_ml.train_model(db, limit=limit_records)
        EventService().record(
            db,
            "model.status_updated",
            metadata["model_version"],
            {
                "model_version": metadata["model_version"],
                "training_completed": True,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            },
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
        with _training_lock:
            _training_in_progress = False
