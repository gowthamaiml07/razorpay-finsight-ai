from datetime import datetime, timezone

from app.core.config import settings
from app.core.version import APP_VERSION
from app.schemas.health import ConfigResponse, HealthResponse


def get_health_payload() -> HealthResponse:
    return HealthResponse(
        app_name=settings.app_name,
        version=APP_VERSION,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc),
    )


def get_config_payload() -> ConfigResponse:
    return ConfigResponse(
        app_name=settings.app_name,
        api_version=settings.api_version,
        environment=settings.environment,
        simulation_mode=settings.simulation_mode,
        simulation_timezone=settings.simulation_timezone,
        gemini_configured=settings.gemini_configured,
        gemini_model=settings.gemini_model,
        gemini_embedding_model=settings.gemini_embedding_model,
        database_driver=settings.database_driver,
        redis_configured=settings.redis_configured,
    )
