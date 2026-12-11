import socket
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import OperationalError

from app import cloud_start
from app.core.config import settings
from app.db import session


def test_ipv4_connections_resolve_each_time_and_retain_tls_settings(monkeypatch):
    lookups = []

    def resolve(host, port, family, socket_type):
        lookups.append((host, port, family, socket_type))
        addresses = ["192.0.2.1", "192.0.2.1", "192.0.2.2", "192.0.2.3"] if len(lookups) == 1 else ["192.0.2.4"]
        return [(family, socket_type, 0, "", (address, port)) for address in addresses]

    monkeypatch.setattr(session.socket, "getaddrinfo", resolve)
    connect = Mock()
    dialect = SimpleNamespace(connect=connect)
    host = "ep-example.neon.tech"
    params = {"host": host, "sslmode": "verify-full", "channel_binding": "require", "connect_timeout": 4}
    session._connect_ipv4(dialect, None, [], params)
    assert connect.call_args.kwargs == {**params, "host": f"{host},{host}", "hostaddr": "192.0.2.1,192.0.2.2"}
    session._connect_ipv4(dialect, None, [], params)
    assert connect.call_args.kwargs == {**params, "hostaddr": "192.0.2.4"}
    assert lookups == [(host, 5432, socket.AF_INET, socket.SOCK_STREAM)] * 2


def test_ipv6_only_dns_does_not_attempt_a_connection(monkeypatch):
    def resolve(_host, _port, family, _socket_type):
        assert family == socket.AF_INET
        raise socket.gaierror("no A record")

    monkeypatch.setattr(session.socket, "getaddrinfo", resolve)
    connect = Mock()
    with pytest.raises(OperationalError, match="IPv4 DNS lookup failed"):
        session._connect_ipv4(SimpleNamespace(connect=connect), None, [], {"host": "ep-example.neon.tech"})
    connect.assert_not_called()


def test_startup_retries_are_bounded_and_hide_driver_details(monkeypatch, capsys):
    sleep = Mock()
    monkeypatch.setattr(cloud_start.time, "sleep", sleep)
    failure = OSError("network is unreachable; private driver diagnostic")
    probe = Mock(side_effect=failure)
    with pytest.raises(SystemExit, match="checks exhausted"):
        cloud_start.wait_for_database(probe)
    assert probe.call_count == 3
    assert [call.args for call in sleep.call_args_list] == [(1,), (2,)]
    logs = capsys.readouterr().err
    assert "network_unreachable" in logs and "private driver diagnostic" not in logs
    probe = Mock(side_effect=[failure, (1, "neondb")])
    cloud_start.wait_for_database(probe)
    assert probe.call_count == 2


@pytest.mark.parametrize("query", [
    "sslmode=require&channel_binding=require",
    "sslmode=verify-full&channel_binding=prefer",
    "sslmode=verify-full&channel_binding=require&hostaddr=192.0.2.1",
])
def test_cloud_fails_closed_for_unsafe_database_url(monkeypatch, query):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "auth_cookie_secure", True)
    monkeypatch.setattr(settings, "storage_backend", "supabase")
    monkeypatch.setattr(settings, "simulation_enable_on_startup", False)
    monkeypatch.setattr(settings, "database_url", f"postgresql+psycopg://owner@ep-example.neon.tech/demo?{query}")
    monkeypatch.setattr(settings, "gemini_free_tier_only", True)
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.1-flash-lite")
    monkeypatch.setattr(settings, "gemini_embedding_model", "gemini-embedding-001")
    uvicorn_run = Mock()
    monkeypatch.setattr(cloud_start.uvicorn, "run", uvicorn_run)
    with pytest.raises(SystemExit, match="Unsafe cloud configuration"):
        cloud_start.main()
    uvicorn_run.assert_not_called()
