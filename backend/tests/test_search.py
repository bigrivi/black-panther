"""P5-9: global search permissions, escaping and soft delete."""

import pytest
from sqlalchemy import update

from app.database.core import SessionLocal
from app.modules.parameter.models import Parameter
from app.modules.search.service import search

pytestmark = pytest.mark.integration


class _User:
    def __init__(self, permissions):
        self.id = 1
        self.permissions = permissions


async def _seed():
    async with SessionLocal() as session:
        for name in ("alpha", "a_b", "100%", "gone"):
            session.add(Parameter(name=name, key=name, value="1"))
        await session.commit()
        await session.execute(
            update(Parameter)
            .where(Parameter.name == "gone")
            .values(expiry_at=__import__("app.utils.datetime", fromlist=["now"]).now())
        )
        await session.commit()


async def test_search_filters_permissions_and_soft_deleted(_database):
    await _seed()
    result = await search("alpha", _User(["parameter:list"]))
    assert [item["title"] for item in result["items"]] == ["alpha"]

    none = await search("alpha", _User([]))
    assert none["items"] == []


async def test_special_characters_are_literal(_database):
    await _seed()
    user = _User(["parameter:list"])
    underscore = await search("a_b", user)
    assert {item["title"] for item in underscore["items"]} == {"a_b"}
    percent = await search("100%", user)
    assert {item["title"] for item in percent["items"]} == {"100%"}


async def test_short_query_is_rejected(client, make_user, login):
    await make_user("search-user", "search-user-pass", ["parameter:list"])
    _, headers = await login("search-user", "search-user-pass")
    for value in ("a", "   "):
        response = await client.get("/api/search", params={"q": value}, headers=headers)
        assert response.status_code == 400, response.text


async def test_search_covers_searchable_custom_fields_only(_database, monkeypatch):
    from uuid import uuid4

    from sqlalchemy import delete

    from app.modules.custom_field.models import CustomFieldDef
    from app.modules.custom_field.registry import custom_field_registry
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    monkeypatch.setattr(
        "app.modules.search.service.settings.SEARCH_MAX_MODULES", 100, raising=True
    )
    token = uuid4().hex[:8]
    keys = {
        "readable": f"nick_{token}",
        "unsearchable": f"note_{token}",
        "hidden": f"hidden_{token}",
    }
    async with SessionLocal() as session:
        session.add_all(
            [
                CustomFieldDef(
                    entity="toy",
                    key=keys["readable"],
                    type="text",
                    label={"en": "nickname"},
                    searchable=True,
                ),
                CustomFieldDef(
                    entity="toy",
                    key=keys["unsearchable"],
                    type="text",
                    label={"en": "note"},
                ),
                CustomFieldDef(
                    entity="toy",
                    key=keys["hidden"],
                    type="text",
                    label={"en": "hidden"},
                    searchable=True,
                    read_roles=[999],
                ),
            ]
        )
        position = Position(
            name=f"search-cf-pos-{token}", code=f"search-cf-pos-{token}"
        )
        session.add(position)
        await session.flush()
        toy = Toy(
            text1=f"cf-toy-{token}",
            text2=f"cf-toy-{token}",
            position_id=position.id,
            custom_data={
                keys["readable"]: f"kumquat-{token}",
                keys["unsearchable"]: f"quince-{token}",
                keys["hidden"]: f"damson-{token}",
            },
        )
        session.add(toy)
        await session.commit()
        position_id = position.id
        toy_id = toy.id
    custom_field_registry.invalidate("toy")

    try:
        user = _User(["toy:list"])
        found = await search(f"kumquat-{token}", user)
        assert [(item["module"], item["id"]) for item in found["items"]] == [
            ("toy", toy_id)
        ]
        assert (await search(f"quince-{token}", user))["items"] == []
        assert (await search(f"damson-{token}", user))["items"] == []
    finally:
        async with SessionLocal() as session:
            await session.execute(delete(Toy).where(Toy.text2 == f"cf-toy-{token}"))
            await session.execute(delete(Position).where(Position.id == position_id))
            await session.execute(
                delete(CustomFieldDef).where(
                    CustomFieldDef.key.in_(list(keys.values()))
                )
            )
            await session.commit()
        custom_field_registry.invalidate("toy")
