from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query, Response, status

from app.api.v1.deps import DbSession
from app.schemas.alerts import (
    AlertOut,
    AlertPageOut,
    AlertRuleOut,
    AlertRulePatchIn,
    AlertSummaryOut,
    AlertTrendOut,
    AssistantContextOut,
    EvidenceOut,
    LifecycleIn,
    NoteIn,
    NotificationOut,
    NotificationReadAllOut,
    NotificationReadOut,
    RulePreviewOut,
    RuleVersionOut,
    TimelineOut,
)
from app.services import alert_rules
from app.services import alerts as alerts_service
from app.services.alert_rules import SYNTHETIC_NOTICE

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get(
    "/summary",
    response_model=AlertSummaryOut,
    operation_id="alerts_summary",
    description=SYNTHETIC_NOTICE,
)
def summary(db: DbSession) -> AlertSummaryOut:
    return AlertSummaryOut(**alerts_service.summary(db))


@router.get(
    "",
    response_model=AlertPageOut,
    operation_id="alerts_list",
    description=SYNTHETIC_NOTICE,
)
def list_alerts(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=16),
    status: str | None = Query(default=None, max_length=24),
    detection_method: str | None = Query(default=None, max_length=20),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    min_amount_paise: int | None = Query(default=None, ge=0),
    max_amount_paise: int | None = Query(default=None, ge=0),
    sort_by: str = Query(default="created_at", max_length=40),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> AlertPageOut:
    return AlertPageOut(
        **alerts_service.list_alerts(
            db,
            page=page,
            page_size=page_size,
            search=search,
            category=category,
            severity=severity,
            status=status,
            detection_method=detection_method,
            start_date=start_date,
            end_date=end_date,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    )


@router.get(
    "/trends",
    response_model=AlertTrendOut,
    operation_id="alerts_trends",
    description=SYNTHETIC_NOTICE,
)
def trends(
    db: DbSession,
    granularity: str = Query(default="day", pattern="^(day|week|month)$"),
) -> AlertTrendOut:
    return AlertTrendOut(**alerts_service.trends(db, granularity))


@router.get(
    "/categories",
    response_model=dict[str, Any],
    operation_id="alerts_categories",
    description=SYNTHETIC_NOTICE,
)
def categories(db: DbSession) -> dict[str, Any]:
    return {"items": alerts_service.categories(db), "synthetic_data_notice": SYNTHETIC_NOTICE}


@router.get(
    "/severity",
    response_model=dict[str, Any],
    operation_id="alerts_severity",
    description=SYNTHETIC_NOTICE,
)
def severity(db: DbSession) -> dict[str, Any]:
    return {"items": alerts_service.severity(db), "synthetic_data_notice": SYNTHETIC_NOTICE}


@router.get(
    "/rules",
    response_model=list[AlertRuleOut],
    operation_id="alerts_rules_list",
    description=SYNTHETIC_NOTICE,
)
def list_rules(db: DbSession) -> list[AlertRuleOut]:
    return [AlertRuleOut.model_validate(item) for item in alert_rules.ensure_default_rules(db)]


@router.get(
    "/rules/{rule_id}",
    response_model=AlertRuleOut,
    operation_id="alerts_rules_get",
    description=SYNTHETIC_NOTICE,
)
def get_rule(db: DbSession, rule_id: str) -> AlertRuleOut:
    return AlertRuleOut(**alert_rules.serialize_rule(alert_rules.get_rule(db, rule_id)))


@router.patch(
    "/rules/{rule_id}",
    response_model=AlertRuleOut,
    operation_id="alerts_rules_patch",
    description=SYNTHETIC_NOTICE,
)
def patch_rule(db: DbSession, rule_id: str, payload: AlertRulePatchIn) -> AlertRuleOut:
    values = payload.model_dump(mode="json", exclude_none=True)
    return AlertRuleOut(**alert_rules.update_rule(db, rule_id, values))


@router.get(
    "/rules/{rule_id}/versions",
    response_model=list[RuleVersionOut],
    operation_id="alerts_rules_versions",
    description=SYNTHETIC_NOTICE,
)
def rule_versions(db: DbSession, rule_id: str) -> list[RuleVersionOut]:
    return [RuleVersionOut(**item) for item in alert_rules.version_history(db, rule_id)]


@router.post(
    "/rules/{rule_id}/test",
    response_model=RulePreviewOut,
    operation_id="alerts_rules_test",
    description=SYNTHETIC_NOTICE,
)
def test_rule(db: DbSession, rule_id: str) -> RulePreviewOut:
    return RulePreviewOut(**alert_rules.preview_rule(db, rule_id))


@router.post(
    "/rules/{rule_id}/restore",
    response_model=AlertRuleOut,
    operation_id="alerts_rules_restore",
    description=SYNTHETIC_NOTICE,
)
def restore_rule(db: DbSession, rule_id: str) -> AlertRuleOut:
    return AlertRuleOut(**alert_rules.restore_rule(db, rule_id))


@router.get(
    "/notifications",
    response_model=list[NotificationOut],
    response_model_exclude_unset=True,
    operation_id="alerts_notifications",
    description=SYNTHETIC_NOTICE,
)
def notifications(db: DbSession) -> list[NotificationOut]:
    return [NotificationOut(**item) for item in alerts_service.notifications(db)]


@router.post(
    "/notifications/read-all",
    response_model=NotificationReadAllOut,
    operation_id="alerts_notifications_read_all",
    description=SYNTHETIC_NOTICE,
)
def read_all_notifications(db: DbSession) -> NotificationReadAllOut:
    return NotificationReadAllOut(**alerts_service.mark_all_notifications_read(db))


@router.post(
    "/notifications/{alert_id}/read",
    response_model=NotificationReadOut,
    operation_id="alerts_notifications_read",
    description=SYNTHETIC_NOTICE,
)
def read_notification(db: DbSession, alert_id: str) -> NotificationReadOut:
    return NotificationReadOut(**alerts_service.mark_notification_read(db, alert_id))


@router.get(
    "/export",
    operation_id="alerts_export",
    description=SYNTHETIC_NOTICE,
)
def export_alerts(
    db: DbSession,
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=16),
    status: str | None = Query(default=None, max_length=24),
    detection_method: str | None = Query(default=None, max_length=20),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    min_amount_paise: int | None = Query(default=None, ge=0),
    max_amount_paise: int | None = Query(default=None, ge=0),
    sort_by: str = Query(default="created_at", max_length=40),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> Response:
    content = alerts_service.export_csv(
        db,
        search=search,
        category=category,
        severity=severity,
        status=status,
        detection_method=detection_method,
        start_date=start_date,
        end_date=end_date,
        min_amount_paise=min_amount_paise,
        max_amount_paise=max_amount_paise,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="finsight-alert-intelligence.csv"',
            "Cache-Control": "no-store",
            "X-Synthetic-Data-Notice": SYNTHETIC_NOTICE,
        },
    )


@router.get(
    "/{alert_id}",
    response_model=AlertOut,
    operation_id="alerts_get",
    description=SYNTHETIC_NOTICE,
)
def get_alert(db: DbSession, alert_id: str) -> AlertOut:
    return AlertOut(**alerts_service.serialize_alert(alerts_service.get_alert(db, alert_id)) or {})


@router.get(
    "/{alert_id}/evidence",
    response_model=list[EvidenceOut],
    operation_id="alerts_evidence",
    description=SYNTHETIC_NOTICE,
)
def get_evidence(db: DbSession, alert_id: str) -> list[EvidenceOut]:
    return [EvidenceOut(**item) for item in alerts_service.alert_evidence(db, alert_id)]


@router.get(
    "/{alert_id}/timeline",
    response_model=list[TimelineOut],
    operation_id="alerts_timeline",
    description=SYNTHETIC_NOTICE,
)
def get_timeline(db: DbSession, alert_id: str) -> list[TimelineOut]:
    return [TimelineOut(**item) for item in alerts_service.alert_timeline(db, alert_id)]


@router.get(
    "/{alert_id}/assistant-context",
    response_model=AssistantContextOut,
    operation_id="alerts_assistant_context",
    description=SYNTHETIC_NOTICE,
)
def get_assistant_context(db: DbSession, alert_id: str) -> AssistantContextOut:
    return AssistantContextOut(**alerts_service.assistant_context(db, alert_id))


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertOut,
    operation_id="alerts_acknowledge",
    description=SYNTHETIC_NOTICE,
)
def acknowledge(db: DbSession, alert_id: str, payload: LifecycleIn) -> AlertOut:
    return AlertOut(**alerts_service.transition_alert(db, alert_id, "acknowledged", payload.note, payload.actor))


@router.post(
    "/{alert_id}/review",
    response_model=AlertOut,
    operation_id="alerts_review",
    description=SYNTHETIC_NOTICE,
)
def review(db: DbSession, alert_id: str, payload: LifecycleIn) -> AlertOut:
    return AlertOut(**alerts_service.transition_alert(db, alert_id, "under_review", payload.note, payload.actor))


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertOut,
    operation_id="alerts_resolve",
    description=SYNTHETIC_NOTICE,
)
def resolve(db: DbSession, alert_id: str, payload: LifecycleIn) -> AlertOut:
    return AlertOut(**alerts_service.transition_alert(db, alert_id, "resolved", payload.note, payload.actor))


@router.post(
    "/{alert_id}/dismiss",
    response_model=AlertOut,
    operation_id="alerts_dismiss",
    description=SYNTHETIC_NOTICE,
)
def dismiss(db: DbSession, alert_id: str, payload: LifecycleIn) -> AlertOut:
    return AlertOut(**alerts_service.transition_alert(db, alert_id, "dismissed", payload.note, payload.actor))


@router.post(
    "/{alert_id}/reopen",
    response_model=AlertOut,
    operation_id="alerts_reopen",
    description=SYNTHETIC_NOTICE,
)
def reopen(db: DbSession, alert_id: str, payload: LifecycleIn) -> AlertOut:
    return AlertOut(**alerts_service.transition_alert(db, alert_id, "open", payload.note, payload.actor))


@router.post(
    "/{alert_id}/notes",
    response_model=AlertOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="alerts_notes",
    description=SYNTHETIC_NOTICE,
)
def add_note(db: DbSession, alert_id: str, payload: NoteIn) -> AlertOut:
    return AlertOut(**alerts_service.add_note(db, alert_id, payload.note, payload.actor))
