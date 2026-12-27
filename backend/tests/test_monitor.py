"""Server and cache monitor endpoints."""

import pytest

pytestmark = pytest.mark.integration


async def _headers(make_user, login, name, perms):
    await make_user(name, f"{name}-pass", perms)
    response, headers = await login(name, f"{name}-pass")
    assert response.status_code == 200, response.text
    return headers


async def test_monitor_requires_permission(client, make_user, login):
    member = await _headers(make_user, login, "mon-member", [])
    response = await client.get("/api/monitor/server", headers=member)
    assert response.status_code == 403, response.text


async def test_monitor_server_and_cache(client, make_user, login):
    admin = await _headers(make_user, login, "mon-admin", ["monitor:view"])

    server = await client.get("/api/monitor/server", headers=admin)
    assert server.status_code == 200, server.text
    data = server.json()["data"]
    assert data["python"]
    assert data["cpu_count"] >= 1
    assert data["disk"]["total"] > 0

    cache = await client.get("/api/monitor/cache", headers=admin)
    assert cache.status_code == 200, cache.text
    data = cache.json()["data"]
    # The suite runs against a real Redis; the shape is what matters.
    assert data["available"] is True
    assert "redis_version" in data
