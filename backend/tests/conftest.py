import contextlib
import io
import os
import sys
from collections.abc import AsyncGenerator, Generator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.api.v1.deps import get_db
from app.auth.dependencies import enforce_request_access
from app.core.auth_context import RequestContext, activate, build_context, deactivate
from app.core.config import settings
from app.core.enums import UserRole
from app.core.permissions import Permission
from app.db.session import create_session_factory
from app.documents import storage as document_storage
from app.documents.worker import document_processing_worker
from app.knowledge.worker import knowledge_indexing_worker
from app.services import alerts, reporting
from app.main import app, auth_rate_limiter
from app.services.events.connection_manager import connection_manager
from app.services.events.event_dispatcher import event_dispatcher
from app.services.simulation import simulation_manager

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
SCRIPTS = ROOT / "scripts"

for path in (str(BACKEND), str(SCRIPTS), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

import seed_database  # noqa: E402

MIGRATION_URL_ENV = "FINSIGHT_MIGRATION_DATABASE_URL"


@pytest.fixture(autouse=True)
def isolated_document_storage(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(document_storage, "UPLOAD_ROOT", tmp_path / "uploads")


def _reset_sse_connections() -> None:
    for subscriber in tuple(connection_manager._subscribers):
        subscriber.closed = True
    connection_manager._subscribers.clear()
    connection_manager._server_cursor = 0


@pytest.fixture(scope="session")
def test_session_factory() -> Generator[sessionmaker[Session], None, None]:
    source_url = make_url(settings.database_url)
    if source_url.get_backend_name() not in {"postgresql", "postgresql+psycopg"}:
        pytest.skip("Phase 02 database tests require PostgreSQL.")

    database_name = f"finsight_ai_test_{uuid4().hex[:12]}"
    admin_url = source_url.set(database="postgres").render_as_string(hide_password=False)
    test_url = source_url.set(database=database_name).render_as_string(hide_password=False)
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)

    try:
        with admin_engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    finally:
        admin_engine.dispose()

    previous_url = os.environ.get(MIGRATION_URL_ENV)
    test_bind_engine: Engine | None = None
    try:
        os.environ[MIGRATION_URL_ENV] = test_url
        alembic_config = Config(str(BACKEND / "alembic.ini"))
        alembic_config.set_main_option("script_location", str(BACKEND / "alembic"))
        command.upgrade(alembic_config, "head")

        engine, factory = create_session_factory(test_url)
        test_bind_engine = engine

        original_session_local = seed_database.SessionLocal
        seed_database.SessionLocal = factory
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                seed_database.main()
        finally:
            seed_database.SessionLocal = original_session_local

        yield factory
    finally:
        if previous_url is None:
            os.environ.pop(MIGRATION_URL_ENV, None)
        else:
            os.environ[MIGRATION_URL_ENV] = previous_url

        if test_bind_engine is not None:
            test_bind_engine.dispose()

        cleanup_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
        try:
            with cleanup_engine.connect() as connection:
                connection.execute(
                    text(
                        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                        "WHERE datname = :database_name AND pid <> pg_backend_pid()"
                    ),
                    {"database_name": database_name},
                )
                connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
        finally:
            cleanup_engine.dispose()


@pytest.fixture()
def sse_state(
    test_session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch,
) -> Generator[sessionmaker[Session], None, None]:
    previous_dispatcher_factory = event_dispatcher.session_factory
    previous_simulation_factory = simulation_manager.session_factory
    event_dispatcher.session_factory = test_session_factory
    simulation_manager.session_factory = test_session_factory
    monkeypatch.setattr(document_processing_worker, "session_factory", test_session_factory)
    monkeypatch.setattr(knowledge_indexing_worker, "session_factory", test_session_factory)
    monkeypatch.setattr(alerts, "alerts_session_factory", test_session_factory)
    monkeypatch.setattr(reporting, "reporting_session_factory", test_session_factory)
    _reset_sse_connections()
    try:
        yield test_session_factory
    finally:
        _reset_sse_connections()
        event_dispatcher.session_factory = previous_dispatcher_factory
        simulation_manager.session_factory = previous_simulation_factory


async def _authenticated_owner(request: Request) -> AsyncGenerator[RequestContext, None]:
    context = build_context(
        session_id="test-owner-session",
        user_id="test-owner-user",
        merchant_id=settings.demo_merchant_id,
        role=UserRole.OWNER,
        email="owner.demo@finsight.local",
        permissions=frozenset(Permission),
    )
    token = activate(context)
    request.state.auth_context = context
    try:
        yield context
    finally:
        deactivate(token)


@pytest.fixture(autouse=True)
def authenticated_api_context() -> Generator[None, None, None]:
    previous = app.dependency_overrides.get(enforce_request_access)
    app.dependency_overrides[enforce_request_access] = _authenticated_owner
    auth_rate_limiter.reset()
    try:
        yield
    finally:
        if previous is None:
            app.dependency_overrides.pop(enforce_request_access, None)
        else:
            app.dependency_overrides[enforce_request_access] = previous


def _override_database(factory: sessionmaker[Session]) -> None:
    def override_get_db() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db


@pytest.fixture()
def client(
    test_session_factory: sessionmaker[Session],
    sse_state: sessionmaker[Session],
) -> Generator[TestClient, None, None]:
    _override_database(test_session_factory)
    app.dependency_overrides[enforce_request_access] = _authenticated_owner
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def unauthenticated_client(
    test_session_factory: sessionmaker[Session],
    sse_state: sessionmaker[Session],
) -> Generator[TestClient, None, None]:
    _override_database(test_session_factory)
    app.dependency_overrides.pop(enforce_request_access, None)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
