import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.deps import get_db
from app.core.config import settings
from app.main import app
from app.models import EventOutbox, EventPublication, FinancialEvent
from app.services.events import event_repository
from app.services.events.connection_manager import STREAM_END_SENTINEL, connection_manager
from app.services.events.event_dispatcher import event_dispatcher

DEMO_MERCHANT_ID = settings.demo_merchant_id
EVENT_TYPE = "payment.captured"
BASE_URL = "http://testserver"
Frame = dict[str, Any]


def _new_event_id() -> str:
    return str(uuid4())


def _new_entity_id() -> str:
    return f"ent_{uuid4().hex[:12]}"


def _insert_event(
    factory: sessionmaker[Session],
    event_id: str | None = None,
    merchant_id: str = DEMO_MERCHANT_ID,
    event_type: str = EVENT_TYPE,
    payload: dict[str, Any] | None = None,
    commit: bool = True,
) -> tuple[str, int | None]:
    resolved_event_id = event_id or _new_event_id()
    occurred_at = datetime.now(timezone.utc)
    entity_id = _new_entity_id()
    event_payload = payload or {"amount_paise": 125000, "currency": "INR"}
    with factory() as db:
        outbox = EventOutbox(
            event_id=resolved_event_id,
            merchant_id=merchant_id,
            event_type=event_type,
            entity_id=entity_id,
            occurred_at=occurred_at,
            payload=event_payload,
            created_at=occurred_at,
            schema_version="1.0",
        )
        db.add(outbox)
        db.flush()
        sequence_number = int(outbox.sequence_number)
        db.add(
            FinancialEvent(
                event_id=resolved_event_id,
                merchant_id=merchant_id,
                event_type=event_type,
                entity_id=entity_id,
                occurred_at=occurred_at,
                payload=event_payload,
                sequence_number=sequence_number,
                schema_version="1.0",
            )
        )
        if commit:
            db.commit()
        else:
            db.rollback()
            return resolved_event_id, None
    return resolved_event_id, sequence_number


def _publication_sequence(factory: sessionmaker[Session], event_id: str) -> int | None:
    with factory() as db:
        value = db.scalar(
            select(EventPublication.publication_sequence).where(EventPublication.event_id == event_id)
        )
    return None if value is None else int(value)


def _parse_frame(lines: list[str]) -> Frame:
    frame: Frame = {}
    for line in lines:
        name, separator, value = line.partition(":")
        if not separator:
            continue
        if value.startswith(" "):
            value = value[1:]
        if name == "data":
            try:
                frame["data"] = json.loads(value)
            except json.JSONDecodeError:
                frame["data"] = value
        else:
            frame[name] = value
    return frame


async def _read_frames(response: httpx.Response, count: int, timeout: float = 5.0) -> list[Frame]:
    frames: list[Frame] = []
    lines: list[str] = []
    iterator = response.aiter_lines()

    async def collect() -> None:
        while len(frames) < count:
            line = await iterator.__anext__()
            if line == "":
                if lines:
                    frames.append(_parse_frame(lines))
                    lines.clear()
            else:
                lines.append(line)

    await asyncio.wait_for(collect(), timeout=timeout)
    return frames


async def _stream_frames(
    client: AsyncClient,
    path: str,
    headers: dict[str, str] | None = None,
    count: int = 2,
    timeout: float = 5.0,
) -> list[Frame]:
    async with client.stream("GET", path, headers=headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        cache_directives = {directive.strip() for directive in response.headers["cache-control"].split(",")}
        assert {"no-cache", "no-transform"} <= cache_directives
        assert response.headers.get("x-accel-buffering") == "no"
        return await _read_frames(response, count, timeout)


def _event_named(frames: list[Frame], name: str) -> Frame:
    return next(frame for frame in frames if frame.get("event") == name)


async def _wait_for_active_count(expected: int, timeout: float = 1.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if connection_manager.active_count == expected:
            return
        await asyncio.sleep(0.02)
    assert connection_manager.active_count == expected


def _bounded_app(
    target: Any,
    ready_after: int,
    release: asyncio.Event,
    ready: asyncio.Event | None = None,
    wait_for_next: bool = False,
) -> Any:
    async def wrapped(scope: Any, receive: Any, send: Any) -> None:
        count = 0
        finalized = False

        async def bounded_send(message: dict[str, Any]) -> None:
            nonlocal count, finalized
            if message["type"] == "http.response.body":
                if finalized:
                    return
                count += 1
                if count == ready_after and not release.is_set():
                    if ready is not None:
                        ready.set()
                    await release.wait()
                    message = dict(message)
                    message["more_body"] = wait_for_next
                    finalized = not wait_for_next
                elif count >= ready_after:
                    message = dict(message)
                    message["more_body"] = False
                    finalized = True
            await send(message)

        await target(scope, receive, bounded_send)

    return wrapped


@asynccontextmanager
async def _bounded_client(
    ready_after: int,
    release: asyncio.Event | None = None,
    ready: asyncio.Event | None = None,
    wait_for_next: bool = False,
) -> AsyncIterator[AsyncClient]:
    if release is None:
        release = asyncio.Event()
        release.set()
    transport = ASGITransport(app=_bounded_app(app, ready_after, release, ready, wait_for_next))
    async with AsyncClient(transport=transport, base_url=BASE_URL, timeout=10.0) as client:
        yield client


@asynccontextmanager
async def _async_app(
    factory: sessionmaker[Session],
    dispatcher: bool = True,
) -> AsyncIterator[AsyncClient]:
    def override_get_db() -> AsyncIterator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with app.router.lifespan_context(app):
            if not dispatcher:
                await event_dispatcher.shutdown()
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url=BASE_URL,
                timeout=10.0,
            ) as client:
                yield client
    finally:
        app.dependency_overrides.clear()


async def _publish_pending() -> int:
    return await event_dispatcher.publish_pending()


def _wait_until(predicate: Callable[[], bool], timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.15)
    return False


def _start_simulation(client: TestClient) -> str:
    stopped = client.post("/api/v1/simulation/stop")
    assert stopped.status_code == 200, stopped.text
    response = client.post(
        "/api/v1/simulation/start",
        json={"speed": 5, "max_transactions": 80},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    run_id = str(payload["active_run_id"])
    assert run_id
    assert _wait_until(
        lambda: client.get("/api/v1/simulation/status").json()["status"] == "running",
        timeout=8.0,
    )
    return run_id


def test_sse_connection_headers_and_initial_frames(sse_state: sessionmaker[Session]) -> None:
    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            ready = asyncio.Event()
            release = asyncio.Event()
            async with _bounded_client(2, release, ready) as client:
                task = asyncio.create_task(_stream_frames(client, "/api/v1/events/stream", count=2))
                await asyncio.wait_for(ready.wait(), timeout=5.0)
                assert connection_manager.active_count == 1
                release.set()
                frames = await asyncio.wait_for(task, timeout=5.0)
                assert frames[0].get("retry") == str(settings.sse_retry_ms)
                connected = _event_named(frames, "connected")
                assert connected["event"] == "connected"
                assert "id" not in connected
                data = connected["data"]
                assert data["type"] == "connected"
                assert data["merchant_id"] == DEMO_MERCHANT_ID
                assert data["replay_cursor"] >= 0
                assert data["retry_ms"] == settings.sse_retry_ms
                assert data["data_mode"] == "synthetic"
                assert data["server_time"]
        await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_sse_heartbeat(
    sse_state: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "sse_heartbeat_seconds", 1)

    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            with sse_state() as db:
                cursor = int(db.scalar(select(func.max(EventPublication.publication_sequence))) or 0)
            async with _bounded_client(ready_after=3) as client:
                frames = await _stream_frames(
                    client,
                    f"/api/v1/events/stream?cursor={cursor}",
                    count=3,
                    timeout=6.0,
                )
                heartbeat = _event_named(frames, "heartbeat")
                data = heartbeat["data"]
                assert data["type"] == "heartbeat"
                assert data["server_time"]
                assert data["last_event_sequence"] >= 0
                assert data["active_connections"] >= 1
        await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_committed_event_stream_with_last_event_id_and_cursor(
    sse_state: sessionmaker[Session],
) -> None:
    event_id, _ = _insert_event(sse_state)
    asyncio.run(_publish_pending())
    sequence = _publication_sequence(sse_state, event_id)
    assert sequence is not None
    cursor = sequence - 1

    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            async with _bounded_client(ready_after=3) as header_client:
                header_frames = await _stream_frames(
                    header_client,
                    "/api/v1/events/stream",
                    headers={"Last-Event-ID": str(cursor)},
                    count=3,
                )
                financial = _event_named(header_frames, "financial")
                assert financial["id"] == str(sequence)
                data = financial["data"]
                assert data["event_id"] == event_id
                assert data["event_sequence"] == sequence
                assert data["merchant_id"] == DEMO_MERCHANT_ID
                assert data["event_type"] == EVENT_TYPE
                assert data["schema_version"] == "1.0"
                assert data["data_mode"] == "synthetic"
                assert data["payload"]["amount_paise"] == 125000

            async with _bounded_client(ready_after=3) as cursor_client:
                cursor_frames = await _stream_frames(
                    cursor_client,
                    f"/api/v1/events/stream?cursor={cursor}",
                    count=3,
                )
                cursor_financial = _event_named(cursor_frames, "financial")
                assert cursor_financial["id"] == str(sequence)
                assert cursor_financial["data"]["event_id"] == event_id
        await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_rolled_back_event_is_not_published(sse_state: sessionmaker[Session]) -> None:
    event_id, _ = _insert_event(sse_state, commit=False)
    asyncio.run(_publish_pending())
    assert _publication_sequence(sse_state, event_id) is None
    with sse_state() as db:
        assert db.scalar(select(EventOutbox.id).where(EventOutbox.event_id == event_id)) is None


def test_ordered_publication_and_replay_has_no_gaps(sse_state: sessionmaker[Session]) -> None:
    event_ids = [_insert_event(sse_state)[0] for _ in range(4)]
    asyncio.run(_publish_pending())
    with sse_state() as db:
        rows = db.execute(
            select(EventPublication.event_id, EventPublication.publication_sequence)
            .where(EventPublication.event_id.in_(event_ids))
            .order_by(EventPublication.publication_sequence.asc())
        ).all()
    sequences = [int(row.publication_sequence) for row in rows]
    assert [str(row.event_id) for row in rows] == event_ids
    assert sequences == list(range(sequences[0], sequences[0] + len(event_ids)))

    before = sequences[0] - 1
    with sse_state() as db:
        replay = event_repository.fetch_replay(db, DEMO_MERCHANT_ID, before, 1000, sequences[-1])
    replay_sequences = [int(row["event_sequence"]) for row in replay]
    assert replay_sequences == list(range(before + 1, sequences[-1] + 1))
    assert len({str(row["event_id"]) for row in replay}) == len(replay)

    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            async with _bounded_client(ready_after=2 + len(replay_sequences)) as client:
                frames = await _stream_frames(
                    client,
                    f"/api/v1/events/stream?cursor={before}",
                    count=2 + len(replay_sequences),
                    timeout=8.0,
                )
                financial_frames = [frame for frame in frames if frame.get("event") == "financial"]
                assert [int(frame["id"]) for frame in financial_frames] == replay_sequences
                assert len({frame["data"]["event_id"] for frame in financial_frames}) == len(financial_frames)
        await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_reconnect_replay_and_resync(sse_state: sessionmaker[Session]) -> None:
    event_id, _ = _insert_event(sse_state)
    asyncio.run(_publish_pending())
    sequence = _publication_sequence(sse_state, event_id)
    assert sequence is not None

    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            async with _bounded_client(ready_after=3) as client:
                frames = await _stream_frames(
                    client,
                    "/api/v1/events/stream",
                    headers={"Last-Event-ID": str(sequence - 1)},
                    count=3,
                )
                assert int(_event_named(frames, "financial")["id"]) == sequence
            await _wait_for_active_count(0)

            next_event_id, _ = _insert_event(sse_state)
            ready = asyncio.Event()
            release = asyncio.Event()

            async def read_after_reconnect() -> list[Frame]:
                async with _bounded_client(2, release, ready, wait_for_next=True) as client:
                    return await _stream_frames(
                        client,
                        "/api/v1/events/stream",
                        headers={"Last-Event-ID": str(sequence)},
                        count=3,
                    )

            task = asyncio.create_task(read_after_reconnect())
            await asyncio.wait_for(ready.wait(), timeout=5.0)
            assert connection_manager.active_count >= 1
            await _publish_pending()
            release.set()
            later_frames = await asyncio.wait_for(task, timeout=5.0)
            connected = _event_named(later_frames, "connected")
            assert connected["data"]["replay_cursor"] == sequence
            financial = _event_named(later_frames, "financial")
            assert financial["data"]["event_id"] == next_event_id
            assert financial["data"]["event_id"] != event_id
            assert int(financial["id"]) > sequence
            await _wait_for_active_count(0)

            async with _bounded_client(ready_after=2) as invalid_client:
                invalid_frames = await _stream_frames(
                    invalid_client,
                    "/api/v1/events/stream",
                    headers={"Last-Event-ID": "not-a-number"},
                    count=2,
                )
                invalid_resync = _event_named(invalid_frames, "resync")
                assert invalid_resync["data"]["reason"] == "invalid_cursor"
                assert invalid_resync["data"]["refetch"] is True

            async with _bounded_client(ready_after=2) as expired_client:
                expired_frames = await _stream_frames(
                    expired_client,
                    f"/api/v1/events/stream?cursor={sequence + 1000}",
                    count=2,
                )
                assert _event_named(expired_frames, "resync")["data"]["reason"] == "cursor_expired"
        await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_duplicate_publications_are_idempotent(sse_state: sessionmaker[Session]) -> None:
    event_id, _ = _insert_event(sse_state)
    asyncio.run(_publish_pending())
    asyncio.run(_publish_pending())
    with sse_state() as db:
        count = db.scalar(
            select(func.count())
            .select_from(EventPublication)
            .where(EventPublication.event_id == event_id)
        )
        published_at = db.scalar(
            select(EventOutbox.published_at).where(EventOutbox.event_id == event_id)
        )
        replay = event_repository.fetch_replay(db, DEMO_MERCHANT_ID, 0, 1000)
    assert count == 1
    assert published_at is not None
    assert sum(1 for row in replay if str(row["event_id"]) == event_id) == 1


def test_merchant_isolation(sse_state: sessionmaker[Session]) -> None:
    other_merchant_id = "merchant_sse_isolation"
    other_subscriber = connection_manager.subscribe(other_merchant_id)
    assert other_subscriber is not None
    demo_subscriber = connection_manager.subscribe(DEMO_MERCHANT_ID)
    assert demo_subscriber is not None
    try:
        first_event_id, _ = _insert_event(sse_state)
        asyncio.run(_publish_pending())
        assert other_subscriber.queue.empty()
        frame = _parse_frame(demo_subscriber.queue.get_nowait().strip().split("\n"))
        assert frame["data"]["event_id"] == first_event_id

        second_event_id, _ = _insert_event(sse_state)
        asyncio.run(_publish_pending())
        assert other_subscriber.queue.empty()
        frame = _parse_frame(demo_subscriber.queue.get_nowait().strip().split("\n"))
        assert frame["data"]["event_id"] == second_event_id
        assert frame["data"]["event_id"] != first_event_id

        with sse_state() as db:
            assert event_repository.fetch_replay(db, other_merchant_id, 0, 1000) == []
            assert event_repository.fetch_recent(db, other_merchant_id, 50, 0)["total"] == 0
            assert event_repository.fetch_recent(db, DEMO_MERCHANT_ID, 50, 0)["total"] >= 2
    finally:
        connection_manager.unsubscribe(other_subscriber)
        connection_manager.unsubscribe(demo_subscriber)


def test_multiple_concurrent_clients_receive_same_event(sse_state: sessionmaker[Session]) -> None:
    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            with sse_state() as db:
                cursor = int(db.scalar(select(func.max(EventPublication.publication_sequence))) or 0)
            event_id, _ = _insert_event(sse_state)
            ready = [asyncio.Event(), asyncio.Event()]
            releases = [asyncio.Event(), asyncio.Event()]
            path = f"/api/v1/events/stream?cursor={cursor}"

            async def listen(index: int) -> list[Frame]:
                async with _bounded_client(
                    2,
                    releases[index],
                    ready[index],
                    wait_for_next=True,
                ) as client:
                    return await _stream_frames(client, path, count=3)

            tasks = [asyncio.create_task(listen(index)) for index in range(2)]
            await asyncio.wait_for(asyncio.gather(*(event.wait() for event in ready)), timeout=5.0)
            assert connection_manager.active_count == 2
            await _publish_pending()
            for release in releases:
                release.set()
            results = await asyncio.wait_for(asyncio.gather(*tasks), timeout=5.0)
            sequence = _publication_sequence(sse_state, event_id)
            assert sequence is not None
            emitted: list[int] = []
            for frames in results:
                assert _event_named(frames, "connected")
                financial = _event_named(frames, "financial")
                assert financial["data"]["event_id"] == event_id
                emitted.append(int(financial["id"]))
            assert emitted == [sequence, sequence]
            await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_slow_client_is_dropped_with_resync(sse_state: sessionmaker[Session]) -> None:
    subscriber = connection_manager.subscribe(DEMO_MERCHANT_ID)
    assert subscriber is not None
    try:
        for index in range(settings.sse_queue_size):
            subscriber.queue.put_nowait(f"stale:{index}")
        before = connection_manager.active_count
        event = {
            "event_id": _new_event_id(),
            "event_sequence": 1,
            "sequence_number": 1,
            "event_type": EVENT_TYPE,
            "merchant_id": DEMO_MERCHANT_ID,
            "entity_id": _new_entity_id(),
            "occurred_at": datetime.now(timezone.utc),
            "schema_version": "1.0",
            "payload": {},
            "data_mode": "synthetic",
        }
        delivered = connection_manager.publish(event)
        assert delivered == 0
        raw_frames = [subscriber.queue.get_nowait() for _ in range(2)]
        frames = [_parse_frame(raw.strip().split("\n")) for raw in raw_frames]
        resync = _event_named(frames, "resync")
        assert resync["data"]["reason"] == "slow_client"
        assert resync["data"]["refetch"] is True
        assert STREAM_END_SENTINEL in raw_frames
        assert subscriber.queue.empty()
        assert subscriber.closed is True
        assert connection_manager.active_count == before - 1
    finally:
        connection_manager.unsubscribe(subscriber)


def test_client_disconnect_unsubscribes(sse_state: sessionmaker[Session]) -> None:
    async def scenario() -> None:
        async with _async_app(sse_state, dispatcher=False):
            await _wait_for_active_count(0)
            async with _bounded_client(ready_after=2) as client:
                frames = await _stream_frames(client, "/api/v1/events/stream", count=2)
                assert _event_named(frames, "connected")
            await _wait_for_active_count(0)

    asyncio.run(scenario())


def test_graceful_shutdown_keeps_app_usable(sse_state: sessionmaker[Session]) -> None:
    async def scenario() -> None:
        async with _async_app(sse_state) as client:
            assert event_dispatcher._task is not None
            await event_dispatcher.shutdown()
            assert event_dispatcher._task is None
            assert not event_dispatcher._process_guard.locked()
            status = await client.get("/api/v1/events/status")
            assert status.status_code == 200
            recent = await client.get("/api/v1/events/recent")
            assert recent.status_code == 200

    asyncio.run(scenario())


def test_dispatcher_recovers_from_database_error(
    sse_state: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event_id, _ = _insert_event(sse_state)
    calls = {"count": 0}
    original_publish_batch = event_repository.publish_batch

    def flaky_publish_batch(db: Session, merchant_id: str, batch_size: int) -> list[dict[str, Any]]:
        calls["count"] += 1
        if calls["count"] == 1:
            raise SQLAlchemyError("temporary database failure")
        return original_publish_batch(db, merchant_id, batch_size)

    monkeypatch.setattr(event_repository, "publish_batch", flaky_publish_batch)
    monkeypatch.setattr(settings, "sse_db_retry_backoff_seconds", 0.01)
    asyncio.run(_publish_pending())
    assert calls["count"] >= 2
    assert _publication_sequence(sse_state, event_id) is not None


def test_simulation_events_are_published(
    client: TestClient,
    sse_state: sessionmaker[Session],
) -> None:
    run_id: str | None = None
    try:
        run_id = _start_simulation(client)

        def published() -> bool:
            asyncio.run(_publish_pending())
            with sse_state() as db:
                return (
                    db.execute(
                        select(EventPublication.event_id)
                        .join(
                            FinancialEvent,
                            FinancialEvent.event_id == EventPublication.event_id,
                        )
                        .where(
                            EventPublication.merchant_id == DEMO_MERCHANT_ID,
                            FinancialEvent.merchant_id == DEMO_MERCHANT_ID,
                            FinancialEvent.simulation_run_id == run_id,
                            FinancialEvent.schema_version == "1.0",
                        )
                    ).first()
                    is not None
                )

        assert _wait_until(published, timeout=15.0)
    finally:
        stopped = client.post("/api/v1/simulation/stop")
        assert stopped.status_code == 200


def test_event_rest_endpoints(client: TestClient, sse_state: sessionmaker[Session]) -> None:
    event_id, _ = _insert_event(sse_state)
    asyncio.run(_publish_pending())

    recent = client.get("/api/v1/events/recent", params={"limit": 10})
    assert recent.status_code == 200, recent.text
    recent_payload = recent.json()
    assert isinstance(recent_payload["items"], list)
    assert any(item["event_id"] == event_id for item in recent_payload["items"])
    assert isinstance(recent_payload["total"], int)
    assert isinstance(recent_payload["has_more"], bool)

    status = client.get("/api/v1/events/status")
    assert status.status_code == 200, status.text
    status_payload = status.json()
    assert status_payload["enabled"] is True
    assert status_payload["transport"] == "sse"
    assert status_payload["merchant_id"] == DEMO_MERCHANT_ID
    assert status_payload["last_published_sequence"] >= 1
    assert status_payload["active_connections"] >= 0
    assert status_payload["max_connections"] >= 1
    assert status_payload["data_mode"] == "synthetic"

    metrics = client.get("/api/v1/events/metrics")
    assert metrics.status_code == 200, metrics.text
    metrics_payload = metrics.json()
    assert metrics_payload["events_published_total"] >= 1
    assert metrics_payload["events_delivered_total"] >= 0
    assert metrics_payload["events_pending_total"] >= 0
    assert metrics_payload["replay_requests_total"] >= 0
    assert metrics_payload["connections_active"] >= 0
    assert isinstance(metrics_payload["published_by_type"], dict)
    assert metrics_payload["data_mode"] == "synthetic"
