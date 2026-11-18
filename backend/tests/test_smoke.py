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
