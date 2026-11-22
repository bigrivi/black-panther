"""P5-4: recycle bin listing, restore, purge and retention."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.database.core import SessionLocal
from app.modules.audit_log.models import AuditLog
from app.modules.event_bus.models import EventOutbox
from app.modules.position.models import Position
from app.modules.recycle_bin.service import purge_expired
from app.modules.toy.models import Toy
from app.utils.datetime import now

pytestmark = pytest.mark.integration

PERMS = [
    "toy:create",
    "toy:list",
    "toy:show",
    "toy:edit",
    "toy:delete",
    "toy:recycle",
    "toy:restore",
    "toy:purge",
    "position:recycle",
    "position:restore",
    "position:purge",
]


async def _user(
    make_user, login, name: str = "rb-user", perms: list[str] | None = None
):
    user = await make_user(name, f"{name}-pass", perms or PERMS)
    response, headers = await login(name, f"{name}-pass")
    assert response.status_code == 200, response.text
    return user, headers


async def _position(name: str = "rb-position") -> int:
    async with SessionLocal() as session:
        row = Position(name=name, code=name)
        session.add(row)
        await session.commit()
        return row.id


async def _toy(position_id: int, label: str = "rb-toy") -> int:
    async with SessionLocal() as session:
        row = Toy(text1=label, text2=label, position_id=position_id)
        session.add(row)
        await session.commit()
        return row.id


async def _soft_delete(model, row_id: int, *, when: datetime | None = None) -> None:
    async with SessionLocal() as session:
        await session.execute(
            update(model).where(model.id == row_id).values(expiry_at=when or now())
        )
        await session.commit()


async def test_deleted_row_leaves_list_enters_recycle_and_restores(
    client, make_user, login
):
    user, headers = await _user(make_user, login)
    position_id = await _position("rb-cycle")
    toy_id = await _toy(position_id, "rb-cycle")

    deleted = await client.delete(f"/api/toy/{toy_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text

    normal = await client.get("/api/toy", headers=headers)
    assert toy_id not in [row["id"] for row in normal.json()["data"]]
    detail = await client.get(f"/api/toy/{toy_id}", headers=headers)
    assert detail.status_code == 404, detail.text

    recycle = await client.get("/api/recycle_bin/toy", headers=headers)
    assert recycle.status_code == 200, recycle.text
    items = recycle.json()["data"]["items"]
    assert [row["id"] for row in items] == [toy_id]
    assert items[0]["deleted_at"]
    assert items[0]["deleted_by"] == user.login_name

    restored = await client.post(
        "/api/recycle_bin/toy/restore", headers=headers, json={"ids": [toy_id]}
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["data"]["restored"] == [toy_id]
    assert restored.json()["data"]["failed"] == []

    back = await client.get("/api/toy", headers=headers)
    assert toy_id in [row["id"] for row in back.json()["data"]]

    async with SessionLocal() as session:
        actions = set(
            await session.scalars(
                select(AuditLog.action).where(
                    AuditLog.entity == "toy", AuditLog.entity_id == toy_id
                )
            )
        )
        event_types = set(
            await session.scalars(
                select(EventOutbox.event_type).where(
                    EventOutbox.event_type == "toy.restored"
                )
            )
        )
    assert {"delete", "restore"} <= actions
    assert "toy.restored" in event_types


async def test_restore_reports_deleted_parent(client, make_user, login):
    _, headers = await _user(make_user, login, "rb-parent")
    position_id = await _position("rb-parent")
    toy_id = await _toy(position_id, "rb-parent")

    await _soft_delete(Position, position_id)
    await _soft_delete(Toy, toy_id)

    blocked = await client.post(
        "/api/recycle_bin/toy/restore", headers=headers, json={"ids": [toy_id]}
    )
    assert blocked.status_code == 200, blocked.text
    failed = blocked.json()["data"]["failed"]
    assert failed[0]["code"] == "parent_deleted"

    await client.post(
        "/api/recycle_bin/position/restore",
        headers=headers,
        json={"ids": [position_id]},
    )
    allowed = await client.post(
        "/api/recycle_bin/toy/restore", headers=headers, json={"ids": [toy_id]}
    )
    assert allowed.json()["data"]["restored"] == [toy_id]


async def test_purge_requires_matching_confirm_count(client, make_user, login):
    _, headers = await _user(make_user, login, "rb-purge")
    position_id = await _position("rb-purge")
    toy_id = await _toy(position_id, "rb-purge")
    await _soft_delete(Toy, toy_id)

    mismatch = await client.post(
        "/api/recycle_bin/toy/purge",
        headers=headers,
        json={"ids": [toy_id], "confirm_count": 2},
    )
    assert mismatch.status_code == 400, mismatch.text

    purged = await client.post(
        "/api/recycle_bin/toy/purge",
        headers=headers,
        json={"ids": [toy_id], "confirm_count": 1},
    )
    assert purged.status_code == 200, purged.text
    assert purged.json()["data"]["purged"] == [toy_id]

    async with SessionLocal() as session:
        assert await session.get(Toy, toy_id) is None

    again = await client.post(
        "/api/recycle_bin/toy/purge",
        headers=headers,
        json={"ids": [toy_id], "confirm_count": 1},
    )
    assert again.json()["data"]["failed"][0]["code"] == "not_found"


async def test_purge_reports_rows_still_in_use(client, make_user, login):
    _, headers = await _user(make_user, login, "rb-inuse")
    position_id = await _position("rb-inuse")
    await _toy(position_id, "rb-inuse")
    await _soft_delete(Position, position_id)

    response = await client.post(
        "/api/recycle_bin/position/purge",
        headers=headers,
        json={"ids": [position_id], "confirm_count": 1},
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["failed"][0]["code"] == "in_use"


async def test_permissions_are_checked(client, make_user, login):
    _, headers = await _user(make_user, login, "rb-denied", ["toy:list"])

    listed = await client.get("/api/recycle_bin/toy", headers=headers)
    assert listed.status_code == 403, listed.text

    restored = await client.post(
        "/api/recycle_bin/toy/restore", headers=headers, json={"ids": [1]}
    )
    assert restored.status_code == 403, restored.text


async def test_retention_skips_excluded_modules(client, make_user, login):
    _, headers = await _user(make_user, login, "rb-retention")
    position_id = await _position("rb-retention")
    old_toy = await _toy(position_id, "rb-old")
    fresh_toy = await _toy(position_id, "rb-fresh")
    moment = datetime(2026, 11, 21, 12, 0, 0)
    await _soft_delete(Toy, old_toy, when=moment - timedelta(days=90))
    await _soft_delete(Toy, fresh_toy, when=moment - timedelta(days=1))

    from app.modules.resource.models import Resource

    async with SessionLocal() as session:
        excluded = Resource(name="rb-excluded", key="rb-excluded")
        session.add(excluded)
        await session.commit()
        excluded_id = excluded.id
    await _soft_delete(Resource, excluded_id, when=moment - timedelta(days=90))

    removed = await purge_expired(days=30, moment=moment)
    assert removed.get("toy") == 1

    async with SessionLocal() as session:
        assert await session.get(Toy, old_toy) is None
        assert await session.get(Toy, fresh_toy) is not None
        assert await session.get(Resource, excluded_id) is not None
