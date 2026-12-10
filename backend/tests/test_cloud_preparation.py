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


def test_supabase_upload_and_private_read(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_backend", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(settings, "supabase_storage_bucket", "private")
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-only-token")
    objects = {}
    seen = []

    def reply(request):
        assert request.headers["authorization"] == "Bearer test-only-token"
        seen.append(request.url.path)
        if request.method == "POST":
            objects[request.url.path] = request.content
            return httpx.Response(200)
        key = request.url.path.replace("/authenticated", "")
        return httpx.Response(200, content=objects[key]) if key in objects else httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        monkeypatch.setattr(private_storage.httpx, "post", client.post)
        monkeypatch.setattr(private_storage.httpx, "stream", client.stream)
        key = "tenant/record/statement.pdf"
        private_storage.write("uploads", tmp_path, key, b"persisted")
        assert private_storage.read("uploads", tmp_path, key) == b"persisted"
        with pytest.raises(FileNotFoundError):
            private_storage.read("reports", tmp_path, key)
    assert seen[-1] == "/storage/v1/object/authenticated/private/reports/tenant/record/statement.pdf"
    assert not list(tmp_path.iterdir())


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
