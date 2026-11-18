"""Smoke tests: app imports and basic routes work without external services."""

from fastapi.testclient import TestClient

from main import app


def test_health_check() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_schema_available_in_dev() -> None:
    client = TestClient(app)
    response = client.get("/openapi")
    assert response.status_code == 200


def test_router_discovery_is_independent_of_cwd(tmp_path, monkeypatch) -> None:
    """The container starts uvicorn from another directory; discovery must still work."""
    from app import MODULES_DIR, install_router_module

    monkeypatch.chdir(tmp_path)

    install_router_module()

    assert MODULES_DIR.is_absolute()
    assert MODULES_DIR.is_dir()
