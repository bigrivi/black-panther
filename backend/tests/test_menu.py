"""Database-driven menus: seed tree, permission filtering, CRUD guards."""

import pytest

from app.database.core import SessionLocal
from app.modules.menu.seed import seed_menu
from app.modules.menu.service import get_menu_tree

pytestmark = pytest.mark.integration

PERMS = [
    "menu:list",
    "menu:show",
    "menu:create",
    "menu:edit",
    "menu:delete",
    "user:list",
]


class _User:
    def __init__(self, permissions, is_superuser=False):
        self.permissions = permissions
        self.is_superuser = is_superuser


async def _seed():
    async with SessionLocal() as session:
        await seed_menu(session)
        await session.commit()


async def test_seed_is_idempotent(_database):
    await _seed()
    async with SessionLocal() as session:
        assert await seed_menu(session) is False


async def test_tree_filters_by_permission(_database):
    await _seed()
    user = _User(["user:list"])
    tree = await get_menu_tree(user)
    names = [node["name"] for node in tree]
    assert names == ["system_manager"]
    children = [child["name"] for child in tree[0]["children"]]
    assert children == ["user"]


async def test_tree_superuser_sees_all(_database):
    await _seed()
    tree = await get_menu_tree(_User([], is_superuser=True))
    parents = {node["name"]: node for node in tree}
    assert set(parents) == {"system_manager", "business_modules"}
    system_children = [c["name"] for c in parents["system_manager"]["children"]]
    assert "user" in system_children
    assert "menu" in system_children
    business_children = [c["name"] for c in parents["business_modules"]["children"]]
    assert "toy" in business_children
    assert "task" not in business_children
    assert "announcement" not in business_children


async def test_create_and_delete_guards(client, make_user, login):
    await make_user("menu-admin", "menu-admin-pass", PERMS)
    response, headers = await login("menu-admin", "menu-admin-pass")
    assert response.status_code == 200, response.text

    created = await client.post(
        "/api/menu",
        json={
            "name": "custom_node",
            "label_key": "menus.system.user",
            "path": "/users",
            "sort": 999,
            "visible": True,
            "parent_id": None,
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    node_id = created.json()["data"]["id"]

    tree = await client.get("/api/menu/tree", headers=headers)
    assert tree.status_code == 200, tree.text
    assert any(node["name"] == "custom_node" for node in tree.json()["data"])

    # Parent with children cannot be deleted.
    await _seed()
    parents = await client.get("/api/menu?size=50", headers=headers)
    payload = parents.json()["data"]
    rows = payload["items"] if isinstance(payload, dict) else payload
    system_id = next(
        row["id"] for row in rows if row["name"] == "system_manager"
    )
    refused = await client.delete(f"/api/menu/{system_id}", headers=headers)
    assert refused.status_code == 400, refused.text

    deleted = await client.delete(f"/api/menu/{node_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
