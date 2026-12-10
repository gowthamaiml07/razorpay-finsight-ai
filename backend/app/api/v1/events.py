from typing import Annotated

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import StreamingResponse

from app.core import tenant_context
from app.api.v1.deps import DbSession
from app.core.config import settings
from app.db.session import engine
from app.schemas.events import EventStreamMetrics, EventStreamStatus, RecentEventsResponse
from app.services.events import event_dispatcher, event_metrics, event_repository, event_serializer, event_stream
from app.services.simulation import simulation_manager

router = APIRouter(prefix="/events", tags=["realtime"])


def _db_pool_status() -> dict[str, int]:
    pool = getattr(engine, "pool", None)
    if pool is None or not hasattr(pool, "size"):
        return {"pool_size": 0}
    return {
        "size": int(pool.size()),
        "checked_in": int(pool.checkedin()) if hasattr(pool, "checkedin") else 0,
        "checked_out": int(pool.checkedout()) if hasattr(pool, "checkedout") else 0,
        "overflow": int(pool.overflow()) if hasattr(pool, "overflow") else 0,
    }


@router.get("/stream", response_model=None)
async def stream_events(
    request: Request,
    cursor: Annotated[int | None, Query(ge=0)] = None,
    event_type: Annotated[str | None, Query(max_length=64)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    merchant_id = tenant_context.get_merchant_id()
    generator = event_stream(request, cursor, event_type, last_event_id, merchant_id)
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/recent", response_model=RecentEventsResponse)
def recent_events(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: Annotated[int, Query(ge=0)] = 0,
    event_type: Annotated[str | None, Query(max_length=64)] = None,
) -> RecentEventsResponse:
    result = event_repository.fetch_recent(db, tenant_context.get_merchant_id(), limit, cursor, event_type)
    result["items"] = event_serializer.serialize_many(result["items"])
    return RecentEventsResponse.model_validate(result)


@router.get("/status", response_model=EventStreamStatus)
def stream_status(db: DbSession) -> EventStreamStatus:
    publication = event_repository.get_publication_status(db, tenant_context.get_merchant_id())
    simulation = simulation_manager.status(db)
    return EventStreamStatus.model_validate(
        {
            "enabled": settings.sse_enabled,
            "transport": "sse",
            "merchant_id": tenant_context.get_merchant_id(),
            "last_published_sequence": publication["last_published_sequence"],
            "last_published_at": publication["last_published_at"],
            "active_connections": event_dispatcher.active_connections,
            "max_connections": settings.sse_max_connections,
            "simulation_status": simulation["status"],
            "data_mode": "synthetic",
        }
    )


@router.get("/metrics", response_model=EventStreamMetrics)
def stream_metrics(db: DbSession) -> EventStreamMetrics:
    publication = event_repository.get_publication_stats(db, tenant_context.get_merchant_id())
    snapshot = event_metrics.snapshot()
    snapshot["events_published_total"] = max(
        int(snapshot["events_published_total"]), int(publication["total_published"])
    )
    snapshot["events_pending_total"] = int(publication["pending_publications"])
    snapshot["published_by_type"] = publication["published_by_type"]
    snapshot["db_pool"] = _db_pool_status()
    return EventStreamMetrics.model_validate(snapshot)
