from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median

from app.services.dashboard import change_bps, safe_bps


@dataclass(frozen=True)
class BaselineWindow:
    start: datetime
    end: datetime
    label: str


def median_paise(values: list[int]) -> int:
    clean = [int(value) for value in values if value is not None]
    if not clean:
        return 0
    return int(median(clean))


def absolute_deviations(values: list[int], center: int | None = None) -> list[int]:
    clean = [int(value) for value in values if value is not None]
    if not clean:
        return []
    baseline = median_paise(clean) if center is None else int(center)
    return [abs(value - baseline) for value in clean]


def mad_paise(values: list[int]) -> int:
    return median_paise(absolute_deviations(values))


def iqr_paise(values: list[int]) -> tuple[int, int, int]:
    clean = sorted(int(value) for value in values if value is not None)
    if not clean:
        return 0, 0, 0
    first = median_paise(clean[: max(1, len(clean) // 2)])
    second = median_paise(clean[(len(clean) + 1) // 2 :]) if len(clean) > 1 else clean[0]
    return first, second, second - first


def robust_z_score(value: int, baseline: list[int]) -> float:
    clean = [int(item) for item in baseline if item is not None]
    if len(clean) < 3:
        return 0.0
    center = median_paise(clean)
    scale = mad_paise(clean)
    if scale == 0:
        q1, q3, spread = iqr_paise(clean)
        center = (q1 + q3) // 2
        scale = (spread * 3) // 4
    if scale == 0:
        return 0.0
    return (int(value) - center) / (1.4826 * scale)


def score_quantile(scores: list[float], quantile: float) -> float:
    if not scores:
        return 0.0
    ordered = sorted(float(score) for score in scores)
    bounded = min(max(float(quantile), 0.0), 1.0)
    index = min(len(ordered) - 1, max(0, int(bounded * (len(ordered) - 1))))
    return ordered[index]


def baseline_windows(end: datetime, window: str, count: int = 6) -> list[BaselineWindow]:
    span = window_span(window)
    return [
        BaselineWindow(
            start=end - span * (offset + 1),
            end=end - span * offset,
            label=f"previous-{offset + 1}",
        )
        for offset in reversed(range(max(0, count)))
    ]


def window_span(window: str) -> timedelta:
    if window.endswith("h"):
        return timedelta(hours=int(window[:-1]))
    if window.endswith("d"):
        return timedelta(days=int(window[:-1]))
    raise ValueError(f"Unsupported evaluation window: {window}")


def normalize_partial_period(value: int, elapsed_seconds: int, total_seconds: int) -> int:
    if total_seconds <= 0 or elapsed_seconds <= 0:
        return int(value)
    return (int(value) * int(total_seconds)) // int(elapsed_seconds)


def compare_value(
    value: int,
    baseline: int,
    operator: str,
    threshold_value: int,
    threshold_bps: int | None,
    unit: str = "paise",
) -> bool:
    if threshold_bps is not None and baseline > 0:
        delta = change_bps(value, baseline, "bps" if unit == "bps" else "paise")
        return _compare(delta, -threshold_bps if operator in {"lt", "lte"} else threshold_bps, operator)
    return _compare(value, threshold_value, operator)


def _compare(value: int, threshold: int, operator: str) -> bool:
    if operator == "gt":
        return value > threshold
    if operator == "gte":
        return value >= threshold
    if operator == "lt":
        return value < threshold
    if operator == "lte":
        return value <= threshold
    if operator == "eq":
        return value == threshold
    return False


__all__ = [
    "BaselineWindow",
    "absolute_deviations",
    "baseline_windows",
    "change_bps",
    "compare_value",
    "iqr_paise",
    "mad_paise",
    "median_paise",
    "normalize_partial_period",
    "robust_z_score",
    "safe_bps",
    "score_quantile",
    "window_span",
]
