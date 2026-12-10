from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.errors import APIError
from app.services.financial import utcnow

IST = ZoneInfo("Asia/Kolkata")
MAX_RANGE_DAYS = 2000

RANGE_PRESETS = (
    "today",
    "yesterday",
    "7d",
    "30d",
    "90d",
    "12m",
    "this_month",
    "previous_month",
    "current_quarter",
    "previous_quarter",
    "current_fy",
    "previous_fy",
    "custom",
)
DATE_BASES = (
    "captured_at",
    "created_at",
    "settlement_date",
    "actual_payout_at",
    "initiated_at",
    "processed_at",
    "issued_at",
    "due_at",
    "tax_period",
)
GROUPINGS = ("none", "day", "week", "month", "quarter", "year", "payment_method", "financial_status", "customer_reference", "tax_category")


@dataclass(frozen=True)
class ReportWindow:
    key: str
    label: str
    start: datetime
    end: datetime
    previous_start: datetime
    previous_end: datetime
    financial_year: str | None = None
    quarter: str | None = None

    def as_dict(self) -> dict[str, str]:
        return {
            "key": self.key,
            "label": self.label,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "previous_start": self.previous_start.isoformat(),
            "previous_end": self.previous_end.isoformat(),
            "timezone": "Asia/Kolkata",
            "interval": "[start, end)",
        }


def _ist(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST)
    return value.astimezone(IST)


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _ist_midnight(moment: datetime) -> datetime:
    local = _ist(moment)
    return datetime(local.year, local.month, local.day, tzinfo=IST)


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + month - 1 + delta
    return total // 12, total % 12 + 1


def financial_year_for(moment: datetime) -> str:
    local = _ist(moment)
    start_year = local.year if local.month >= 4 else local.year - 1
    return f"FY{start_year}-{str(start_year + 1)[-2:]}"


def financial_year_bounds(financial_year: str) -> tuple[datetime, datetime]:
    cleaned = financial_year.strip().upper().replace("/", "-")
    if not cleaned.startswith("FY") or "-" not in cleaned:
        raise APIError(400, "invalid_financial_year", "Financial year must use FYYYYY-YY format.", {"financial_year": financial_year})
    try:
        start_year = int(cleaned[2:].split("-")[0])
    except ValueError as exc:
        raise APIError(400, "invalid_financial_year", "Financial year must use FYYYYY-YY format.", {"financial_year": financial_year}) from exc
    if start_year < 2000 or start_year > 2100:
        raise APIError(400, "invalid_financial_year", "Financial year is outside the supported range.", {"financial_year": financial_year})
    start = datetime(start_year, 4, 1, tzinfo=IST).astimezone(timezone.utc)
    end = datetime(start_year + 1, 4, 1, tzinfo=IST).astimezone(timezone.utc)
    return start, end


def quarter_bounds(financial_year: str, quarter: str) -> tuple[datetime, datetime]:
    if quarter not in {"Q1", "Q2", "Q3", "Q4"}:
        raise APIError(400, "invalid_quarter", "Quarter must be Q1, Q2, Q3 or Q4.", {"quarter": quarter})
    fy_start, fy_end = financial_year_bounds(financial_year)
    local_start = _ist(fy_start)
    offsets = (0, 3, 6, 9)
    month_offset = offsets[int(quarter[1]) - 1]
    year, month = _shift_month(local_start.year, local_start.month, month_offset)
    start = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)
    year, month = _shift_month(local_start.year, local_start.month, month_offset + 3)
    end = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)
    return start, min(end, fy_end)


def _comparable(start: datetime, end: datetime, key: str) -> tuple[datetime, datetime]:
    if key in {"current_fy", "previous_fy"}:
        local_start = _ist(start)
        local_end = _ist(end)
        return (
            datetime(local_start.year - 1, local_start.month, local_start.day, tzinfo=IST).astimezone(timezone.utc),
            datetime(local_end.year - 1, local_end.month, local_end.day, tzinfo=IST).astimezone(timezone.utc),
        )
    if key in {"current_quarter", "previous_quarter"}:
        local_start, local_end = _ist(start), _ist(end)
        year, month = _shift_month(local_start.year, local_start.month, -3)
        prev_start = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)
        return prev_start, prev_start + (end - start)
    span = end - start
    return start - span, start


def _previous_quarter_bounds(now: datetime) -> tuple[datetime, datetime]:
    local = _ist(now)
    current_fy = financial_year_for(now)
    quarter = ((local.month - 4) // 3) + 1
    quarter = quarter if 1 <= quarter <= 4 else 4
    if quarter == 1:
        year, month = _shift_month(local.year, local.month, -3)
        prev_fy = financial_year_for(datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc))
        return quarter_bounds(prev_fy, "Q4")
    return quarter_bounds(current_fy, f"Q{quarter - 1}")


def resolve_period(config: dict[str, Any], now: datetime | None = None) -> ReportWindow:
    moment = now or utcnow()
    range_key = config.get("range_key")
    start_date = config.get("start_date")
    end_date = config.get("end_date")
    financial_year = config.get("financial_year")
    quarter = config.get("quarter")

    if financial_year:
        if quarter:
            start, end = quarter_bounds(str(financial_year), str(quarter))
            label = f"{quarter} {financial_year}"
            key = "financial_quarter"
        else:
            start, end = financial_year_bounds(str(financial_year))
            label = str(financial_year)
            key = "financial_year"
        if range_key is not None or start_date or end_date:
            raise APIError(400, "invalid_range", "Financial-year periods cannot be combined with date ranges.")
        previous_start, previous_end = _comparable(start, end, key)
        return ReportWindow(key, label, start, end, previous_start, previous_end, str(financial_year), str(quarter) if quarter else None)

    if range_key is not None and range_key not in RANGE_PRESETS:
        raise APIError(400, "invalid_range", "Unsupported report range.", {"range": range_key})

    if range_key == "custom" or (range_key is None and (start_date or end_date)):
        if not start_date or not end_date:
            raise APIError(400, "invalid_range", "Custom ranges require both start_date and end_date.")
        if isinstance(start_date, datetime):
            start_date = start_date.date()
        if isinstance(end_date, datetime):
            end_date = end_date.date()
        if isinstance(start_date, str):
            try:
                start_date = date.fromisoformat(start_date)
            except ValueError as exc:
                raise APIError(400, "invalid_range", "start_date must use YYYY-MM-DD format.") from exc
        if isinstance(end_date, str):
            try:
                end_date = date.fromisoformat(end_date)
            except ValueError as exc:
                raise APIError(400, "invalid_range", "end_date must use YYYY-MM-DD format.") from exc
        if not isinstance(start_date, date) or not isinstance(end_date, date):
            raise APIError(400, "invalid_range", "Custom dates must be YYYY-MM-DD values.")
        start = datetime.combine(start_date, time.min, tzinfo=IST).astimezone(timezone.utc)
        end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=IST).astimezone(timezone.utc)
        if start >= end:
            raise APIError(400, "invalid_range", "start_date must be before end_date.")
        if (end - start).days > MAX_RANGE_DAYS:
            raise APIError(400, "invalid_range", f"Custom report range cannot exceed {MAX_RANGE_DAYS} days.")
        if quarter:
            raise APIError(400, "invalid_range", "A quarter cannot be combined with a custom range.")
        previous_start, previous_end = _comparable(start, end, "custom")
        return ReportWindow("custom", f"{start_date.isoformat()} to {end_date.isoformat()}", start, end, previous_start, previous_end, financial_year_for(start), str(quarter) if quarter else None)

    if range_key is None:
        range_key = "30d"
    local_midnight = _ist_midnight(moment)
    local = _ist(moment)
    if range_key == "today":
        start, end = local_midnight.astimezone(timezone.utc), moment
    elif range_key == "yesterday":
        start = (local_midnight - timedelta(days=1)).astimezone(timezone.utc)
        end = local_midnight.astimezone(timezone.utc)
    elif range_key in {"7d", "30d", "90d"}:
        start = (local_midnight - timedelta(days=int(range_key[:-1]) - 1)).astimezone(timezone.utc)
        end = moment
    elif range_key == "12m":
        start = (local_midnight - timedelta(days=364)).astimezone(timezone.utc)
        end = moment
    elif range_key == "this_month":
        start = datetime(local.year, local.month, 1, tzinfo=IST).astimezone(timezone.utc)
        end = moment
    elif range_key == "previous_month":
        year, month = _shift_month(local.year, local.month, -1)
        start = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc)
        end = datetime(local.year, local.month, 1, tzinfo=IST).astimezone(timezone.utc)
    elif range_key in {"current_quarter", "previous_quarter"}:
        current_fy = financial_year_for(moment)
        quarter_number = ((local.month - 4) // 3) + 1
        quarter_number = quarter_number if 1 <= quarter_number <= 4 else 4
        if range_key == "current_quarter":
            start, end = quarter_bounds(current_fy, f"Q{quarter_number}")
            end = min(moment, end)
            label = f"Q{quarter_number} {current_fy}"
        else:
            start, end = _previous_quarter_bounds(moment)
            label = f"Previous quarter ({financial_year_for(start)})"
        previous_start, previous_end = _comparable(start, end, range_key)
        return ReportWindow(range_key, label, start, end, previous_start, previous_end, financial_year_for(start), f"Q{quarter_number}" if range_key == "current_quarter" else None)
    elif range_key in {"current_fy", "previous_fy"}:
        fy = financial_year_for(moment)
        if range_key == "previous_fy":
            fy = f"FY{int(fy[2:6]) - 1}-{str(int(fy[2:6]))[-2:]}"
        start, end = financial_year_bounds(fy)
        end = min(moment, end) if range_key == "current_fy" else end
        label = fy
        previous_start, previous_end = _comparable(start, end, range_key)
        return ReportWindow(range_key, label, start, end, previous_start, previous_end, fy, None)
    else:
        raise APIError(400, "invalid_range", "Unsupported report range.", {"range": range_key})

    label = {
        "today": "Today",
        "yesterday": "Yesterday",
        "7d": "Last 7 days",
        "30d": "Last 30 days",
        "90d": "Last 90 days",
        "12m": "Last 12 months",
        "this_month": "This month",
        "previous_month": "Previous month",
    }[range_key]
    previous_start, previous_end = _comparable(start, end, range_key)
    return ReportWindow(range_key, label, start, end, previous_start, previous_end, financial_year_for(start), None)


def bucket_key(moment: datetime | None, grouping: str) -> str:
    if moment is None:
        return "Not recorded"
    local = _ist(moment)
    if grouping == "day":
        return local.date().isoformat()
    if grouping == "week":
        monday = local.date() - timedelta(days=local.weekday())
        return f"Week of {monday.isoformat()}"
    if grouping == "month":
        return local.strftime("%Y-%m")
    if grouping == "quarter":
        return f"Q{((local.month - 1) // 3) + 1} {financial_year_for(moment)}"
    if grouping == "year":
        return financial_year_for(moment)
    return "All periods"
