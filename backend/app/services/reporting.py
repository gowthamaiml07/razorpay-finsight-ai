from __future__ import annotations

import hashlib
import logging
import math
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import sqlalchemy as sa
from fastapi import BackgroundTasks
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core import tenant_context
from app.core.config import settings
from app.core import private_storage
from app.core.errors import APIError
from app.db.session import SessionLocal
from app.models import (
    GeneratedReport,
    Merchant,
    ReportAuditEvent,
    ReportConfiguration,
    ReportEvidence,
    ReportSchedule,
    ReportScheduleRun,
)
from app.models.common import new_id
from app.services import report_data
from app.services.financial import EventService, MerchantService, not_found, utcnow
from app.services.report_exports import export_bytes
from app.services.report_periods import ReportWindow, bucket_key, financial_year_for, resolve_period
from app.services.report_templates import (
    CALCULATION_VERSION,
    SYNTHETIC_REPORT_NOTICE,
    TEMPLATES,
    get_template,
)

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
REPORTS_ROOT = PROJECT_ROOT / "storage" / "reports"
MAX_SNAPSHOT_ROWS = 25_000
MAX_PAGE_SIZE = 200
reporting_session_factory: sessionmaker[Session] = SessionLocal
_generation_slots = threading.BoundedSemaphore(2)
_schedule_lock = threading.Lock()


def _status(value: str) -> str:
    return value


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _safe_segment(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
    return cleaned[:80] or "report"


def _event(event_type: str, report_id: str, payload: dict[str, Any]) -> None:
    db = reporting_session_factory()
    try:
        EventService().record(
            db,
            event_type,
            report_id,
            {
                "report_id": report_id,
                "data_mode": "synthetic",
                **payload,
            },
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def _audit(db: Session, merchant_id: str, report_id: str | None, event_type: str, message: str) -> None:
    db.add(
        ReportAuditEvent(
            id=new_id(),
            merchant_id=merchant_id,
            report_id=report_id,
            event_type=event_type,
            message=message[:500],
        )
    )


def _merchant(db: Session) -> Merchant:
    return MerchantService(db).current()


def _report_query(db: Session, merchant_id: str) -> sa.Select[Any]:
    return select(GeneratedReport).where(GeneratedReport.merchant_id == merchant_id)


def get_report(db: Session, report_id: str, merchant_id: str | None = None) -> GeneratedReport:
    owner = merchant_id or tenant_context.get_merchant_id()
    report = db.scalar(_report_query(db, owner).where(GeneratedReport.id == report_id))
    if report is None:
        raise not_found("Generated report", report_id)
    return report


def _config_with_period(config: dict[str, Any], window: ReportWindow) -> dict[str, Any]:
    return {
        **config,
        "period": window.as_dict(),
        "calculation_version": CALCULATION_VERSION,
        "synthetic_data_notice": SYNTHETIC_REPORT_NOTICE,
    }


def prepare(db: Session, config: dict[str, Any], page: int = 1, page_size: int = 25) -> dict[str, Any]:
    template = get_template(config["template_id"])
    window = resolve_period(config)
    merchant = _merchant(db)
    filters = dict(config.get("filters") or {})
    filters["_date_basis"] = config.get("date_basis", "captured_at")
    rows = report_data.build_rows(db, tenant_context.get_merchant_id(), window, template.id, filters)
    rows = [row for row in rows if _match_reported_filters(row, filters)]
    grouped = report_data.group_rows(rows, config.get("grouping", "none"))
    summary = report_data.financial_summary_metrics(db, tenant_context.get_merchant_id(), window)
    row_totals = report_data.row_summary(rows, template.id)
    previous = report_data.financial_summary_metrics(db, tenant_context.get_merchant_id(), ReportWindow(
        key=window.key,
        label=f"Previous {window.label}",
        start=window.previous_start,
        end=window.previous_end,
        previous_start=window.previous_start,
        previous_end=window.previous_end,
    ))
    columns = _selected_columns(template, config.get("columns") or [])
    page_rows = grouped[(page - 1) * page_size : page * page_size]
    evidence = report_data.evidence_rows(grouped, window, template.id)
    insights = report_data.deterministic_insights(summary, previous, window)
    return {
        "title": config.get("name") or template.name,
        "template_id": template.id,
        "template_name": template.name,
        "period": window.as_dict(),
        "date_basis": config.get("date_basis", "captured_at"),
        "merchant": {
            "id": merchant.id,
            "name": merchant.business_name or merchant.name,
            "merchant_code": merchant.merchant_code,
            "currency": merchant.currency,
            "timezone": merchant.timezone or "Asia/Kolkata",
        },
        "generated_at": utcnow(),
        "summary": {**summary, **{f"row_{key}": value for key, value in row_totals.items()}},
        "comparison": report_data.comparison(summary, previous) if config.get("include_comparison") else None,
        "charts": report_data.charts_from_rows(rows, config.get("grouping", "none"), template.id),
        "insights": report_data.jsonable_rows(insights),
        "columns": columns,
        "filters": config.get("filters") or {},
        "rows": report_data.jsonable_rows(page_rows),
        "total_records": len(grouped),
        "page": page,
        "page_size": page_size,
        "grouping": config.get("grouping", "none"),
        "calculation_definitions": list(template.calculation_definitions),
        "limitations": list(template.limitations),
        "evidence_coverage": {
            "linked_records": len(evidence),
            "source_records": len(rows),
            "missing_information": sum(1 for row in rows if row.get("failure_reason") is None and row.get("payment_status") == "Failed"),
        },
        "synthetic_data_notice": SYNTHETIC_REPORT_NOTICE,
        "_window": window,
        "_rows": grouped,
        "_evidence": evidence,
        "_insights": insights,
        "_summary": summary,
        "_template": template,
    }


def _match_reported_filters(row: dict[str, Any], filters: dict[str, Any]) -> bool:
    reconciliation = filters.get("reconciliation_status")
    if reconciliation and str(row.get("reconciliation_status", row.get("_group_value", ""))) != reconciliation:
        return False
    search = filters.get("search")
    if search:
        haystack = " ".join(str(value) for key, value in row.items() if not key.startswith("_") and value is not None).casefold()
        if str(search).casefold() not in haystack:
            return False
    return True


def _selected_columns(template: Any, selected: list[str]) -> list[dict[str, str]]:
    if not selected:
        return [{"key": key, "label": label} for key, label in template.columns]
    lookup = {key: label for key, label in template.columns}
    return [{"key": key, "label": lookup[key]} for key in selected if key in lookup]


def _totals_for_export(summary: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in summary.items() if isinstance(value, int) and not isinstance(value, bool)}


def totals_from_snapshot(report: GeneratedReport) -> dict[str, Any]:
    snapshot = report.snapshot or {}
    return {
        **(report.totals or {}),
        **_totals_for_export(snapshot.get("summary") or {}),
        "record_count": report.record_count,
    }


def summary_metrics(db: Session) -> dict[str, Any]:
    merchant_id = tenant_context.get_merchant_id()
    now = utcnow()
    month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    rows = db.execute(
        select(
            func.count(GeneratedReport.id),
            func.sum(case_when(GeneratedReport.created_at >= month_start, 1, 0)),
            func.sum(case_when(GeneratedReport.report_status == "completed", 1, 0)),
            func.sum(case_when(GeneratedReport.report_status.in_(["queued", "processing"]), 1, 0)),
            func.sum(case_when(GeneratedReport.report_status == "failed", 1, 0)),
            func.coalesce(func.sum(GeneratedReport.file_size), 0),
        ).where(GeneratedReport.merchant_id == merchant_id)
    ).one()
    recent = db.scalar(
        _report_query(db, merchant_id).order_by(GeneratedReport.created_at.desc(), GeneratedReport.id.desc())
    )
    return {
        "total_reports": int(rows[0] or 0),
        "reports_this_month": int(rows[1] or 0),
        "completed_reports": int(rows[2] or 0),
        "pending_reports": int(rows[3] or 0),
        "failed_reports": int(rows[4] or 0),
        "templates_available": len(TEMPLATES),
        "saved_configurations": int(db.scalar(select(func.count(ReportConfiguration.id)).where(ReportConfiguration.merchant_id == merchant_id)) or 0),
        "scheduled_reports": int(db.scalar(select(func.count(ReportSchedule.id)).where(ReportSchedule.merchant_id == merchant_id)) or 0),
        "total_export_bytes": int(rows[5] or 0),
        "most_recent_report": serialize_report(recent, include_snapshot=False) if recent else None,
        "generated_at": now,
        "data_source": "generated_reports",
        "synthetic_data_notice": SYNTHETIC_REPORT_NOTICE,
    }


def case_when(condition: Any, true_value: Any, false_value: Any) -> Any:
    return sa.case((condition, true_value), else_=false_value)


def serialize_report(report: GeneratedReport | None, include_snapshot: bool = False) -> dict[str, Any] | None:
    if report is None:
        return None
    result = {
        "id": report.id,
        "merchant_id": report.merchant_id,
        "configuration_id": report.configuration_id,
        "schedule_id": report.schedule_id,
        "idempotency_key": report.idempotency_key,
        "name": report.name,
        "template_id": report.template_id,
        "report_status": report.report_status,
        "export_format": report.export_format,
        "config": report.config,
        "period_start": report.period_start,
        "period_end": report.period_end,
        "period_label": report.period_label,
        "date_basis": report.date_basis,
        "currency": report.currency,
        "calculation_version": report.calculation_version,
        "source_cutoff": report.source_cutoff,
        "generated_at": report.generated_at,
        "record_count": report.record_count,
        "totals": report.totals or {},
        "file_name": report.file_name,
        "file_size": report.file_size,
        "checksum": report.checksum,
        "error_message": report.error_message,
        "retry_of": report.retry_of,
        "created_at": report.created_at,
        "updated_at": report.updated_at,
        "has_download": bool(report.storage_path and report.report_status == "completed"),
    }
    if include_snapshot:
        result["snapshot"] = report.snapshot
    return result


def history(
    db: Session,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    template_id: str | None = None,
    report_status: str | None = None,
    export_format: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict[str, Any]:
    allowed_sorts = {
        "created_at": GeneratedReport.created_at,
        "generated_at": GeneratedReport.generated_at,
        "name": GeneratedReport.name,
        "report_status": GeneratedReport.report_status,
        "record_count": GeneratedReport.record_count,
        "file_size": GeneratedReport.file_size,
    }
    column = allowed_sorts.get(sort_by, GeneratedReport.created_at)
    statement = _report_query(db, tenant_context.get_merchant_id())
    if search:
        statement = statement.where(GeneratedReport.name.ilike(f"%{search}%"))
    if template_id:
        statement = statement.where(GeneratedReport.template_id == template_id)
    if report_status:
        statement = statement.where(GeneratedReport.report_status == report_status)
    if export_format:
        statement = statement.where(GeneratedReport.export_format == export_format)
    if start_date:
        statement = statement.where(GeneratedReport.created_at >= start_date)
    if end_date:
        statement = statement.where(GeneratedReport.created_at < end_date)
    total = int(db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
    order = column.asc() if sort_order == "asc" else column.desc()
    rows = db.scalars(statement.order_by(order, GeneratedReport.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {
        "items": [serialize_report(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def create_report(
    db: Session,
    config: dict[str, Any],
    idempotency_key: str | None = None,
    configuration_id: str | None = None,
    schedule_id: str | None = None,
    retry_of: str | None = None,
    background_tasks: BackgroundTasks | None = None,
) -> dict[str, Any]:
    merchant = _merchant(db)
    template = get_template(config["template_id"])
    window = resolve_period(config)
    key = idempotency_key or new_id()
    existing = db.scalar(select(GeneratedReport).where(GeneratedReport.idempotency_key == key))
    if existing is not None:
        return serialize_report(existing) or {}
    report = GeneratedReport(
        id=new_id(),
        merchant_id=merchant.id,
        configuration_id=configuration_id,
        schedule_id=schedule_id,
        idempotency_key=key,
        name=config.get("name") or template.name,
        template_id=template.id,
        report_status="queued",
        export_format=config.get("export_format", "csv"),
        config=_config_with_period(config, window),
        period_start=window.start,
        period_end=window.end,
        period_label=window.label,
        date_basis=config.get("date_basis", "captured_at"),
        currency=merchant.currency or "INR",
        calculation_version=CALCULATION_VERSION,
        record_count=0,
        totals={},
        retry_of=retry_of,
    )
    db.add(report)
    db.flush()
    _audit(db, merchant.id, report.id, "report.queued", f"{template.name} queued for {window.label}.")
    EventService().record(db, "report.queued", report.id, {"report_id": report.id, "template_id": template.id, "status": "queued", "data_mode": "synthetic"})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(GeneratedReport).where(GeneratedReport.idempotency_key == key))
        if existing is not None:
            return serialize_report(existing) or {}
        raise
    db.refresh(report)
    result = serialize_report(report) or {}
    if background_tasks is not None:
        background_tasks.add_task(run_generation, report.id)
    else:
        run_generation(report.id)
    return result


def _claim(report_id: str) -> GeneratedReport | None:
    db = reporting_session_factory()
    try:
        report = db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.id == report_id,
                GeneratedReport.report_status == "queued",
            )
        )
        if report is None:
            return None
        report.report_status = "processing"
        report.updated_at = utcnow()
        _audit(db, report.merchant_id, report.id, "report.processing", "Report generation started.")
        db.commit()
        db.refresh(report)
        return report
    finally:
        db.close()


def run_generation(report_id: str) -> dict[str, Any]:
    with _generation_slots:
        claimed = _claim(report_id)
        if claimed is None:
            return {}
        template_id = claimed.template_id
        db = reporting_session_factory()
        _event("report.processing", report_id, {"template_id": template_id, "status": "processing"})
        try:
            report = db.scalar(select(GeneratedReport).where(GeneratedReport.id == report_id))
            if report is None:
                return {}
            config = dict(report.config or {})
            preview = prepare(db, config)
            rows = preview["_rows"]
            if len(rows) > MAX_SNAPSHOT_ROWS:
                raise APIError(400, "export_limit_exceeded", f"Report contains more than {MAX_SNAPSHOT_ROWS} rows.", {"record_count": len(rows)})
            window: ReportWindow = preview["_window"]
            template = preview["_template"]
            evidence = preview["_evidence"]
            generated_at = utcnow()
            snapshot_rows = report_data.jsonable_rows(rows)
            snapshot = {
                "config": config,
                "period": window.as_dict(),
                "date_basis": config.get("date_basis"),
                "generated_at": generated_at.isoformat(),
                "source_cutoff": generated_at.isoformat(),
                "summary": report_data.jsonable_summary(preview["_summary"]),
                "comparison": preview["comparison"],
                "charts": preview["charts"],
                "columns": preview["columns"],
                "rows": snapshot_rows,
                "insights": preview["_insights"],
                "limitations": preview["limitations"],
                "calculation_definitions": preview["calculation_definitions"],
                "evidence_coverage": preview["evidence_coverage"],
                "calculation_version": CALCULATION_VERSION,
                "synthetic_data_notice": SYNTHETIC_REPORT_NOTICE,
            }
            totals = _totals_for_export(preview["_summary"])
            totals["record_count"] = len(rows)
            export_config = {
                **config,
                "generated_at": generated_at.isoformat(),
                "merchant_name": _merchant(db).business_name or _merchant(db).name,
                "calculation_definitions": preview["calculation_definitions"],
                "filters": config.get("filters") or {},
            }
            content = export_bytes(
                report.export_format,
                preview["columns"],
                snapshot_rows,
                preview["_summary"],
                totals,
                export_config,
                window.as_dict(),
                evidence,
                preview["_insights"],
                preview["limitations"],
                preview["title"],
            )
            file_name = f"report_{_safe_segment(report.template_id)}_{generated_at.strftime('%Y%m%dT%H%M%S')}_{report.id[:8]}.{report.export_format}"
            relative = Path(_safe_segment(report.merchant_id)) / report.id / file_name
            private_storage.write("reports", REPORTS_ROOT, relative.as_posix(), content)
            report.report_status = "completed"
            report.source_cutoff = generated_at
            report.generated_at = generated_at
            report.record_count = len(rows)
            report.totals = totals
            report.snapshot = snapshot
            report.file_name = file_name
            report.storage_path = relative.as_posix()
            report.file_size = len(content)
            report.checksum = _digest(content)
            report.error_message = None
            report.updated_at = generated_at
            db.add(
                ReportEvidence(
                    id=new_id(),
                    merchant_id=report.merchant_id,
                    report_id=report.id,
                    source_type=template.id,
                    source_id="aggregate",
                    recorded_value_paise=totals.get("gross_captured_amount_paise"),
                    calculation_definition="Authoritative aggregate calculation over the immutable report snapshot.",
                    date_cohort=window.label,
                    source_resource="/reports",
                )
            )
            for item in evidence[:200]:
                db.add(
                    ReportEvidence(
                        id=new_id(),
                        merchant_id=report.merchant_id,
                        report_id=report.id,
                        source_type=str(item["source_type"]),
                        source_id=str(item["source_id"]),
                        recorded_value_paise=item.get("recorded_value_paise"),
                        calculation_definition=str(item["calculation_definition"]),
                        date_cohort=str(item["date_cohort"]),
                        source_resource=str(item["source_resource"]),
                        recorded_at=item.get("recorded_at"),
                    )
                )
            _audit(db, report.merchant_id, report.id, "report.completed", f"Report completed with {len(rows)} records.")
            db.commit()
            db.refresh(report)
            result = serialize_report(report) or {}
            _event("report.completed", report.id, {"template_id": report.template_id, "status": "completed", "record_count": len(rows)})
            return result
        except Exception as exc:
            logger.exception("Report generation failed for %s.", report_id)
            db.rollback()
            report = db.scalar(select(GeneratedReport).where(GeneratedReport.id == report_id))
            if report is not None:
                report.report_status = "failed"
                report.error_message = str(exc)[:500]
                report.updated_at = utcnow()
                _audit(db, report.merchant_id, report.id, "report.failed", report.error_message or "Report generation failed.")
                db.commit()
                _event("report.failed", report.id, {"template_id": report.template_id, "status": "failed"})
            return serialize_report(report) or {}
        finally:
            db.close()


def snapshot_payload(report: GeneratedReport) -> dict[str, Any]:
    if not report.snapshot:
        raise APIError(409, "snapshot_unavailable", "This report has no immutable snapshot.", {"report_id": report.id})
    return report.snapshot


def report_records(db: Session, report_id: str, page: int, page_size: int, search: str | None = None) -> dict[str, Any]:
    report = get_report(db, report_id)
    rows = list(snapshot_payload(report).get("rows") or [])
    if search:
        needle = search.casefold()
        rows = [row for row in rows if needle in " ".join(str(value) for value in row.values() if value is not None).casefold()]
    total = len(rows)
    return {
        "items": rows[(page - 1) * page_size : page * page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def report_evidence(db: Session, report_id: str) -> list[dict[str, Any]]:
    report = get_report(db, report_id)
    rows = db.scalars(
        select(ReportEvidence)
        .where(ReportEvidence.report_id == report.id, ReportEvidence.merchant_id == report.merchant_id)
        .order_by(ReportEvidence.created_at, ReportEvidence.id)
        .limit(500)
    ).all()
    return [
        {
            "id": row.id,
            "report_id": row.report_id,
            "source_type": row.source_type,
            "source_id": row.source_id,
            "recorded_value_paise": row.recorded_value_paise,
            "calculation_definition": row.calculation_definition,
            "date_cohort": row.date_cohort,
            "source_resource": row.source_resource,
            "recorded_at": row.recorded_at,
        }
        for row in rows
    ]


def report_audit(db: Session, report_id: str) -> list[dict[str, str]]:
    report = get_report(db, report_id)
    rows = db.scalars(
        select(ReportAuditEvent)
        .where(ReportAuditEvent.report_id == report.id)
        .order_by(ReportAuditEvent.created_at, ReportAuditEvent.id)
    ).all()
    return [{"event_type": row.event_type, "message": row.message, "created_at": row.created_at.isoformat()} for row in rows]


def download_path(db: Session, report_id: str) -> tuple[Path, GeneratedReport]:
    report = get_report(db, report_id)
    if report.report_status != "completed" or not report.storage_path:
        raise APIError(409, "report_not_ready", "The report has no completed download.", {"report_id": report_id})
    root = REPORTS_ROOT.resolve()
    target = (root / report.storage_path).resolve()
    if not str(target).startswith(str(root) + os.sep):
        raise APIError(400, "unsafe_report_path", "Invalid report storage path.", {"report_id": report_id})
    if not target.is_file():
        raise not_found("Report file", report_id)
    return target, report


def download_content(db: Session, report_id: str) -> tuple[bytes, GeneratedReport]:
    if settings.storage_backend == "local":
        path, report = download_path(db, report_id)
        return path.read_bytes(), report
    report = get_report(db, report_id)
    if report.report_status != "completed" or not report.storage_path:
        raise APIError(409, "report_not_ready", "The report has no completed download.")
    try:
        return private_storage.read("reports", REPORTS_ROOT, report.storage_path), report
    except FileNotFoundError:
        raise not_found("Report file", report_id) from None


def delete_report(db: Session, report_id: str) -> dict[str, str]:
    report = get_report(db, report_id)
    target = None
    if report.storage_path:
        root = REPORTS_ROOT.resolve()
        candidate = (root / report.storage_path).resolve()
        if str(candidate).startswith(str(root) + os.sep) and candidate.is_file():
            target = candidate
    db.execute(delete(ReportEvidence).where(ReportEvidence.report_id == report.id))
    db.execute(delete(ReportAuditEvent).where(ReportAuditEvent.report_id == report.id))
    db.delete(report)
    db.commit()
    if target is not None:
        target.unlink(missing_ok=True)
    return {"status": "deleted", "report_id": report_id}


def create_configuration(db: Session, name: str, description: str, config: dict[str, Any]) -> dict[str, Any]:
    merchant = _merchant(db)
    item = ReportConfiguration(
        id=new_id(),
        merchant_id=merchant.id,
        name=name,
        description=description,
        template_id=config["template_id"],
        config=config,
        relative_period=config.get("range_key") is not None and not config.get("start_date"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "merchant_id": item.merchant_id,
        "name": item.name,
        "description": item.description,
        "template_id": item.template_id,
        "config": item.config,
        "relative_period": item.relative_period,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def update_configuration(db: Session, configuration_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    item = db.scalar(
        select(ReportConfiguration).where(
            ReportConfiguration.id == configuration_id,
            ReportConfiguration.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if item is None:
        raise not_found("Report configuration", configuration_id)
    if "name" in patch and patch["name"] is not None:
        item.name = patch["name"]
    if "description" in patch and patch["description"] is not None:
        item.description = patch["description"]
    if patch.get("config") is not None:
        config = patch["config"]
        item.config = config
        item.template_id = config["template_id"]
        item.relative_period = config.get("range_key") is not None and not config.get("start_date")
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "merchant_id": item.merchant_id,
        "name": item.name,
        "description": item.description,
        "template_id": item.template_id,
        "config": item.config,
        "relative_period": item.relative_period,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_configurations(db: Session) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ReportConfiguration)
        .where(ReportConfiguration.merchant_id == tenant_context.get_merchant_id())
        .order_by(ReportConfiguration.updated_at.desc(), ReportConfiguration.id)
    ).all()
    return [
        {
            "id": row.id,
            "merchant_id": row.merchant_id,
            "name": row.name,
            "description": row.description,
            "template_id": row.template_id,
            "config": row.config,
            "relative_period": row.relative_period,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        for row in rows
    ]


def delete_configuration(db: Session, configuration_id: str) -> dict[str, str]:
    item = db.scalar(
        select(ReportConfiguration).where(
            ReportConfiguration.id == configuration_id,
            ReportConfiguration.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if item is None:
        raise not_found("Report configuration", configuration_id)
    db.delete(item)
    db.commit()
    return {"status": "deleted", "configuration_id": configuration_id}


def _next_schedule_time(frequency: str, time_ist: str, now: datetime | None = None) -> datetime:
    from app.services.report_periods import IST

    moment = now or utcnow()
    local = moment.astimezone(IST)
    hour, minute = (int(part) for part in time_ist.split(":"))
    if frequency == "daily":
        candidate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate <= local:
            candidate += timedelta(days=1)
    elif frequency == "weekly":
        candidate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        candidate += timedelta(days=(7 - candidate.weekday()) % 7 or 7)
    elif frequency == "monthly":
        year, month = local.year, local.month + 1
        if month > 12:
            year, month = year + 1, 1
        candidate = datetime(year, month, 1, hour, minute, tzinfo=IST)
    else:
        year, month = local.year, ((local.month - 1) // 3 + 1) * 3 + 1
        if month > 12:
            year, month = year + 1, 1
        candidate = datetime(year, month, 1, hour, minute, tzinfo=IST)
    return candidate.astimezone(timezone.utc)


def create_schedule(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    configuration = db.scalar(
        select(ReportConfiguration).where(
            ReportConfiguration.id == payload["configuration_id"],
            ReportConfiguration.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if configuration is None:
        raise not_found("Report configuration", payload["configuration_id"])
    item = ReportSchedule(
        id=new_id(),
        merchant_id=tenant_context.get_merchant_id(),
        configuration_id=configuration.id,
        name=payload["name"],
        frequency=payload["frequency"],
        time_ist=payload["time_ist"],
        next_run_at=_next_schedule_time(payload["frequency"], payload["time_ist"]),
        enabled=bool(payload.get("enabled", True)),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _schedule_dict(item)


def _schedule_dict(item: ReportSchedule) -> dict[str, Any]:
    return {
        "id": item.id,
        "merchant_id": item.merchant_id,
        "configuration_id": item.configuration_id,
        "name": item.name,
        "frequency": item.frequency,
        "time_ist": item.time_ist,
        "next_run_at": item.next_run_at,
        "last_run_at": item.last_run_at,
        "enabled": item.enabled,
        "last_result": item.last_result,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_schedules(db: Session) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ReportSchedule)
        .where(ReportSchedule.merchant_id == tenant_context.get_merchant_id())
        .order_by(ReportSchedule.created_at.desc(), ReportSchedule.id)
    ).all()
    return [_schedule_dict(row) for row in rows]


def update_schedule(db: Session, schedule_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    item = db.scalar(
        select(ReportSchedule).where(
            ReportSchedule.id == schedule_id,
            ReportSchedule.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if item is None:
        raise not_found("Report schedule", schedule_id)
    for key in ("name", "frequency", "time_ist", "enabled"):
        if key in patch and patch[key] is not None:
            setattr(item, key, patch[key])
    if "frequency" in patch or "time_ist" in patch:
        item.next_run_at = _next_schedule_time(item.frequency, item.time_ist)
    db.commit()
    db.refresh(item)
    return _schedule_dict(item)


def schedule_runs(db: Session, schedule_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ReportScheduleRun)
        .where(
            ReportScheduleRun.schedule_id == schedule_id,
            ReportScheduleRun.merchant_id == tenant_context.get_merchant_id(),
        )
        .order_by(ReportScheduleRun.started_at.desc(), ReportScheduleRun.id)
        .limit(100)
    ).all()
    return [
        {
            "id": row.id,
            "schedule_id": row.schedule_id,
            "occurrence_key": row.occurrence_key,
            "report_id": row.report_id,
            "run_status": row.run_status,
            "started_at": row.started_at,
            "finished_at": row.finished_at,
            "error_message": row.error_message,
        }
        for row in rows
    ]


def run_schedule(db: Session, schedule_id: str, occurrence_key: str | None = None, background_tasks: BackgroundTasks | None = None) -> dict[str, Any]:
    schedule = db.scalar(
        select(ReportSchedule).where(
            ReportSchedule.id == schedule_id,
            ReportSchedule.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if schedule is None:
        raise not_found("Report schedule", schedule_id)
    key = occurrence_key or f"manual-{new_id()}"
    existing = db.scalar(
        select(ReportScheduleRun).where(
            ReportScheduleRun.schedule_id == schedule.id,
            ReportScheduleRun.occurrence_key == key,
        )
    )
    if existing is not None:
        return {"occurrence_key": key, "report_id": existing.report_id, "status": "duplicate_prevented"}
    configuration = db.scalar(select(ReportConfiguration).where(ReportConfiguration.id == schedule.configuration_id))
    if configuration is None:
        raise not_found("Report configuration", schedule.configuration_id)
    run = ReportScheduleRun(
        id=new_id(),
        merchant_id=schedule.merchant_id,
        schedule_id=schedule.id,
        occurrence_key=key,
        run_status="queued",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    report = create_report(
        db,
        configuration.config,
        idempotency_key=f"schedule:{schedule.id}:{key}",
        configuration_id=configuration.id,
        schedule_id=schedule.id,
        background_tasks=background_tasks,
    )
    db = reporting_session_factory()
    run = db.scalar(select(ReportScheduleRun).where(ReportScheduleRun.id == run.id))
    if run is not None:
        run.report_id = report.get("id")
        run.run_status = "completed" if report.get("report_status") == "completed" else "queued"
        run.finished_at = utcnow() if run.run_status == "completed" else None
        schedule = db.scalar(select(ReportSchedule).where(ReportSchedule.id == schedule_id))
        if schedule is not None:
            schedule.last_run_at = utcnow()
            schedule.last_result = report.get("report_status", "queued")
            schedule.next_run_at = _next_schedule_time(schedule.frequency, schedule.time_ist)
        db.commit()
    return {"occurrence_key": key, "report_id": report.get("id"), "status": report.get("report_status")}


def scheduler_tick() -> int:
    with _schedule_lock:
        db = reporting_session_factory()
        count = 0
        try:
            due = db.scalars(
                select(ReportSchedule).where(
                    ReportSchedule.enabled.is_(True),
                    ReportSchedule.next_run_at <= utcnow(),
                )
            ).all()
            for schedule in due:
                occurrence = schedule.next_run_at.isoformat()
                try:
                    run_schedule(db, schedule.id, occurrence_key=f"scheduled-{occurrence}")
                    count += 1
                except Exception:
                    db.rollback()
            return count
        finally:
            db.close()


def recover_interrupted_reports() -> int:
    db = reporting_session_factory()
    try:
        stale = db.scalars(
            select(GeneratedReport).where(GeneratedReport.report_status.in_(["queued", "processing"]))
        ).all()
        for report in stale:
            report.report_status = "failed"
            report.error_message = "Report generation was interrupted by a process restart."
            _audit(db, report.merchant_id, report.id, "report.failed", report.error_message)
        db.commit()
        return len(stale)
    finally:
        db.close()


def assistant_context(db: Session, report_id: str) -> dict[str, Any]:
    report = get_report(db, report_id)
    payload = snapshot_payload(report)
    return {
        "report_id": report.id,
        "template_id": report.template_id,
        "period": payload.get("period", {}),
        "suggested_questions": [
            "Summarize this financial report.",
            "Explain my settlement discrepancy report.",
            "Compare this month's revenue with last month.",
            "Explain the refund trend.",
            "Which payment method generated the most revenue?",
            "Explain the processing fee breakdown.",
            "Summarize my recorded GST.",
            "Which invoices require collection review?",
        ],
        "context": {
            "merchant_id": report.merchant_id,
            "date_basis": report.date_basis,
            "record_count": report.record_count,
            "totals": report.totals or {},
            "calculation_version": report.calculation_version,
            "evidence_reference_count": len(payload.get("rows") or []),
        },
        "ai_status": "development_not_configured",
        "synthetic_data_notice": SYNTHETIC_REPORT_NOTICE,
    }
