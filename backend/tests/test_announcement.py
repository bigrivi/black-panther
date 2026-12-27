"""Announcements: scope visibility, read tracking, admin permissions."""

import pytest

from app.database.core import SessionLocal
from app.modules.department.models import Department

pytestmark = pytest.mark.integration

ADMIN_PERMS = [
    "announcement:list",
    "announcement:create",
    "announcement:edit",
    "announcement:delete",
]


async def _login(make_user, login, name, perms=None, department_id=None):
    await make_user(name, f"{name}-pass", perms or [], department_id=department_id)
    response, headers = await login(name, f"{name}-pass")
    assert response.status_code == 200, response.text
    return headers


async def _department(name: str) -> int:
    async with SessionLocal() as session:
        row = Department(name=name, sort=0)
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return row.id


async def _create(headers, client, **overrides):
    payload = {"title": "Hello", "body": "Notice body", "scope_type": "all"}
    payload.update(overrides)
    response = await client.post("/api/announcement", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def test_all_scope_visible_and_read_tracking(client, make_user, login):
    admin = await _login(make_user, login, "ann-admin", ADMIN_PERMS)
    member = await _login(make_user, login, "ann-member")
    created = await _create(admin, client)

    mine = await client.get("/api/announcement/mine", headers=member)
    assert mine.status_code == 200, mine.text
    items = mine.json()["data"]
    assert [item["id"] for item in items] == [created["id"]]
    assert items[0]["read"] is False

    count = await client.get("/api/announcement/unread_count", headers=member)
    assert count.json()["data"] == {"count": 1}

    # Marking read is idempotent.
    for _ in range(2):
        read = await client.post(
            f"/api/announcement/{created['id']}/read", headers=member
        )
        assert read.status_code == 200, read.text
    count = await client.get("/api/announcement/unread_count", headers=member)
    assert count.json()["data"] == {"count": 0}


async def test_department_and_user_scopes_filter_visibility(client, make_user, login):
    admin = await _login(make_user, login, "ann-scope-admin", ADMIN_PERMS)
    dept_a = await _department("ann-dept-a")
    dept_b = await _department("ann-dept-b")
    member_a = await _login(make_user, login, "ann-member-a", department_id=dept_a)
    member_b = await _login(make_user, login, "ann-member-b", department_id=dept_b)
    dept_notice = await _create(
        admin,
        client,
        title="Dept only",
        scope_type="department",
        scope_ids=[dept_a],
    )

    for headers, expected in ((member_a, [dept_notice["id"]]), (member_b, [])):
        mine = await client.get("/api/announcement/mine", headers=headers)
        assert [item["id"] for item in mine.json()["data"]] == expected

    # A user outside a user-scoped announcement cannot even mark it read.
    async with SessionLocal() as session:
        from app.modules.user.models import User

        member_a_id = (
            await session.scalar(
                __import__("sqlmodel")
                .select(User)
                .where(User.login_name == "ann-member-a")
            )
        ).id
    user_notice = await _create(
        admin,
        client,
        title="User only",
        scope_type="users",
        scope_ids=[member_a_id],
    )
    mine_b = await client.get("/api/announcement/mine", headers=member_b)
    assert user_notice["id"] not in [i["id"] for i in mine_b.json()["data"]]
    read = await client.post(
        f"/api/announcement/{user_notice['id']}/read", headers=member_b
    )
    assert read.status_code == 404, read.text


async def test_admin_endpoints_require_permission_and_delete_hides(
    client, make_user, login
):
    admin = await _login(make_user, login, "ann-del-admin", ADMIN_PERMS)
    member = await _login(make_user, login, "ann-del-member")
    created = await _create(admin, client)

    forbidden = await client.post(
        "/api/announcement",
        json={"title": "x", "body": "y", "scope_type": "all"},
        headers=member,
    )
    assert forbidden.status_code == 403, forbidden.text

    deleted = await client.delete(f"/api/announcement/{created['id']}", headers=admin)
    assert deleted.status_code == 200, deleted.text
    mine = await client.get("/api/announcement/mine", headers=member)
    assert mine.json()["data"] == []
    admin_list = await client.get("/api/announcement", headers=admin)
    assert admin_list.json()["data"] == []


async def test_scoped_announcement_requires_scope_ids(client, make_user, login):
    admin = await _login(make_user, login, "ann-bad-admin", ADMIN_PERMS)
    response = await client.post(
        "/api/announcement",
        json={"title": "x", "body": "y", "scope_type": "department"},
        headers=admin,
    )
    assert response.status_code == 400, response.text
