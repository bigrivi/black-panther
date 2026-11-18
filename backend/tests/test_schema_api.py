"""P0-9: /schema/{module} requires auth + per-module permission, caches."""

import pytest

pytestmark = pytest.mark.integration


async def test_anonymous_request_is_rejected(client):
    response = await client.get("/api/schema/toy")
    assert response.status_code in (401, 403)


async def test_missing_list_permission_is_forbidden(client, make_user, login):
    await make_user("no-schema", "no-schema-pass-1", ["toy:create"])
    _, headers = await login("no-schema", "no-schema-pass-1")

    response = await client.get("/api/schema/toy?type=list", headers=headers)
    assert response.status_code == 403


async def test_create_schema_requires_create_permission(client, make_user, login):
    await make_user("only-list", "only-list-pass-1", ["toy:list"])
    _, headers = await login("only-list", "only-list-pass-1")

    ok = await client.get("/api/schema/toy?type=list", headers=headers)
    assert ok.status_code == 200
    forbidden = await client.get("/api/schema/toy?type=create", headers=headers)
    assert forbidden.status_code == 403


async def test_authorized_user_gets_schema(client, make_user, login):
    await make_user("schema-user", "schema-pass-1", ["toy:list"])
    _, headers = await login("schema-user", "schema-pass-1")

    response = await client.get("/api/schema/toy", headers=headers)
    assert response.status_code == 200
    assert response.json()["data"]["fields"]


async def test_legacy_jsonschema_format_still_served(client, make_user, login):
    await make_user("legacy-user", "legacy-pass-1", ["toy:list"])
    _, headers = await login("legacy-user", "legacy-pass-1")

    response = await client.get(
        "/api/schema/toy?format=jsonschema", headers=headers
    )
    assert response.status_code == 200
    assert "properties" in response.json()["data"]


async def test_unknown_module_returns_404(client, make_user, login):
    await make_user("ghost-mod", "ghost-mod-pass-1", ["nope:list"])
    _, headers = await login("ghost-mod", "ghost-mod-pass-1")

    response = await client.get("/api/schema/nope", headers=headers)
    assert response.status_code == 404


async def test_schema_is_cached(client, make_user, login):
    from app.modules.schema import api as schema_api

    await make_user("cache-user", "cache-pass-1", ["toy:list"])
    _, headers = await login("cache-user", "cache-pass-1")

    schema_api.get_module_ui_schema.cache_clear()
    first = await client.get("/api/schema/toy", headers=headers)
    assert first.status_code == 200
    info = schema_api.get_module_ui_schema.cache_info()
    assert info.misses == 1

    second = await client.get("/api/schema/toy", headers=headers)
    assert second.status_code == 200
    assert schema_api.get_module_ui_schema.cache_info().hits >= 1
    assert second.json()["data"] == first.json()["data"]


async def test_module_index_lists_permitted_business_modules(client, make_user, login):
    await make_user("index-user", "index-pass-1", ["toy:list", "user:list"])
    _, headers = await login("index-user", "index-pass-1")

    response = await client.get("/api/schema", headers=headers)
    assert response.status_code == 200
    modules = {item["module"]: item["name"] for item in response.json()["data"]}
    # toy has no handwritten page, so it is dynamic; user has one.
    assert "toy" in modules
    assert "user" not in modules


async def test_module_index_hides_modules_without_list_permission(
    client, make_user, login
):
    await make_user("no-index", "no-index-pass-1", ["toy:create"])
    _, headers = await login("no-index", "no-index-pass-1")

    response = await client.get("/api/schema", headers=headers)
    assert response.status_code == 200
    assert response.json()["data"] == []


async def test_module_index_requires_authentication(client):
    response = await client.get("/api/schema")
    assert response.status_code in (401, 403)
