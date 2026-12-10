from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

SYNTHETIC_NOTICE = (
    "Synthetic financial data. Settings and simulation controls are local demonstrations "
    "and do not create real payments, refunds, settlements, tax filings or external notifications."
)
DETECTION_INDEPENDENT_NOTICE = (
    "Notification preferences affect display only; financial anomaly detection and alert "
    "creation remain active."
)
MODEL_THRESHOLD_NOTE = "Anomaly scores are not fraud probabilities."
DARK_THEME_REASON = (
    "Dark theme is not enabled because not all financial modules have verified dark tokens."
)

CATEGORIES = (
    "general",
    "merchant",
    "appearance",
    "financial",
    "notifications",
    "reports",
    "anomaly-detection",
)
NOTIFICATION_CATEGORIES = (
    "payments",
    "settlements",
    "refunds",
    "invoices",
    "tax",
    "reporting",
    "integrity",
    "anomaly",
)
ANOMALY_CATEGORIES = NOTIFICATION_CATEGORIES

GENERAL_DEFAULTS: dict[str, Any] = {
    "landing_page": "/dashboard",
    "date_range": "30d",
    "page_size": 25,
    "chart_aggregation": "auto",
    "report_export_format": "csv",
    "comparison_period": "previous_period",
    "notification_display": "toast",
    "table_density": "comfortable",
    "sidebar_expanded": True,
    "preferred_financial_period": "Apr-Mar",
}

APPEARANCE_DEFAULTS: dict[str, Any] = {
    "theme": "light",
    "available_themes": ["light"],
    "theme_unavailable_reason": DARK_THEME_REASON,
    "compact_layout": False,
    "reduced_motion": False,
    "sidebar": "expanded",
    "table_density": "comfortable",
}

FINANCIAL_DEFAULTS: dict[str, Any] = {
    "currency": "INR",
    "digit_grouping": "indian",
    "amount_format": "full",
    "date_format": "DD MMM YYYY",
    "time_format": "12h",
    "financial_year": "Apr-Mar",
    "percentage_precision": 1,
    "negative_amount_format": "minus",
    "timezone": "Asia/Kolkata",
}

NOTIFICATION_DEFAULTS: dict[str, Any] = {
    "in_app_enabled": True,
    "categories": {category: True for category in NOTIFICATION_CATEGORIES},
    "minimum_severity": "info",
    "group_similar": False,
    "unread_only": False,
    "quiet_hours": {"enabled": False, "start": "22:00", "end": "08:00"},
    "detection_independent_notice": DETECTION_INDEPENDENT_NOTICE,
}

REPORT_DEFAULTS: dict[str, Any] = {
    "default_template_id": "settlement_summary",
    "default_export_format": "csv",
    "default_period": "30d",
    "comparison": False,
    "retention_days": 90,
}

ANOMALY_DEFAULTS: dict[str, Any] = {
    "enabled_categories": list(ANOMALY_CATEGORIES),
    "statistical_window_days": 30,
    "min_sample_size": 5,
    "evaluation_interval_minutes": 15,
    "detection_cooldown_minutes": 60,
    "include_ml": True,
    "model_threshold_note": MODEL_THRESHOLD_NOTE,
}

STRICT_INPUT = ConfigDict(extra="forbid")


class StrictInput(BaseModel):
    model_config = STRICT_INPUT


DateRange = Literal[
    "today", "yesterday", "7d", "30d", "90d", "12m",
    "current_month", "previous_month", "current_quarter", "current_fy",
]
ExportFormat = Literal["csv", "xlsx", "pdf"]


class GeneralPreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    landing_page: Literal["/dashboard", "/transactions", "/settlements", "/invoices", "/reports"] | None = None
    date_range: DateRange | None = None
    page_size: int | None = Field(default=None, ge=5, le=200)
    chart_aggregation: Literal["auto", "day", "week", "month"] | None = None
    report_export_format: ExportFormat | None = None
    comparison_period: Literal["previous_period", "none"] | None = None
    notification_display: Literal["toast", "inline", "none"] | None = None
    table_density: Literal["comfortable", "compact"] | None = None
    sidebar_expanded: bool | None = None
    preferred_financial_period: Literal["Apr-Mar", "Jan-Dec"] | None = None


class AppearancePreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    theme: Literal["light"] | None = None
    compact_layout: bool | None = None
    reduced_motion: bool | None = None
    sidebar: Literal["expanded", "collapsed"] | None = None
    table_density: Literal["comfortable", "compact"] | None = None


class FinancialPreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    currency: Literal["INR"] | None = None
    digit_grouping: Literal["indian"] | None = None
    amount_format: Literal["full", "compact"] | None = None
    date_format: Literal["DD MMM YYYY", "DD/MM/YYYY", "YYYY-MM-DD"] | None = None
    time_format: Literal["12h", "24h"] | None = None
    financial_year: Literal["Apr-Mar", "Jan-Dec"] | None = None
    percentage_precision: int | None = Field(default=None, ge=0, le=4)
    negative_amount_format: Literal["minus", "parentheses"] | None = None
    timezone: Literal["Asia/Kolkata"] | None = None


class QuietHoursIn(StrictInput):
    enabled: bool | None = None
    start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class NotificationCategoriesIn(StrictInput):
    payments: bool | None = None
    settlements: bool | None = None
    refunds: bool | None = None
    invoices: bool | None = None
    tax: bool | None = None
    reporting: bool | None = None
    integrity: bool | None = None
    anomaly: bool | None = None


class NotificationPreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    in_app_enabled: bool | None = None
    categories: NotificationCategoriesIn | None = None
    minimum_severity: Literal["critical", "high", "medium", "low", "info"] | None = None
    group_similar: bool | None = None
    unread_only: bool | None = None
    quiet_hours: QuietHoursIn | None = None


class ReportPreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    default_template_id: str | None = Field(default=None, min_length=1, max_length=80)
    default_export_format: ExportFormat | None = None
    default_period: DateRange | None = None
    comparison: bool | None = None
    retention_days: int | None = Field(default=None, ge=7, le=365)


class AnomalyPreferencesIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    enabled_categories: list[Literal["payments", "settlements", "refunds", "invoices", "tax", "reporting", "integrity", "anomaly"]] | None = None
    statistical_window_days: int | None = Field(default=None, ge=7, le=180)
    min_sample_size: int | None = Field(default=None, ge=1, le=100)
    evaluation_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    detection_cooldown_minutes: int | None = Field(default=None, ge=0, le=1440)
    include_ml: bool | None = None


class MerchantPatchIn(StrictInput):
    expected_version: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    business_name: str | None = Field(default=None, min_length=1, max_length=200)
    business_category: str | None = Field(default=None, min_length=1, max_length=80)
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    currency: Literal["INR"] | None = None
    timezone: Literal["Asia/Kolkata"] | None = None


class RestoreDefaultsIn(StrictInput):
    categories: list[Literal["general", "appearance", "financial", "notifications", "reports", "anomaly-detection"]] = Field(
        min_length=1
    )
    confirm: Literal[True]


class ConfirmIn(StrictInput):
    confirm: Literal[True]


class ModelTrainIn(StrictInput):
    limit_records: int = Field(default=5000, ge=100, le=50_000)
    confirm: Literal[True]


class ExportIn(StrictInput):
    categories: list[Literal["general", "appearance", "financial", "notifications", "reports", "anomaly-detection"]] | None = None


class ActivityFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=25, ge=1, le=200)
    category: str | None = Field(default=None, max_length=40)
    start_date: datetime | None = None
    end_date: datetime | None = None


def merge_preferences(defaults: dict[str, Any], stored: dict[str, Any] | None, patch: dict[str, Any] | None = None) -> dict[str, Any]:
    result = {key: _clone(value) for key, value in defaults.items()}
    for source in (stored or {}, patch or {}):
        for key, value in source.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                nested = dict(result[key])
                for nested_key, nested_value in value.items():
                    if (
                        nested_key in nested
                        and isinstance(nested[nested_key], dict)
                        and isinstance(nested_value, dict)
                    ):
                        nested[nested_key] = {**nested[nested_key], **_clone(nested_value)}
                    else:
                        nested[nested_key] = _clone(nested_value)
                result[key] = nested
            else:
                result[key] = _clone(value)
    return result


def _clone(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _clone(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clone(item) for item in value]
    return value


def changed_fields(before: dict[str, Any], after: dict[str, Any], prefix: str = "") -> list[tuple[str, Any, Any]]:
    changes: list[tuple[str, Any, Any]] = []
    for key in sorted(set(before) | set(after)):
        old = before.get(key)
        new = after.get(key)
        field = f"{prefix}.{key}" if prefix else key
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            changes.extend(changed_fields(old, new, field))
        else:
            changes.append((field, old, new))
    return changes


def is_quiet_hours(preferences: dict[str, Any], moment: datetime) -> bool:
    quiet = preferences.get("quiet_hours") or {}
    if not quiet.get("enabled"):
        return False
    start = str(quiet.get("start") or "")
    end = str(quiet.get("end") or "")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", start) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", end):
        return False
    local = moment.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M")
    if start <= end:
        return start <= local < end
    return local >= start or local < end
