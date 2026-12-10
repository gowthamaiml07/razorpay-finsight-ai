from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Header, Query, Response, status
from pydantic import ValidationError

from app.api.v1.deps import DbSession
from app.core.errors import APIError
from app.schemas.reports import (
    AssistantContextOut,
    GenerateReportIn,
    GeneratedReportOut,
    PreviewOut,
    ReportConfigIn,
    ReportConfigurationIn,
    ReportConfigurationOut,
    ReportConfigurationPatchIn,
    ReportEvidenceOut,
    ReportPreviewIn,
    ReportRecordPageOut,
    ScheduleIn,
    ScheduleOut,
    SchedulePatchIn,
    ScheduleRunOut,
    SummaryOut,
)
from app.services import reporting
from app.services.report_templates import TEMPLATES

router = APIRouter(prefix="/reports", tags=["reports"])


def _config_dict(config: ReportConfigIn) -> dict[str, Any]:
    return config.model_dump(mode="json")


def _clean_saved_config(config: dict[str, Any]) -> dict[str, Any]:
    allowed = set(ReportConfigIn.model_fields)
    return {key: value for key, value in config.items() if key in allowed}


def _media_type(export_format: str) -> str:
    return {
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }.get(export_format, "application/octet-stream")


@router.get("/templates", response_model=list[dict[str, Any]], operation_id="reports_templates")
def list_templates() -> list[dict[str, Any]]:
    return [template.to_dict() for template in sorted(TEMPLATES.values(), key=lambda item: item.name)]


@router.get("/summary", response_model=SummaryOut, operation_id="reports_summary")
def summary(db: DbSession) -> SummaryOut:
    return SummaryOut(**reporting.summary_metrics(db))


@router.get("/history", response_model=ReportRecordPageOut, operation_id="reports_history")
def history(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    search: str | None = Query(default=None, max_length=120),
    template_id: str | None = Query(default=None, max_length=80),
    report_status: str | None = Query(default=None, max_length=24),
    export_format: str | None = Query(default=None, max_length=10),
    start_date: str | None = Query(default=None, max_length=30),
    end_date: str | None = Query(default=None, max_length=30),
    sort_by: str = Query(default="created_at", max_length=40),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> ReportRecordPageOut:
    from datetime import datetime, timezone

    def parse(value: str | None) -> Any:
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise APIError(400, "invalid_date", "History date filters must use ISO-8601 timestamps.") from exc

    return ReportRecordPageOut(
        **reporting.history(
            db,
            page=page,
            page_size=page_size,
            search=search,
            template_id=template_id,
            report_status=report_status,
            export_format=export_format,
            start_date=parse(start_date),
            end_date=parse(end_date),
            sort_by=sort_by,
            sort_order=sort_order,
        )
    )


@router.post("/preview", response_model=PreviewOut, operation_id="reports_preview")
def preview(db: DbSession, payload: ReportPreviewIn) -> PreviewOut:
    result = reporting.prepare(db, _config_dict(payload.config), page=payload.page, page_size=payload.page_size)
    result["live_preview"] = True
    return PreviewOut(**result)


@router.post(
    "/generate",
    response_model=GeneratedReportOut,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="reports_generate",
)
def generate(
    db: DbSession,
    payload: GenerateReportIn,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=160),
) -> GeneratedReportOut:
    key = idempotency_key or payload.idempotency_key or payload.config.idempotency_key
    result = reporting.create_report(
        db,
        _config_dict(payload.config),
        idempotency_key=key,
        configuration_id=payload.configuration_id,
        background_tasks=background_tasks,
    )
    return GeneratedReportOut(**result)


@router.get("/configurations", response_model=list[ReportConfigurationOut], operation_id="reports_configurations_list")
def list_configurations(db: DbSession) -> list[ReportConfigurationOut]:
    return [ReportConfigurationOut(**item) for item in reporting.list_configurations(db)]


@router.post(
    "/configurations",
    response_model=ReportConfigurationOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="reports_configurations_create",
)
def create_configuration(db: DbSession, payload: ReportConfigurationIn) -> ReportConfigurationOut:
    return ReportConfigurationOut(
        **reporting.create_configuration(db, payload.name, payload.description, _config_dict(payload.config))
    )


@router.patch(
    "/configurations/{configuration_id}",
    response_model=ReportConfigurationOut,
    operation_id="reports_configurations_patch",
)
def patch_configuration(db: DbSession, configuration_id: str, payload: ReportConfigurationPatchIn) -> ReportConfigurationOut:
    values = payload.model_dump(mode="json", exclude_none=True)
    if "config" in values and values["config"] is not None:
        values["config"] = _config_dict(ReportConfigIn.model_validate(values["config"]))
    return ReportConfigurationOut(**reporting.update_configuration(db, configuration_id, values))


@router.delete("/configurations/{configuration_id}", operation_id="reports_configurations_delete")
def delete_configuration(db: DbSession, configuration_id: str) -> dict[str, str]:
    return reporting.delete_configuration(db, configuration_id)


@router.get("/schedules", response_model=list[ScheduleOut], operation_id="reports_schedules_list")
def list_schedules(db: DbSession) -> list[ScheduleOut]:
    return [ScheduleOut(**item) for item in reporting.list_schedules(db)]


@router.post(
    "/schedules",
    response_model=ScheduleOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="reports_schedules_create",
)
def create_schedule(db: DbSession, payload: ScheduleIn) -> ScheduleOut:
    try:
        return ScheduleOut(**reporting.create_schedule(db, payload.model_dump(mode="json")))
    except ValidationError as exc:
        raise APIError(422, "validation_error", "Request validation failed.", {"errors": exc.errors()}) from exc


@router.patch("/schedules/{schedule_id}", response_model=ScheduleOut, operation_id="reports_schedules_patch")
def patch_schedule(db: DbSession, schedule_id: str, payload: SchedulePatchIn) -> ScheduleOut:
    return ScheduleOut(
        **reporting.update_schedule(db, schedule_id, payload.model_dump(mode="json", exclude_none=True))
    )


@router.post("/schedules/{schedule_id}/run", operation_id="reports_schedules_run")
def run_schedule(
    db: DbSession,
    schedule_id: str,
    background_tasks: BackgroundTasks,
    occurrence_key: str | None = Query(default=None, max_length=120),
) -> dict[str, Any]:
    return reporting.run_schedule(db, schedule_id, occurrence_key=occurrence_key, background_tasks=background_tasks)


@router.get("/schedules/{schedule_id}/runs", response_model=list[ScheduleRunOut], operation_id="reports_schedules_runs")
def schedule_runs(db: DbSession, schedule_id: str) -> list[ScheduleRunOut]:
    return [ScheduleRunOut(**item) for item in reporting.schedule_runs(db, schedule_id)]


@router.get("/{report_id}", response_model=GeneratedReportOut, operation_id="reports_get")
def get_report(db: DbSession, report_id: str) -> GeneratedReportOut:
    return GeneratedReportOut(**reporting.serialize_report(reporting.get_report(db, report_id)) or {})


@router.get("/{report_id}/snapshot", response_model=dict[str, Any], operation_id="reports_snapshot")
def get_snapshot(db: DbSession, report_id: str) -> dict[str, Any]:
    return reporting.snapshot_payload(reporting.get_report(db, report_id))


@router.get("/{report_id}/records", response_model=ReportRecordPageOut, operation_id="reports_records")
def get_records(
    db: DbSession,
    report_id: str,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    search: str | None = Query(default=None, max_length=120),
) -> ReportRecordPageOut:
    return ReportRecordPageOut(**reporting.report_records(db, report_id, page, page_size, search))


@router.get("/{report_id}/evidence", response_model=list[ReportEvidenceOut], operation_id="reports_evidence")
def get_evidence(db: DbSession, report_id: str) -> list[ReportEvidenceOut]:
    return [ReportEvidenceOut(**item) for item in reporting.report_evidence(db, report_id)]


@router.get("/{report_id}/audit", response_model=list[dict[str, str]], operation_id="reports_audit")
def get_audit(db: DbSession, report_id: str) -> list[dict[str, str]]:
    return reporting.report_audit(db, report_id)


@router.get("/{report_id}/assistant-context", response_model=AssistantContextOut, operation_id="reports_assistant_context")
def get_assistant_context(db: DbSession, report_id: str) -> AssistantContextOut:
    return AssistantContextOut(**reporting.assistant_context(db, report_id))


@router.get("/{report_id}/download", operation_id="reports_download")
def download_report(db: DbSession, report_id: str) -> Response:
    content, report = reporting.download_content(db, report_id)
    return Response(
        content=content,
        media_type=_media_type(report.export_format or "csv"),
        headers={
            "Content-Disposition": f'attachment; filename="{report.file_name}"',
            "Cache-Control": "no-store",
            "X-Report-Checksum": report.checksum or "",
        },
    )


@router.post(
    "/{report_id}/retry",
    response_model=GeneratedReportOut,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="reports_retry",
)
def retry_report(db: DbSession, report_id: str, background_tasks: BackgroundTasks) -> GeneratedReportOut:
    original = reporting.get_report(db, report_id)
    config = _clean_saved_config(original.config or {})
    result = reporting.create_report(
        db,
        config,
        configuration_id=original.configuration_id,
        schedule_id=original.schedule_id,
        retry_of=original.id,
        background_tasks=background_tasks,
    )
    return GeneratedReportOut(**result)


@router.delete("/{report_id}", operation_id="reports_delete")
def delete_report(db: DbSession, report_id: str) -> dict[str, str]:
    return reporting.delete_report(db, report_id)
