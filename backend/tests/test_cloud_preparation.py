from pathlib import Path

import httpx
import pytest
from starlette.requests import Request

from app.auth.dependencies import _validate_origin
from app.core import private_storage
from app.core.config import settings
from app.core.errors import APIError


def test_local_storage_is_compatible_and_namespaced(tmp_path: Path):
    key = "tenant/record/statement.pdf"
    private_storage.write("uploads", tmp_path, key, b"document")
    assert private_storage.read("uploads", tmp_path, key) == b"document"
    private_storage.remove("uploads", tmp_path, key)
    assert not (tmp_path / key).exists()
    for unsafe in ("tenant/../secret", "/tenant/record/file", "tenant/record/%2e%2e"):
        with pytest.raises(ValueError):
            private_storage.read("uploads", tmp_path, unsafe)


@pytest.mark.parametrize("secret", [None, "sb_secret_mock"])
def test_supabase_upload_and_private_read(tmp_path, monkeypatch, secret):
    monkeypatch.setattr(settings, "storage_backend", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(settings, "supabase_storage_bucket", "private")
    monkeypatch.setattr(settings, "supabase_secret_key", secret)
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-only-token")
    objects = {}
    seen = []

    def reply(request):
        assert request.headers["apikey"] == (secret or "test-only-token")
        if secret:
            assert "authorization" not in request.headers
        else:
            assert request.headers["authorization"] == "Bearer test-only-token"
        seen.append(request.url.path)
        if request.method == "POST":
            objects[request.url.path] = request.content
            return httpx.Response(200)
        if request.method == "DELETE":
            objects.clear()
            return httpx.Response(200)
        key = request.url.path.replace("/authenticated", "")
        return httpx.Response(200, content=objects[key]) if key in objects else httpx.Response(404)

    transport = httpx.MockTransport(reply)
    client_factory = httpx.Client
    with client_factory(transport=transport) as client:
        monkeypatch.setattr(private_storage.httpx, "post", client.post)
        monkeypatch.setattr(private_storage.httpx, "stream", client.stream)
        monkeypatch.setattr(private_storage.httpx, "Client",
                            lambda **options: client_factory(transport=transport, **options))
        key = "tenant/record/statement.pdf"
        private_storage.write("uploads", tmp_path, key, b"persisted")
        assert private_storage.read("uploads", tmp_path, key) == b"persisted"
        with pytest.raises(FileNotFoundError):
            private_storage.read("reports", tmp_path, key)
        private_storage.remove("uploads", tmp_path, key)
        with pytest.raises(FileNotFoundError):
            private_storage.read("uploads", tmp_path, key)
    assert "/storage/v1/object/authenticated/private/reports/tenant/record/statement.pdf" in seen
    assert "/storage/v1/object/private" in seen
    assert not list(tmp_path.iterdir())


def test_supabase_rejects_publishable_key_in_secret_setting(monkeypatch):
    monkeypatch.setattr(settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(settings, "supabase_secret_key", "sb_publishable_mock")
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-only-token")
    with pytest.raises(APIError):
        private_storage._remote()


def test_production_csrf_origin_uses_exact_frontend_allowlist(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "backend_cors_origins", "https://app.example.test")

    def request(origin):
        return Request({"type": "http", "method": "POST", "scheme": "https", "path": "/",
                        "headers": [(b"origin", origin.encode())], "server": ("api.example.test", 443)})

    _validate_origin(request("https://app.example.test"))
    for origin in ("http://app.example.test", "https://app.example.test:443", "https://unrelated.example.test", "null"):
        with pytest.raises(APIError):
            _validate_origin(request(origin))


def test_cloud_configuration_refuses_development_defaults(monkeypatch):
    from app.cloud_start import main

    monkeypatch.setattr(settings, "environment", "development")
    with pytest.raises(SystemExit, match="Unsafe cloud configuration"):
        main()


def test_render_launcher_routes_dynamic_port_and_keeps_credentials_in_backend(tmp_path, monkeypatch):
    from deploy import start_same_origin

    config = tmp_path / "nginx.conf"
    monkeypatch.setattr(start_same_origin, "NGINX_CONFIG", config)
    monkeypatch.setenv("PORT", "11082")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_mock")
    monkeypatch.setattr(start_same_origin.signal, "signal", lambda *_: None)
    launches = []

    class ExitedProcess:
        def poll(self):
            return 1

        def wait(self, timeout):
            return 1

    def launch(command, *, env, **options):
        launches.append((command, env))
        return ExitedProcess()

    monkeypatch.setattr(start_same_origin.subprocess, "Popen", launch)
    assert start_same_origin.main() == 1
    assert launches[0][1]["PORT"] == "8010"
    assert launches[0][1]["FINSIGHT_API_LOOPBACK"] == "true"
    assert launches[0][1]["SUPABASE_SECRET_KEY"] == "sb_secret_mock"
    assert launches[1][1]["HOSTNAME"] == "127.0.0.1"
    assert launches[1][1]["PORT"] == "3000"
    assert all("SUPABASE_SECRET_KEY" not in env for _, env in launches[1:])
    rendered = config.read_text()
    assert "listen 11082;" in rendered
    assert "location /api/v1/ { proxy_pass http://127.0.0.1:8010; }" in rendered
    assert "location = /ready { proxy_pass http://127.0.0.1:8010; }" in rendered
    assert "location = /health { proxy_pass http://127.0.0.1:8010; }" in rendered
    assert "location / { proxy_pass http://127.0.0.1:3000; }" in rendered
    assert "proxy_buffering off;" in rendered and "proxy_request_buffering off;" in rendered
    assert "client_max_body_size 22m;" in rendered


def test_ready_discloses_only_readiness_and_maps_outage(monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    import app.main as entrypoint

    monkeypatch.setattr(entrypoint, "probe_database", lambda: (1, "internal-db-name"))
    assert entrypoint.readiness().body == b'{"status":"ready"}'

    def unavailable():
        raise SQLAlchemyError("private test diagnostic")

    monkeypatch.setattr(entrypoint, "probe_database", unavailable)
    response = entrypoint.readiness()
    assert response.status_code == 503
    assert response.body == b'{"status":"unavailable"}'
