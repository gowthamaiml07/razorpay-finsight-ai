from app.core.config import settings
from app.schemas.health import ConfigResponse, HealthResponse
from app.services.health import get_config_payload, get_health_payload
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return get_health_payload()


@router.get("/config", response_model=ConfigResponse)
def config() -> ConfigResponse:
    return get_config_payload()


@router.get("/settings-check")
def settings_check() -> dict[str, object]:
    return {
        "api_version": settings.api_version,
        "cors_origins": settings.cors_origins,
    }
