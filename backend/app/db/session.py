from collections.abc import Generator

import socket

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _connect_ipv4(dialect, _connection_record, args, params):
    host = params["host"]
    try:
        records = socket.getaddrinfo(host, params.get("port", 5432), socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        raise OperationalError(None, None, OSError("PostgreSQL IPv4 DNS lookup failed.")) from None
    addresses = list(dict.fromkeys(record[4][0] for record in records))[:2]
    if not addresses:
        raise OperationalError(None, None, OSError("PostgreSQL IPv4 DNS lookup returned no addresses."))
    # libpq dials hostaddr and uses the paired hostname for certificate verification and SNI.
    return dialect.connect(*args, **{
        **params, "host": ",".join([host] * len(addresses)), "hostaddr": ",".join(addresses),
    })


def create_database_engine(url: str | None = None) -> Engine:
    database_url = url or settings.database_url
    connect_args: dict[str, object] = {
        "connect_timeout": settings.database_connect_timeout_seconds,
        "options": f"-c statement_timeout={int(settings.database_statement_timeout_seconds * 1000)}",
    }
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    database_engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_recycle=settings.database_pool_recycle_seconds,
        echo=settings.database_echo,
        hide_parameters=True,
        future=True,
    )
    if settings.database_ipv4_only and database_engine.url.drivername == "postgresql+psycopg" and database_engine.url.host:
        event.listen(database_engine, "do_connect", _connect_ipv4)
    return database_engine


engine = create_database_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_session_factory(url: str) -> tuple[Engine, sessionmaker[Session]]:
    test_engine = create_database_engine(url)
    return test_engine, sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def pool_status() -> dict[str, int]:
    pool = getattr(engine, "pool", None)
    if pool is None or not hasattr(pool, "size"):
        return {"pool_size": 0}
    return {"pool_size": int(pool.size())}


def probe_database(url: str | None = None) -> tuple[int, str]:
    probe_engine = create_database_engine(url) if url else engine
    try:
        with probe_engine.connect() as connection:
            probe = connection.execute(text("SELECT 1, current_database()")).one()
            if settings.environment == "production":
                versioned = connection.scalar(text("SELECT EXISTS (SELECT 1 FROM public.alembic_version)"))
                if not versioned or probe[1] != probe_engine.url.database:
                    raise OSError("The expected database identity or Alembic schema was not verified.")
            return int(probe[0]), str(probe[1])
    finally:
        if url:
            probe_engine.dispose()
