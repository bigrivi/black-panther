"""CF-1: the definition module exposes CRUD routes but never deletes."""

import pytest

pytestmark = pytest.mark.integration


async def test_definitions_can_be_created_and_listed(client, make_user, login):
    await make_user(
        "cf-writer", "cf-writer-pass-1", ["custom_field:create", "custom_field:list"]
    )
    response, headers = await login("cf-writer", "cf-writer-pass-1")
    assert response.status_code == 200, response.text

    created = await client.post(
        "/api/custom-field",
        headers=headers,
        json={
            "entity": "toy",
            "key": "color",
            "type": "text",
            "label": {"en": "Color", "zh": "颜色"},
            "sort_order": 1,
        },
    )
    assert created.status_code == 200, created.text
    body = created.json()["data"]
    assert body["key"] == "color"
    assert body["status"] == "active"
    assert body["filterable"] is False

    listed = await client.get("/api/custom-field", headers=headers)
    assert listed.status_code == 200, listed.text
    assert [row["key"] for row in listed.json()["data"]] == ["color"]


async def test_no_delete_route_is_registered(client):
    paths = client._transport.app.openapi()["paths"]
    custom_field = {p: ops for p, ops in paths.items() if "custom-field" in p}

    assert "/api/custom-field" in custom_field
    assert all("delete" not in ops for ops in custom_field.values())
    assert not any("{ids}" in path for path in custom_field)
    assert "/api/custom-field/bulk" not in custom_field
