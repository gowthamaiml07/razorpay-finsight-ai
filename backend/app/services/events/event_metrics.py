import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any

MAX_LATENCY_SAMPLES = 200


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def summarize_samples(samples: deque[float] | list[float]) -> dict[str, Any]:
    if not samples:
        return {"count": 0, "min": None, "max": None, "avg": None, "p50": None, "p95": None, "last": None}
    ordered = sorted(samples)
    count = len(ordered)
    return {
        "count": count,
        "min": round(ordered[0], 6),
        "max": round(ordered[-1], 6),
        "avg": round(sum(ordered) / count, 6),
        "p50": round(ordered[(count - 1) // 2], 6),
        "p95": round(ordered[min(count - 1, int(count * 0.95))], 6),
        "last": round(samples[-1], 6),
    }


class EventMetrics:
    def __init__(self, max_samples: int = MAX_LATENCY_SAMPLES) -> None:
        self._lock = threading.Lock()
        self._max_samples = max_samples
        self._events_published_total = 0
        self._events_delivered_total = 0
        self._replay_requests_total = 0
        self._replayed_events_total = 0
        self._connections_active = 0
        self._connections_total = 0
        self._connections_rejected_total = 0
        self._connections_dropped_total = 0
        self._setup_samples: deque[float] = deque(maxlen=max_samples)
        self._publish_samples: deque[float] = deque(maxlen=max_samples)
        self._heartbeat_samples: deque[float] = deque(maxlen=max_samples)
        self._last_heartbeat_at: datetime | None = None
        self._last_published_at: datetime | None = None
        self._last_publish_latency_seconds: float | None = None
        self._last_heartbeat_latency_seconds: float | None = None

    def record_published(self, count: int = 1, latency_seconds: float | None = None) -> None:
        with self._lock:
            self._events_published_total += max(0, count)
            if latency_seconds is not None:
                value = max(0.0, float(latency_seconds))
                self._publish_samples.append(value)
                self._last_publish_latency_seconds = round(value, 6)

    def record_delivered(self, count: int = 1) -> None:
        with self._lock:
            self._events_delivered_total += max(0, count)

    def record_replay_request(self) -> None:
        with self._lock:
            self._replay_requests_total += 1

    def record_replayed(self, count: int = 1) -> None:
        with self._lock:
            self._replayed_events_total += max(0, count)

    def record_connection_opened(self, setup_seconds: float | None = None) -> None:
        with self._lock:
            self._connections_active += 1
            self._connections_total += 1
            if setup_seconds is not None:
                self._setup_samples.append(max(0.0, float(setup_seconds)))

    def record_connection_closed(self) -> None:
        with self._lock:
            self._connections_active = max(0, self._connections_active - 1)

    def record_connection_rejected(self) -> None:
        with self._lock:
            self._connections_rejected_total += 1

    def record_connection_dropped(self) -> None:
        with self._lock:
            self._connections_dropped_total += 1

    def record_heartbeat(self, latency_seconds: float = 0.0) -> None:
        with self._lock:
            value = max(0.0, float(latency_seconds))
            self._heartbeat_samples.append(value)
            self._last_heartbeat_at = utcnow()
            self._last_heartbeat_latency_seconds = round(value, 6)

    def set_last_published(self, sequence: int, published_at: datetime | None = None) -> None:
        with self._lock:
            if published_at is not None:
                self._last_published_at = published_at

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "events_published_total": self._events_published_total,
                "events_delivered_total": self._events_delivered_total,
                "replay_requests_total": self._replay_requests_total,
                "replayed_events_total": self._replayed_events_total,
                "connections_active": self._connections_active,
                "connections_total": self._connections_total,
                "connections_rejected_total": self._connections_rejected_total,
                "connections_dropped_total": self._connections_dropped_total,
                "connection_setup_seconds": summarize_samples(self._setup_samples),
                "publish_latency_seconds": summarize_samples(self._publish_samples),
                "heartbeat_latency_seconds": summarize_samples(self._heartbeat_samples),
                "last_heartbeat_at": self._last_heartbeat_at,
                "last_published_at": self._last_published_at,
                "last_publish_latency_seconds": self._last_publish_latency_seconds,
                "last_heartbeat_latency_seconds": self._last_heartbeat_latency_seconds,
            }

    def reset(self) -> None:
        self.__init__(max_samples=self._max_samples)


event_metrics = EventMetrics()
