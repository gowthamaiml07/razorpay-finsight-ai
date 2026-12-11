from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Razorpay FinSight AI"
    api_version: str = "v1"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://finsight:finsight@localhost:5432/finsight"
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_timeout_seconds: float = Field(default=30.0, gt=0)
    database_pool_recycle_seconds: int = Field(default=1800, ge=0)
    database_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    database_ipv4_only: bool = False
    database_statement_timeout_seconds: float = Field(default=30.0, gt=0)
    database_echo: bool = False
    background_batch_size: int = Field(default=0, ge=0, le=100)
    rag_max_candidates: int = Field(default=500, ge=10, le=500)
    document_max_pdf_pages: int = Field(default=0, ge=0, le=1000)
    storage_backend: Literal["local", "supabase"] = "local"
    supabase_url: str | None = None
    supabase_secret_key: str | None = Field(default=None, repr=False)
    supabase_service_role_key: str | None = Field(default=None, repr=False)
    supabase_storage_bucket: str = "finsight-private"
    storage_max_object_bytes: int = Field(default=32 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    redis_url: str = "redis://localhost:6379/0"
    backend_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    gemini_max_output_tokens: int = Field(default=2048, ge=128, le=32768)
    gemini_max_input_chars: int = Field(default=12000, ge=500, le=200000)
    gemini_max_tool_calls: int = Field(default=4, ge=0, le=16)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    gemini_enable_streaming: bool = True
    gemini_free_tier_only: bool = False
    gemini_requests_per_minute: int = Field(default=0, ge=0, le=120)
    gemini_requests_per_day: int = Field(default=0, ge=0, le=10000)
    assistant_context_turns: int = Field(default=8, ge=1, le=20)
    assistant_context_chars: int = Field(default=4000, ge=1000, le=4000)
    simulation_mode: str = "development"
    simulation_timezone: str = "Asia/Kolkata"
    simulation_enable_on_startup: bool = False
    simulation_worker_poll_ms: int = Field(default=250, ge=100, le=2000)
    simulation_lease_seconds: int = Field(default=30, ge=10, le=300)
    simulation_max_workers: int = Field(default=1, ge=1, le=4)
    simulation_max_operations_per_second: int = Field(default=20, ge=1, le=200)
    simulation_max_queued_operations: int = Field(default=200, ge=20, le=5000)
    simulation_max_runtime_minutes: int = Field(default=60, ge=1, le=1440)
    simulation_max_transactions_per_run: int = Field(default=5000, ge=10, le=100000)
    simulation_db_retry_attempts: int = Field(default=3, ge=1, le=10)
    simulation_db_retry_backoff_seconds: float = Field(default=0.25, gt=0, le=10)
    simulation_circuit_breaker_threshold: int = Field(default=5, ge=1, le=50)
    simulation_circuit_breaker_cooldown_seconds: float = Field(default=30.0, gt=0, le=600)
    sse_enabled: bool = True
    sse_poll_interval_ms: int = Field(default=250, ge=50, le=5000)
    sse_batch_size: int = Field(default=100, ge=1, le=1000)
    sse_heartbeat_seconds: int = Field(default=15, ge=1, le=300)
    sse_retry_ms: int = Field(default=3000, ge=100, le=60000)
    sse_max_connections: int = Field(default=20, ge=1, le=200)
    sse_queue_size: int = Field(default=100, ge=1, le=1000)
    sse_replay_limit: int = Field(default=200, ge=1, le=2000)
    sse_setup_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    sse_db_retry_backoff_seconds: float = Field(default=0.5, gt=0, le=10)
    api_health_timeout_seconds: float = Field(default=2.0, gt=0)
    demo_merchant_id: str = "merchant_finsight_demo"
    demo_merchant_code: str = "FINSIGHT-DEMO"
    auth_cookie_secure: bool = False
    auth_session_ttl_minutes: int = Field(default=720, ge=5, le=10080)
    auth_idle_timeout_minutes: int = Field(default=30, ge=1, le=1440)
    auth_dev_delivery_enabled: bool = True
    auth_rate_limit_per_minute: int = Field(default=30, ge=1, le=1000)

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def database_driver(self) -> str:
        return self.database_url.split("+", maxsplit=1)[0]

    @property
    def redis_configured(self) -> bool:
        return bool(self.redis_url and self.redis_url.strip())

    def sanitized_database_target(self) -> dict[str, Any]:
        from urllib.parse import urlparse

        parsed = urlparse(self.database_url)
        return {
            "driver": parsed.scheme,
            "host": parsed.hostname,
            "port": parsed.port,
            "database": (parsed.path or "").lstrip("/"),
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
