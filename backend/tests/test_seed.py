"""P3-1: ``seed`` bootstraps a usable database and is idempotent."""

import pytest
from sqlalchemy import text
from sqlmodel import SQLModel, select

pytestmark = pytest.mark.integration

PASSWORD = "seed-password-123"


async def _truncate_all() -> None:
    from app.database.core import engine

    async with engine.begin() as conn:
        quote = conn.dialect.identifier_preparer.quote
        for table in reversed(SQLModel.metadata.sorted_tables):
            await conn.execute(text(f"DELETE FROM {quote(table.name)}"))


@pytest.fixture
async def empty_db(_database):
    """A database with no rows before and after the test."""
    import main  # noqa: F401  # registers every model

    await _truncate_all()
    yield
    await _truncate_all()


async def _run_seed(password: str = PASSWORD):
    from app.database.core import SessionLocal
    from app.database.seed import seed

    async with SessionLocal() as session:
        return await seed(session, password)


async def _admin():
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    async with SessionLocal() as session:
        return await session.scalar(select(User).where(User.login_name == "admin"))


async def _admin_permissions() -> set[str]:
    """Resolve the admin's effective permissions the way the auth layer does."""
    from app.database.core import SessionLocal
    from app.common.model.link import RoleActionLink
    from app.modules.resource.action.models import Action
    from app.modules.resource.models import Resource
    from app.modules.role.models import Role
    from app.modules.user.models import UserRoleLink

    user = await _admin()
    async with SessionLocal() as session:
        role_ids = await session.scalars(
            select(UserRoleLink.role_id).where(UserRoleLink.user_id == user.id)
        )
        rows = await session.execute(
            select(Resource.key, Action.name)
            .join(Action, Action.resource_id == Resource.id)
            .join(RoleActionLink, RoleActionLink.action_id == Action.id)
            .join(Role, Role.id == RoleActionLink.role_id)
            .where(Role.id.in_(list(role_ids)))
        )
        return {f"{key}:{name}" for key, name in rows}


async def test_seed_creates_a_working_admin(empty_db):
    from app.common.security.jwt import verify_password

    report = await _run_seed()

    user = await _admin()
    assert user is not None
    assert verify_password(PASSWORD, user.password)
    # No last_pwd_modify_date: the UI shows the "change your password" prompt.
    assert user.last_pwd_modify_date is None
    assert report.created


async def test_seed_grants_every_declared_permission(empty_db):
    import main  # noqa: F401
    from app.common.security.sync import collect_declared_permissions

    await _run_seed()

    declared = {
        f"{feature}:{action}"
        for feature, actions in collect_declared_permissions().items()
        for action in actions
    }
    assert await _admin_permissions() == declared


async def test_seed_is_idempotent(empty_db):
    await _run_seed()
    first = await _admin()

    report = await _run_seed("a-different-password-1")

    second = await _admin()
    assert report.created == []
    assert second.id == first.id
    # An existing account keeps its password.
    assert second.password == first.password


async def test_seed_requires_a_long_enough_password(empty_db):
    with pytest.raises(ValueError, match="at least"):
        await _run_seed("short")
    assert await _admin() is None


async def test_seeded_admin_can_log_in(client, login):
    await _run_seed()

    response, headers = await login("admin", PASSWORD)

    assert response.status_code == 200
    assert headers
    assert response.json()["data"]["is_first_login"] is True
