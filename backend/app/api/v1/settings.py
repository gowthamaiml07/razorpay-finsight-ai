from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import ValidationError

from app.api.v1.deps import DbSession, require_local_simulation_control
from app.core.errors import APIError
from app.schemas.settings import (
    AnomalyPreferencesIn,
    AppearancePreferencesIn,
    ConfirmIn,
    ExportIn,
    FinancialPreferencesIn,
    GeneralPreferencesIn,
    MerchantPatchIn,
    ModelTrainIn,
    NotificationPreferencesIn,
    ReportPreferencesIn,
    RestoreDefaultsIn,
    SYNTHETIC_NOTICE,
)
from app.services.financial import not_found
from app.services.settings import SettingsService

router = APIRouter(prefix="/settings", tags=["settings"])
LocalControl = Annotated[None, Depends(require_local_simulation_control)]

PATCH_MODELS = {
    "general": GeneralPreferencesIn,
    "merchant": MerchantPatchIn,
    "appearance": AppearancePreferencesIn,
    "financial": FinancialPreferencesIn,
    "notifications": NotificationPreferencesIn,
    "reports": ReportPreferencesIn,
    "anomaly-detection": AnomalyPreferencesIn,
}


def _validation_error(exc: ValidationError) -> APIError:
    return APIError(
        422,
        "validation_error",
        "The settings payload is invalid.",
        {
            "errors": [
                {
                    "location": list(error.get("loc", ())),
                    "message": error.get("msg", "invalid value"),
                }
                for error in exc.errors(include_url=False)
            ]
        },
    )


@router.get(
    "",
    response_model=dict[str, Any],
    operation_id="settings_aggregate",
    description=SYNTHETIC_NOTICE,
)
def settings_aggregate(db: DbSession) -> dict[str, Any]:
    return SettingsService(db).aggregate()


@router.post(
    "/restore-defaults",
    response_model=dict[str, Any],
    operation_id="settings_restore_defaults",
    description=SYNTHETIC_NOTICE,
)
def restore_defaults(db: DbSession, payload: RestoreDefaultsIn) -> dict[str, Any]:
    return SettingsService(db).restore_defaults(payload.categories, payload.confirm)


@router.get(
    "/export",
    response_model=dict[str, Any],
    operation_id="settings_export_get",
    description=SYNTHETIC_NOTICE,
)
def export_settings(
    db: DbSession,
    categories: Annotated[list[str] | None, Query()] = None,
) -> dict[str, Any]:
    payload = ExportIn(categories=categories) if categories is not None else ExportIn()
    return SettingsService(db).export(payload.categories)


@router.post(
    "/export",
    response_model=dict[str, Any],
    operation_id="settings_export_post",
    description=SYNTHETIC_NOTICE,
)
def export_settings_post(db: DbSession, payload: ExportIn) -> dict[str, Any]:
    return SettingsService(db).export(payload.categories)


@router.get(
    "/activity",
    response_model=dict[str, Any],
    operation_id="settings_activity",
    description=SYNTHETIC_NOTICE,
)
def settings_activity(
    db: DbSession,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=200),
    category: str | None = Query(default=None, max_length=40),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
) -> dict[str, Any]:
    return SettingsService(db).activity(
        page=page,
        page_size=page_size,
        category=category,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/activity/{change_id}",
    response_model=dict[str, Any],
    operation_id="settings_activity_detail",
    description=SYNTHETIC_NOTICE,
)
def settings_activity_detail(db: DbSession, change_id: str) -> dict[str, Any]:
    return SettingsService(db).activity_detail(change_id)


@router.get(
    "/system-health",
    response_model=dict[str, Any],
    operation_id="settings_system_health",
    description=SYNTHETIC_NOTICE,
)
def system_health(db: DbSession) -> dict[str, Any]:
    return SettingsService(db).system_health()


@router.get(
    "/data-summary",
    response_model=dict[str, Any],
    operation_id="settings_data_summary",
    description=SYNTHETIC_NOTICE,
)
def data_summary(db: DbSession) -> dict[str, Any]:
    return SettingsService(db).data_summary()


@router.get(
    "/diagnostics",
    response_model=dict[str, Any],
    operation_id="settings_diagnostics",
    description=SYNTHETIC_NOTICE,
)
def diagnostics(db: DbSession) -> dict[str, Any]:
    return SettingsService(db).diagnostics()


@router.get(
    "/model-management",
    response_model=dict[str, Any],
    operation_id="settings_model_management",
    description=SYNTHETIC_NOTICE,
)
def model_management(db: DbSession) -> dict[str, Any]:
    return SettingsService(db).model_management()


@router.post(
    "/model-management/train",
    response_model=dict[str, Any],
    operation_id="settings_model_training",
    description=SYNTHETIC_NOTICE,
)
def train_model(
    background_tasks: BackgroundTasks,
    db: DbSession,
    payload: ModelTrainIn,
    _: LocalControl,
) -> dict[str, Any]:
    return SettingsService(db).queue_model_training(background_tasks, payload.limit_records)


@router.post(
    "/model-management/{metadata_id}/activate",
    response_model=dict[str, Any],
    operation_id="settings_model_activate",
    description=SYNTHETIC_NOTICE,
)
def activate_model(
    db: DbSession,
    metadata_id: str,
    payload: ConfirmIn,
    _: LocalControl,
) -> dict[str, Any]:
    return SettingsService(db).activate_model(metadata_id)


@router.post(
    "/model-management/{metadata_id}/restore",
    response_model=dict[str, Any],
    operation_id="settings_model_restore",
    description=SYNTHETIC_NOTICE,
)
def restore_model(
    db: DbSession,
    metadata_id: str,
    payload: ConfirmIn,
    _: LocalControl,
) -> dict[str, Any]:
    return SettingsService(db).restore_model(metadata_id)


@router.patch(
    "/{category}",
    response_model=dict[str, Any],
    operation_id="settings_patch_category",
    description=SYNTHETIC_NOTICE,
)
def patch_settings(db: DbSession, category: str, body: dict[str, Any]) -> dict[str, Any]:
    model = PATCH_MODELS.get(category)
    if model is None:
        raise not_found("Settings category", category)
    try:
        raw = model.model_validate(body).model_dump(exclude_none=True)
    except ValidationError as exc:
        raise _validation_error(exc) from exc
    return SettingsService(db).patch(category, raw)


@router.get(
    "/{category}",
    response_model=dict[str, Any],
    operation_id="settings_category",
    description=SYNTHETIC_NOTICE,
)
def settings_category(db: DbSession, category: str) -> dict[str, Any]:
    return SettingsService(db).category(category)
