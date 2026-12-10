from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.v1.deps import DbSession
from app.core.config import settings
from app.db.session import pool_status, probe_database
from app.schemas.financial import DatabaseHealthOut

router = APIRouter(tags=["database"])


@router.get("/health/database", response_model=DatabaseHealthOut)
def database_health(db: DbSession) -> DatabaseHealthOut:
    started = datetime.now(timezone.utc)
    result, checked_database = probe_database()
    elapsed = datetime.now(timezone.utc) - started
    pool = pool_status()
    return DatabaseHealthOut(
        status="ok" if result == 1 else "unavailable",
        database=settings.sanitized_database_target()["database"],
        checked_database=checked_database,
        ready=result == 1,
        checked_at=started,
        latency_ms=int(elapsed.total_seconds() * 1000),
        pool_size=int(pool["pool_size"]),
    )
