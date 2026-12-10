"""Fail closed on unsafe cloud defaults before starting the single web worker."""

import os
from urllib.parse import urlsplit

import uvicorn
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.private_storage import _remote


def main() -> None:
    database = make_url(settings.database_url)
    origins = [urlsplit(value) for value in settings.cors_origins]
    if (
        settings.environment != "production" or not settings.auth_cookie_secure
        or settings.storage_backend != "supabase" or settings.simulation_enable_on_startup
        or database.drivername != "postgresql+psycopg" or database.query.get("sslmode") != "verify-full"
        or not (database.host or "").endswith(".neon.tech")
        or not origins or any(origin.scheme != "https" or not origin.hostname or
                              origin.netloc != origin.hostname or origin.path or origin.query or origin.fragment
                              for origin in origins)
        or not settings.gemini_free_tier_only or settings.gemini_model != "gemini-3.1-flash-lite"
        or settings.gemini_embedding_model != "gemini-embedding-001"
        or not settings.gemini_requests_per_minute or not settings.gemini_requests_per_day
    ):
        raise SystemExit("Unsafe cloud configuration. Check the deployment environment template.")
    _remote()
    host = "127.0.0.1" if os.environ.get("FINSIGHT_API_LOOPBACK") == "true" else "0.0.0.0"
    uvicorn.run("app.main:app", host=host, port=int(os.environ.get("PORT", "10000")), workers=1)


if __name__ == "__main__":
    main()
