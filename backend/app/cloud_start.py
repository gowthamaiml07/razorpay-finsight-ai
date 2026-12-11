"""Fail closed on unsafe cloud defaults before starting the single web worker."""

import os
import sys
import time
from urllib.parse import urlsplit

import uvicorn
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.errors import APIError
from app.core.private_storage import _remote


def wait_for_database(probe) -> None:
    for attempt in range(1, 4):
        try:
            probe()
            return
        except (SQLAlchemyError, OSError) as error:
            detail = str(getattr(error, "orig", error)).lower()
            category = next((label for phrase, label in (
                ("ipv4 dns lookup", "ipv4_dns"),
                ("certificate", "tls_certificate"),
                ("channel binding", "tls_channel_binding"),
                ("password authentication", "authentication"),
                ("network is unreachable", "network_unreachable"),
                ("timeout", "timeout"),
                ("connection refused", "connection_refused"),
                ("alembic_version", "schema_unavailable"),
            ) if phrase in detail), "database_unavailable")
            print(f"Database startup check failed ({attempt}/3, {category}).", file=sys.stderr, flush=True)
            if attempt < 3:
                time.sleep(attempt)
    raise SystemExit("Database startup checks exhausted; the API did not start.")


def main() -> None:
    try:
        database = make_url(settings.database_url)
    except (ValueError, SQLAlchemyError):
        raise SystemExit("Invalid production DATABASE_URL format.") from None
    origins = [urlsplit(value) for value in settings.cors_origins]
    if (
        settings.environment != "production" or not settings.auth_cookie_secure
        or settings.storage_backend != "supabase" or settings.simulation_enable_on_startup
        or database.drivername != "postgresql+psycopg" or database.query.get("sslmode") != "verify-full"
        or not (database.host or "").endswith(".neon.tech")
        or database.query.get("channel_binding") != "require"
        or bool({"host", "hostaddr", "service"} & database.query.keys())
        or not origins or any(origin.scheme != "https" or not origin.hostname or
                              origin.netloc != origin.hostname or origin.path or origin.query or origin.fragment
                              for origin in origins)
        or not settings.gemini_free_tier_only or settings.gemini_model != "gemini-3.1-flash-lite"
        or settings.gemini_embedding_model != "gemini-embedding-001"
        or not settings.gemini_requests_per_minute or not settings.gemini_requests_per_day
    ):
        raise SystemExit("Unsafe cloud configuration. Check the deployment environment template.")
    try:
        _remote()
    except (APIError, ValueError):
        raise SystemExit("Invalid production storage configuration.") from None
    from app.db.session import probe_database

    wait_for_database(probe_database)
    host = "127.0.0.1" if os.environ.get("FINSIGHT_API_LOOPBACK") == "true" else "0.0.0.0"
    uvicorn.run("app.main:app", host=host, port=int(os.environ.get("PORT", "10000")), workers=1)


if __name__ == "__main__":
    main()
