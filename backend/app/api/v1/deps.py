from datetime import datetime
from typing import Annotated, Literal

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import PaymentMethod
from app.core.errors import APIError
from app.db.session import get_db
from app.schemas.financial import CollectionQuery

DbSession = Annotated[Session, Depends(get_db)]

LOCAL_SIMULATION_HOSTS = {"127.0.0.1", "::1", "testclient"}


def require_local_simulation_control(request: Request) -> None:
    host = request.client.host if request.client else ""
    environment = settings.environment.lower()
    mode = settings.simulation_mode.lower()
    allowed_environment = environment == "development" or mode == "development"
    if host not in LOCAL_SIMULATION_HOSTS or not allowed_environment:
        raise APIError(
            403,
            "simulation_control_forbidden",
            "Simulation controls are available only from local development clients.",
        )


def collection_query(
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=50, ge=1, le=200),
    search: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=60),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    payment_method: PaymentMethod | None = Query(default=None),
    sort_by: str = Query(default="created_at", max_length=60),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
) -> CollectionQuery:
    return CollectionQuery(
        page=page,
        page_size=page_size,
        search=search,
        status=status,
        start_date=start_date,
        end_date=end_date,
        payment_method=payment_method,
        sort_by=sort_by,
        sort_order=sort_order,
    )
