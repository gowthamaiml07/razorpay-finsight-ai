from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def create_database_engine(url: str | None = None) -> Engine:
    database_url = url or settings.database_url
    connect_args: dict[str, object] = {
        "connect_timeout": settings.database_connect_timeout_seconds,
        "options": f"-c statement_timeout={int(settings.database_statement_timeout_seconds * 1000)}",
    }
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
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
            return int(probe[0]), str(probe[1])
    finally:
        if url:
            probe_engine.dispose()
