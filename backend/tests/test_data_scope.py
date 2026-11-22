"""P4-7: row level data scope.

Four scopes (all / department and below / department / self) must apply to
every verb: list, detail, update and delete. Unrelated modules keep their
current behaviour, and a create request cannot choose its own owner.
"""

import pytest

pytestmark = pytest.mark.integration

ALL = 1
DEPARTMENT_AND_BELOW = 2
DEPARTMENT = 3
SELF = 4


async def _seed_departments() -> tuple[int, int, int]:
    """Create root / child / other departments and return their ids."""
    from app.database.core import SessionLocal
    from app.modules.department.models import Department

    async with SessionLocal() as session:
        root = Department(name="scope-root", sort=0)
        session.add(root)
        await session.flush()
        root.path = f",{root.id},"
        child = Department(name="scope-child", parent_id=root.id, sort=0)
        session.add(child)
        await session.flush()
        child.path = f"{root.path}{child.id},"
        other = Department(name="scope-other", sort=0)
        session.add(other)
        await session.flush()
        other.path = f",{other.id},"
        await session.commit()
        return root.id, child.id, other.id


async def _seed_toys(
    root_id: int, child_id: int, other_id: int, owner_id: int, outsider_id: int
) -> dict[str, int]:
    """Insert one toy per scope bucket, returning ``name -> id``.

    ``orphan`` has no ``created_by``: it models data that predates P4-7.
    """
    from app.database.core import SessionLocal
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    async with SessionLocal() as session:
        position = Position(name="scope-position", code="scope-position")
        session.add(position)
        await session.flush()
        rows = {
            "own": (owner_id, root_id),
            "dept": (outsider_id, root_id),
            "child": (outsider_id, child_id),
            "other": (outsider_id, other_id),
            "orphan": (None, root_id),
        }
        ids: dict[str, int] = {}
        for name, (created_by, department_id) in rows.items():
            toy = Toy(
                text1=name,
                text2="",
                position_id=position.id,
                department_id=department_id,
                created_by=created_by,
            )
            session.add(toy)
            await session.flush()
            ids[name] = toy.id
        await session.commit()
        return ids


async def _list_names(client, headers) -> set[str]:
    response = await client.get("/api/toy", headers=headers)
    assert response.status_code == 200, response.text
    return {item["text1"] for item in response.json()["data"]}


async def _toy_row(toy_id: int) -> dict:
    from app.database.core import SessionLocal
    from app.modules.toy.models import Toy

    async with SessionLocal() as session:
        toy = await session.get(Toy, toy_id)
        assert toy is not None
        return {
            "text1": toy.text1,
            "created_by": toy.created_by,
            "department_id": toy.department_id,
            "deleted": toy.expiry_at is not None,
        }


async def _add_scope_role(
    user_id: int, data_scope: int, *, expired: bool = False
) -> None:
    """Give ``user_id`` a second role with the same actions, new scope."""
    from datetime import datetime, timedelta

    from sqlalchemy import select

    from app.common.model.link import RoleActionLink
    from app.database.core import SessionLocal
    from app.modules.role.models import Role
    from app.modules.user.models import UserRoleLink

    async with SessionLocal() as session:
        first_role_id = await session.scalar(
            select(UserRoleLink.role_id).where(UserRoleLink.user_id == user_id)
        )
        role = Role(
            name=f"extra-role-{user_id}-{data_scope}",
            code=None,
            valid_state=True,
            data_scope=data_scope,
        )
        if expired:
            role.expiry_at = datetime.now() - timedelta(days=1)
        session.add(role)
        await session.flush()
        action_ids = list(
            await session.scalars(
                select(RoleActionLink.action_id).where(
                    RoleActionLink.role_id == first_role_id
                )
            )
        )
        for action_id in action_ids:
            session.add(RoleActionLink(role_id=role.id, action_id=action_id))
        session.add(UserRoleLink(user_id=user_id, role_id=role.id))
        await session.commit()


@pytest.mark.parametrize(
    ("scope", "visible"),
    [
        (ALL, {"own", "dept", "child", "other", "orphan"}),
        (DEPARTMENT_AND_BELOW, {"own", "dept", "child", "orphan"}),
        (DEPARTMENT, {"own", "dept", "orphan"}),
        (SELF, {"own"}),
    ],
)
async def test_every_verb_honours_the_scope(client, make_user, login, scope, visible):
    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        f"scope-{scope}",
        "password-123",
        ["toy:list", "toy:show", "toy:edit", "toy:delete"],
        department_id=root_id,
        data_scope=scope,
    )
    outsider = await make_user(f"scope-out-{scope}", "password-123")
    ids = await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    response, headers = await login(f"scope-{scope}", "password-123")
    assert response.status_code == 200, response.text

    assert await _list_names(client, headers) == visible

    for name, toy_id in ids.items():
        expected = 200 if name in visible else 404

        detail = await client.get(f"/api/toy/{toy_id}", headers=headers)
        assert detail.status_code == expected, (name, detail.text)

        updated = await client.put(
            f"/api/toy/{toy_id}", json={"text1": f"{name}-updated"}, headers=headers
        )
        assert updated.status_code == expected, (name, updated.text)
        row = await _toy_row(toy_id)
        assert row["text1"] == (f"{name}-updated" if name in visible else name), name

        deleted = await client.delete(f"/api/toy/{toy_id}", headers=headers)
        assert deleted.status_code == expected, (name, deleted.text)
        assert (await _toy_row(toy_id))["deleted"] is (name in visible), name


async def test_batch_delete_rejects_out_of_scope_rows(client, make_user, login):
    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        "scope-batch",
        "password-123",
        ["toy:list", "toy:delete"],
        department_id=root_id,
        data_scope=SELF,
    )
    outsider = await make_user("scope-batch-out", "password-123")
    ids = await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    response, headers = await login("scope-batch", "password-123")
    assert response.status_code == 200, response.text

    mixed = await client.delete(
        f"/api/toy/{ids['own']},{ids['other']}", headers=headers
    )
    assert mixed.status_code == 404, mixed.text
    assert (await _toy_row(ids["own"]))["deleted"] is False

    own = await client.delete(f"/api/toy/{ids['own']}", headers=headers)
    assert own.status_code == 200, own.text
    assert (await _toy_row(ids["own"]))["deleted"] is True


async def test_create_stamps_the_owner_and_forces_the_department(
    client, make_user, login
):
    root_id, _, other_id = await _seed_departments()
    user = await make_user(
        "scope-creator",
        "password-123",
        ["toy:create"],
        department_id=root_id,
        data_scope=SELF,
    )
    response, headers = await login("scope-creator", "password-123")
    assert response.status_code == 200, response.text
    position = await _seed_position()

    created = await client.post(
        "/api/toy",
        json={
            "text1": "created",
            "text2": "",
            "position_id": position,
            "department_id": other_id,
            "details": [],
            "created_by": 999999,
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    row = await _toy_row(created.json()["data"]["id"])
    assert row["created_by"] == user.id
    assert row["department_id"] == root_id


async def test_all_scope_create_keeps_the_requested_department(
    client, make_user, login
):
    root_id, _, other_id = await _seed_departments()
    await make_user(
        "scope-creator-all",
        "password-123",
        ["toy:create"],
        department_id=root_id,
        data_scope=ALL,
    )
    response, headers = await login("scope-creator-all", "password-123")
    assert response.status_code == 200, response.text
    position = await _seed_position()

    created = await client.post(
        "/api/toy",
        json={
            "text1": "created-all",
            "text2": "",
            "position_id": position,
            "department_id": other_id,
            "details": [],
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    assert (await _toy_row(created.json()["data"]["id"]))["department_id"] == other_id


async def _seed_position() -> int:
    from app.database.core import SessionLocal
    from app.modules.position.models import Position

    async with SessionLocal() as session:
        position = Position(name="scope-position", code="scope-position")
        session.add(position)
        await session.commit()
        await session.refresh(position)
        return position.id


async def test_roles_are_unioned(client, make_user, login):
    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        "scope-union",
        "password-123",
        ["toy:list"],
        department_id=root_id,
        data_scope=SELF,
    )
    outsider = await make_user("scope-union-out", "password-123")
    await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    await _add_scope_role(user.id, DEPARTMENT_AND_BELOW)
    response, headers = await login("scope-union", "password-123")
    assert response.status_code == 200, response.text

    assert await _list_names(client, headers) == {"own", "dept", "child", "orphan"}


async def test_expired_roles_do_not_widen_the_scope(client, make_user, login):
    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        "scope-expired",
        "password-123",
        ["toy:list"],
        department_id=root_id,
        data_scope=SELF,
    )
    outsider = await make_user("scope-expired-out", "password-123")
    await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    await _add_scope_role(user.id, ALL, expired=True)
    response, headers = await login("scope-expired", "password-123")
    assert response.status_code == 200, response.text

    assert await _list_names(client, headers) == {"own"}


async def test_superuser_bypasses_the_scope(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        "scope-super",
        "password-123",
        ["toy:list"],
        department_id=root_id,
        data_scope=SELF,
    )
    outsider = await make_user("scope-super-out", "password-123")
    await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    async with SessionLocal() as session:
        row = await session.get(User, user.id)
        row.is_superuser = True
        session.add(row)
        await session.commit()
    response, headers = await login("scope-super", "password-123")
    assert response.status_code == 200, response.text

    assert await _list_names(client, headers) == {
        "own",
        "dept",
        "child",
        "other",
        "orphan",
    }


async def test_department_scope_without_a_department_sees_nothing(
    client, make_user, login
):
    root_id, child_id, other_id = await _seed_departments()
    user = await make_user(
        "scope-no-dept",
        "password-123",
        ["toy:list"],
        department_id=None,
        data_scope=DEPARTMENT,
    )
    outsider = await make_user("scope-no-dept-out", "password-123")
    await _seed_toys(root_id, child_id, other_id, user.id, outsider.id)
    response, headers = await login("scope-no-dept", "password-123")
    assert response.status_code == 200, response.text

    assert await _list_names(client, headers) == set()


async def test_modules_without_ownership_are_not_filtered(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    async with SessionLocal() as session:
        session.add(Parameter(name="scope-param", key="scope-param", value="v1"))
        await session.commit()
    await make_user(
        "scope-param-reader", "password-123", ["parameter:list"], data_scope=SELF
    )
    response, headers = await login("scope-param-reader", "password-123")
    assert response.status_code == 200, response.text

    listing = await client.get("/api/parameter", headers=headers)
    assert listing.status_code == 200, listing.text
    assert [item["key"] for item in listing.json()["data"]] == ["scope-param"]


async def test_logs_are_limited_to_the_callers_rows(client, make_user, login):
    from datetime import datetime

    from app.database.core import SessionLocal
    from app.modules.login_log.models import LoginLog

    owner = await make_user("scope-log-owner", "password-123")
    reader = await make_user(
        "scope-log-reader", "password-123", ["login_log:list"], data_scope=SELF
    )
    async with SessionLocal() as session:
        for trace_id, user_id in (
            ("reader-seed", reader.id),
            ("owner-seed", owner.id),
        ):
            session.add(
                LoginLog(
                    trace_id=trace_id,
                    user_name="seed",
                    user_id=user_id,
                    ip="127.0.0.1",
                    user_agent="pytest",
                    login_time=datetime.now(),
                    status=1,
                )
            )
        await session.commit()
    response, headers = await login("scope-log-reader", "password-123")
    assert response.status_code == 200, response.text

    listing = await client.get("/api/login_log", headers=headers)
    assert listing.status_code == 200, listing.text
    items = listing.json()["data"]
    assert items, items
    trace_ids = {item["trace_id"] for item in items}
    assert "reader-seed" in trace_ids
    assert "owner-seed" not in trace_ids
    assert {item["user_id"] for item in items} == {reader.id}


async def test_new_roles_default_to_the_self_scope():
    from app.modules.role.enums import DataScope
    from app.modules.role.models import Role

    role = Role(name="default-scope", code="default-scope")

    assert role.data_scope == DataScope.SELF
