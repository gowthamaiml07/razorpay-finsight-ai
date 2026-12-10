from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query

from app.api.v1.deps import DbSession
from app.schemas.financial import DashboardActivityOut, DashboardOverviewOut, DashboardSummaryOut
from app.services.dashboard import DashboardService, resolve_range

router = APIRouter(tags=["dashboard"])

DateRangeQuery = Annotated[
    Literal["today", "7d", "30d", "90d", "365d"] | None,
    Query(description="Named reporting range; overrides period_days."),
]
OverviewRangeQuery = Annotated[
    Literal[
        "today",
        "yesterday",
        "7d",
        "30d",
        "90d",
        "365d",
        "this_month",
        "last_month",
        "custom",
    ]
    | None,
    Query(description="Reporting range for the dashboard overview."),
]
OverviewGranularityQuery = Annotated[
    Literal["auto", "hour", "day", "week", "month"],
    Query(description="Trend bucket size; auto selects from the selected range."),
]


def _period(range_key: str | None, period_days: int) -> tuple[int, str | None]:
    return resolve_range(range_key, period_days)


@router.get("/dashboard/overview", response_model=DashboardOverviewOut)
def dashboard_overview(
    db: DbSession,
    range: OverviewRangeQuery = None,
    start_date: datetime | None = Query(default=None, description="Custom range start (ISO datetime)."),
    end_date: datetime | None = Query(default=None, description="Custom range end (ISO datetime)."),
    granularity: OverviewGranularityQuery = "auto",
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
) -> DashboardOverviewOut:
    return DashboardService(db).overview(range, start_date, end_date, granularity, limit)


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(
    db: DbSession,
    period_days: Annotated[int, Query(ge=1, le=365)] = 30,
    range: DateRangeQuery = None,
) -> DashboardSummaryOut:
    days, key = _period(range, period_days)
    return DashboardService(db).summary(days, key)


@router.get("/dashboard/activity", response_model=DashboardActivityOut)
def dashboard_activity(
    db: DbSession,
    period_days: Annotated[int, Query(ge=1, le=365)] = 30,
    range: DateRangeQuery = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
) -> DashboardActivityOut:
    days, key = _period(range, period_days)
    return DashboardService(db).activity(days, limit, key)
