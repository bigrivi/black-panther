"""Dictionary fields on enum items: status, single default, tag."""

import pytest

pytestmark = pytest.mark.integration

PERMS = [
    "enum:create",
    "enum:list",
    "enum:show",
    "enum:create-item",
    "enum:edit-item",
    "enum:show-item",
]


async def _admin(make_user, login):
    await make_user("dict-admin", "dict-admin-pass", PERMS)
    response, headers = await login("dict-admin", "dict-admin-pass")
    assert response.status_code == 200, response.text
    return headers


async def test_second_default_clears_the_first(client, make_user, login):
    headers = await _admin(make_user, login)
    created = await client.post(
        "/api/enum",
        json={"name": "Dict", "key": "dict_test"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    enum_id = created.json()["data"]["id"]

    async def create_item(name, value, **extra):
        payload = {
            "name": name,
            "value": value,
            "sort": 1,
            "enum_id": enum_id,
            **extra,
        }
        response = await client.post(
            f"/api/enum/{enum_id}/item", json=payload, headers=headers
        )
        assert response.status_code == 200, response.text
        return response.json()["data"]

    first = await create_item("One", "1", is_default=True, tag="success")
    assert first["is_default"] is True
    assert first["tag"] == "success"
    assert first["status"] is True

    second = await create_item("Two", "2", is_default=True, status=False)
    assert second["is_default"] is True
    assert second["status"] is False

    fetched = await client.get(f"/api/enum/{enum_id}", headers=headers)
    assert fetched.status_code == 200, fetched.text
    items = {item["value"]: item for item in fetched.json()["data"]["items"]}
    assert items["1"]["is_default"] is False
    assert items["2"]["is_default"] is True
