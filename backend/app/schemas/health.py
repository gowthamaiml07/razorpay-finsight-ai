from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    app_name: str
    version: str
    environment: str
    timestamp: datetime
    time_zone: str = "UTC"


class ConfigResponse(BaseModel):
    app_name: str
    api_version: str
    environment: str
    simulation_mode: str
    simulation_timezone: str
    gemini_configured: bool
    gemini_model: str
    gemini_embedding_model: str
    database_driver: str
    redis_configured: bool
