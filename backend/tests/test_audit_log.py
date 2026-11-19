"""P4-8: field-level change history.

The collector runs on session events, so the tests drive it through the same
ORM paths the application uses (a plain ``SessionLocal`` write, the profile
endpoint, a bulk delete) rather than calling the collector directly.
"""

import pytest
from sqlalchemy import delete, select

pytestmark = pytest.mark.integration


async def _rows(**filters) -> list:
    from app.database.core import SessionLocal
    from app.modules.audit_log.models import AuditLog

    async with SessionLocal() as session:
        stmt = select(AuditLog).order_by(AuditLog.id)
        for key, value in filters.items():
            stmt = stmt.where(getattr(AuditLog, key) == value)
        return list(await session.scalars(stmt))


async def _clear() -> None:
    from app.database.core import SessionLocal
    from app.modules.audit_log.models import AuditLog

    async with SessionLocal() as session:
        await session.execute(delete(AuditLog))
        await session.commit()


async def _new_parameter(key: str, value: str) -> int:
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    async with SessionLocal() as session:
        parameter = Parameter(name=key, key=key, value=value)
        session.add(parameter)
        await session.commit()
        await session.refresh(parameter)
        return parameter.id


async def test_update_records_exactly_the_changed_field(_database):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    await _clear()
    parameter_id = await _new_parameter("audit-probe", "before")
    await _clear()

    async with SessionLocal() as session:
        parameter = await session.get(Parameter, parameter_id)
        parameter.value = "after"
        await session.commit()

    rows = await _rows(entity="parameter", entity_id=parameter_id)
    assert len(rows) == 1
    assert rows[0].action == "update"
    assert rows[0].actor_type == "system"
    assert rows[0].changes == [{"field": "value", "old": "before", "new": "after"}]


async def test_create_records_the_inserted_values(_database):
    await _clear()
    parameter_id = await _new_parameter("audit-created", "v1")

    rows = await _rows(entity="parameter", entity_id=parameter_id)
    assert [row.action for row in rows] == ["create"]
    fields = {change["field"] for change in rows[0].changes}
    assert {"name", "key", "value"} <= fields
    assert "created_at" not in fields and "updated_at" not in fields


async def test_password_change_masks_the_value(client, make_user, login, _database):
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    user = await make_user("audit-password", "password-123")
    _, headers = await login("audit-password", "password-123")
    await _clear()

    response = await client.post(
        "/api/user/reset_password",
        headers=headers,
        json={"old_pwd": "password-123", "new_pwd": "password-456"},
    )
    assert response.status_code == 200, response.text

    rows = await _rows(entity="user", entity_id=user.id, action="update")
    assert len(rows) == 1
    changes = {change["field"]: change for change in rows[0].changes}
    # The new hash and the password-modification stamp both change.
    assert set(changes) == {"password", "last_pwd_modify_date"}
    assert changes["password"]["old"] == "***"
    assert changes["password"]["new"] == "***"

    async with SessionLocal() as session:
        stored = await session.get(User, user.id)
        assert stored.password != "password-456"


async def test_rollback_discards_the_audit_row(_database):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    await _clear()
    parameter_id = await _new_parameter("audit-rollback", "before")
    await _clear()

    async with SessionLocal() as session:
        parameter = await session.get(Parameter, parameter_id)
        parameter.value = "never-committed"
        await session.flush()
        await session.rollback()

    assert await _rows(entity="parameter", entity_id=parameter_id) == []


async def test_audit_exclude_opt_out(_database):
    from sqlmodel import Field, SQLModel

    from app.common.model import BaseMixin
    from app.database.core import SessionLocal, engine

    class IgnoredProbe(BaseMixin, table=True):
        __tablename__ = "audit_ignored_probe"
        __audit_exclude__ = True
        __audit_exclude_fields__ = ()

        label: str = Field()

    async with engine.begin() as conn:
        await conn.run_sync(IgnoredProbe.__table__.create, checkfirst=True)
    try:
        await _clear()
        async with SessionLocal() as session:
            session.add(IgnoredProbe(label="x"))
            await session.commit()
        assert await _rows(entity="audit_ignored_probe") == []
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(IgnoredProbe.__table__.drop, checkfirst=True)
        SQLModel.metadata.remove(IgnoredProbe.__table__)


async def test_failed_audit_write_does_not_fail_the_request(
    client, make_user, login, monkeypatch
):
    from app.modules.audit_log import collector

    def _broken(*_args, **_kwargs):
        raise RuntimeError("audit table is unavailable")

    monkeypatch.setattr(collector, "insert", _broken, raising=True)

    user = await make_user("audit-degrade", "password-123")
    _, headers = await login("audit-degrade", "password-123")

    response = await client.put(
        "/api/user/profile", headers=headers, json={"user_name": "Still works"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["user_name"] == "Still works"

    from app.database.core import SessionLocal
    from app.modules.user.models import User

    async with SessionLocal() as session:
        assert (await session.get(User, user.id)).user_name == "Still works"


async def test_delete_records_the_removed_record(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    await make_user("audit-deleter", "password-123", ["parameter:delete"])
    _, headers = await login("audit-deleter", "password-123")
    parameter_id = await _new_parameter("audit-deleted", "gone")
    await _clear()

    response = await client.delete(f"/api/parameter/{parameter_id}", headers=headers)
    assert response.status_code == 200, response.text

    rows = await _rows(entity="parameter", entity_id=parameter_id)
    assert [row.action for row in rows] == ["delete"]
    changes = {change["field"]: change for change in rows[0].changes}
    assert changes["value"]["old"] == "gone"
    assert changes["value"]["new"] is None

    async with SessionLocal() as session:
        # Deletes are soft (``expiry_at``) in this project, so the row survives.
        assert (await session.get(Parameter, parameter_id)).expiry_at is not None


async def test_orm_delete_records_the_removed_record(_database):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    await _clear()
    parameter_id = await _new_parameter("audit-orm-deleted", "gone")
    await _clear()

    async with SessionLocal() as session:
        await session.delete(await session.get(Parameter, parameter_id))
        await session.commit()

    rows = await _rows(entity="parameter", entity_id=parameter_id)
    assert [row.action for row in rows] == ["delete"]
    changes = {change["field"]: change for change in rows[0].changes}
    assert changes["value"] == {"field": "value", "old": "gone", "new": None}


async def test_audit_list_requires_the_permission(client, make_user, login):
    await make_user("audit-reader", "password-123", ["audit_log:list"])
    _, headers = await login("audit-reader", "password-123")

    response = await client.get("/api/audit_log", headers=headers)
    assert response.status_code == 200, response.text

    await make_user("audit-nobody", "password-123")
    _, headers = await login("audit-nobody", "password-123")
    denied = await client.get("/api/audit_log", headers=headers)
    assert denied.status_code == 403
