"""P1-1: permission sync inserts exactly the declared permissions, idempotently."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlmodel import SQLModel, select

pytestmark = pytest.mark.integration


async def _truncate_all() -> None:
    from app.database.core import engine

    async with engine.begin() as conn:
        quote = conn.dialect.identifier_preparer.quote
        for table in reversed(SQLModel.metadata.sorted_tables):
            await conn.execute(text(f"DELETE FROM {quote(table.name)}"))


@pytest.fixture
async def empty_db(_database):
    """A database with no permission rows before and after the test."""
    await _truncate_all()
    yield
    await _truncate_all()


async def _stored_permissions() -> dict[str, set[str]]:
    from app.database.core import SessionLocal
    from app.modules.resource.action.models import Action
    from app.modules.resource.models import Resource

    async with SessionLocal() as session:
        resources = {r.id: r.key for r in await session.scalars(select(Resource))}
        actions = list(await session.scalars(select(Action)))
    stored: dict[str, set[str]] = {}
    for action in actions:
        stored.setdefault(resources[action.resource_id], set()).add(action.name)
    return stored


def test_declared_permissions_match_the_registered_routes():
    import main  # noqa: F401  # registers routers
    from app.common.security.sync import collect_declared_permissions

    declared = collect_declared_permissions()

    # A module with routes.only contributes only those actions.
    assert declared["login_log"] == {"list", "export", "import"}
    # Per-route action overrides are picked up as written.
    assert {"create-item", "edit-item", "delete-item", "show-item"} <= declared["enum"]
    # Custom (non-CRUD) permissions from permissions.py are merged in.
    assert {"authorize", "add_user", "remove_user"} <= declared["role"]
    assert declared["attachment_file"] == {
        "list",
        "show",
        "delete",
        "upload",
        "download",
        "recycle",
        "restore",
        "purge",
        "export",
        "import",
        "comment",
    }
    # The recycle bin declares its three actions for every soft-delete module.
    assert {"recycle", "restore", "purge"} <= declared["toy"]


async def test_sync_creates_every_declared_permission(empty_db):
    import main  # noqa: F401
    from app.common.security.sync import collect_declared_permissions, sync_permissions
    from app.database.core import SessionLocal

    declared = collect_declared_permissions()
    async with SessionLocal() as session:
        report = await sync_permissions(session)

    assert report.changed
    assert await _stored_permissions() == declared


async def test_sync_is_idempotent(empty_db):
    from app.common.security.sync import sync_permissions
    from app.database.core import SessionLocal

    async with SessionLocal() as session:
        first = await sync_permissions(session)
    async with SessionLocal() as session:
        second = await sync_permissions(session)

    assert first.changed
    assert not second.changed
    assert second.created_resources == []
    assert second.created_actions == []


async def test_soft_deleted_action_is_not_revived(empty_db):
    from app.common.security.sync import sync_permissions
    from app.database.core import SessionLocal
    from app.modules.resource.action.models import Action
    from app.modules.resource.models import Resource

    async with SessionLocal() as session:
        await sync_permissions(session)

    async with SessionLocal() as session:
        resource = await session.scalar(select(Resource).where(Resource.key == "toy"))
        action = await session.scalar(
            select(Action).where(
                Action.resource_id == resource.id, Action.name == "create"
            )
        )
        action.expiry_at = datetime.now() - timedelta(days=1)
        session.add(action)
        await session.commit()

    async with SessionLocal() as session:
        report = await sync_permissions(session)

    assert not report.changed
    async with SessionLocal() as session:
        resource = await session.scalar(select(Resource).where(Resource.key == "toy"))
        matching = list(
            await session.scalars(
                select(Action).where(
                    Action.resource_id == resource.id, Action.name == "create"
                )
            )
        )
    assert len(matching) == 1
    assert matching[0].expiry_at is not None


async def test_existing_resource_name_is_kept(empty_db):
    from app.common.security.sync import sync_permissions
    from app.database.core import SessionLocal
    from app.modules.resource.models import Resource

    async with SessionLocal() as session:
        session.add(Resource(name="Business Orders", key="toy"))
        await session.commit()

    async with SessionLocal() as session:
        report = await sync_permissions(session)

    assert "toy" not in report.created_resources
    async with SessionLocal() as session:
        resource = await session.scalar(select(Resource).where(Resource.key == "toy"))
    assert resource.name == "Business Orders"


async def test_startup_sync_never_blocks_startup(monkeypatch):
    from app.common.security import sync as sync_module

    class BrokenSession:
        async def __aenter__(self):
            raise RuntimeError("database is down")

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(sync_module, "SessionLocal", lambda: BrokenSession())
    await sync_module.sync_permissions_on_startup()
