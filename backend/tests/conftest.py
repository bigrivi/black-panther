"""Shared test fixtures.

Environment overrides are applied at import time, BEFORE any ``app`` import, so
that ``Settings()`` (instantiated on first import of ``app.config.settings``)
picks up the test values:

- ``ENVIRONMENT=test`` (tests own their schema via ``create_all``)
- a dedicated ``*_test`` database derived from ``DATABASE_URL`` (MySQL/MariaDB
  or PostgreSQL)
- Redis database 15 so tests never touch dev cache data
- a fixed ``TOKEN_SECRET_KEY``

Integration fixtures create the ``*_test`` database and tables, and skip
gracefully when the database / Redis are not reachable. Unit tests
(``-m unit``) run without any external service.
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Load the developer's .env for base credentials, then apply test overrides.
load_dotenv(BACKEND_DIR / ".env", override=False)

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("TOKEN_SECRET_KEY", "unit-test-secret-key-not-for-production")
os.environ.setdefault("REDIS_DATABASE", "15")
# Persist operation logs so tests can assert on their contents.
os.environ.setdefault("SYNC_LOG_TO_DB", "true")
# Tests drive the dispatcher and task worker explicitly; background pollers
# would race them.
os.environ.setdefault("EVENT_DISPATCHER_ENABLED", "false")
os.environ.setdefault("TASK_WORKER_EMBEDDED", "false")

_database_url = (
    os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or ""
)
_test_database_name = ""
if _database_url.startswith(("mysql", "postgresql")):
    _url = make_url(_database_url)
    _db_name = _url.database or "blackpanther"
    if not _db_name.endswith("_test"):
        _db_name = f"{_db_name}_test"
    _test_database_name = _db_name
    # str(URL) masks the password; keep it for the app to read back.
    os.environ["DATABASE_URL"] = _url.set(database=_db_name).render_as_string(
        hide_password=False
    )

REDIS_TEST_KEY_PREFIXES = (
    "black_panther_token",
    "black_panther_refresh_token",
    "app:user",
    "login_captcha",
    "rate_limit",
    # Also covers session_owner / session_index.
    "session",
)

TEST_CAPTCHA_UUID = "test-captcha-uuid"
TEST_CAPTCHA_CODE = "abcd"


async def _clean_redis() -> None:
    from app.extensions import redis_client

    for prefix in REDIS_TEST_KEY_PREFIXES:
        await redis_client.delete_prefix(prefix)


async def _clean_tables() -> None:
    from sqlmodel import SQLModel

    from app.database.core import engine

    async with engine.begin() as conn:
        quote = conn.dialect.identifier_preparer.quote
        # user.avatar_id -> attachment_file.id is declared use_alter, so
        # sorted_tables cannot order those two tables; break the reference first.
        user_table = SQLModel.metadata.tables["user"]
        if "avatar_id" in user_table.c:
            await conn.execute(
                text(f"UPDATE {quote('user')} SET {quote('avatar_id')} = NULL")
            )
        # The department tree is self-referential for the same reason.
        await conn.execute(
            text(f"UPDATE {quote('department')} SET {quote('parent_id')} = NULL")
        )
        await conn.execute(
            text(f"UPDATE {quote('sys_menu')} SET {quote('parent_id')} = NULL")
        )
        for table in reversed(SQLModel.metadata.sorted_tables):
            await conn.execute(text(f"DELETE FROM {quote(table.name)}"))


@pytest.fixture(scope="session")
async def _database() -> None:
    """Create the *_test database and schema; drop the schema at session end."""
    from sqlmodel import SQLModel

    from app.database.core import engine

    if not _test_database_name:
        pytest.skip("No DATABASE_URL configured; integration tests skipped")

    async def _create_database() -> None:
        # Connect with the raw driver: SQLAlchemy's dialect handshake is denied
        # for a connection without a default database on some MariaDB setups.
        from app.config.settings import settings

        server_url = make_url(str(settings.DATABASE_URL))
        # A Unix-socket URL carries the directory in ?host=load; TCP in .host.
        host = server_url.host or server_url.query.get("host") or "127.0.0.1"
        if server_url.get_backend_name() == "mysql":
            import aiomysql

            conn = await aiomysql.connect(
                host=host,
                port=server_url.port or 3306,
                user=server_url.username,
                password=server_url.password,
            )
            try:
                cur = await conn.cursor()
                await cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{_test_database_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                await conn.commit()
            finally:
                conn.close()
        else:
            import asyncpg

            conn = await asyncpg.connect(
                host=host,
                port=server_url.port or 5432,
                user=server_url.username,
                password=server_url.password,
                database="postgres",
            )
            try:
                await conn.execute(f'CREATE DATABASE "{_test_database_name}"')
            except asyncpg.DuplicateDatabaseError:
                pass
            finally:
                await conn.close()

    try:
        await _create_database()
    except Exception as exc:
        pytest.skip(f"Database not reachable; integration tests skipped ({exc})")

    try:
        import main  # noqa: F401  # registers every model in SQLModel.metadata

        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
    except Exception as exc:
        pytest.skip(f"Database not usable for tests; integration tests skipped ({exc})")

    yield

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)


@pytest.fixture
async def client(_database):
    """httpx client wired to the ASGI app with lifespan and Redis running."""
    from httpx import ASGITransport, AsyncClient
    from asgi_lifespan import LifespanManager

    from app.extensions import redis_client

    try:
        await redis_client.ping()
    except Exception as exc:
        pytest.skip(f"Redis not reachable; integration tests skipped ({exc})")

    from main import app

    await _clean_redis()
    try:
        async with LifespanManager(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver"
            ) as async_client:
                yield async_client
    finally:
        await _clean_redis()


@pytest.fixture(autouse=True)
async def _cleanup_between_tests(request):
    """Truncate tables after each test that used the ``client`` fixture."""
    yield
    if _test_database_name and "client" in getattr(request, "fixturenames", []):
        await _clean_tables()


@pytest.fixture
async def make_user(client):
    """Create a user with one role holding the given ``resource:action`` perms."""

    async def _make_user(
        login_name: str,
        password: str,
        role_actions: list[str] | None = None,
        *,
        is_active: bool = True,
        valid_state: bool = True,
        department_id: int | None = None,
        data_scope: int = 1,
    ):
        """Create a user with one role holding the given ``resource:action`` perms.

        ``data_scope`` defaults to ``ALL`` so unrelated tests keep seeing every
        row; tests that exercise row level scope pass an explicit value.
        """
        from sqlmodel import select

        from app.common.model.link import RoleActionLink
        from app.common.security.jwt import get_hashed_password
        from app.database.core import SessionLocal
        from app.modules.resource.action.models import Action
        from app.modules.resource.models import Resource
        from app.modules.role.models import Role
        from app.modules.user.models import User, UserRoleLink

        role_actions = role_actions or []

        async with SessionLocal() as session:
            resource_keys = [perm.split(":", 1)[0] for perm in role_actions]
            resources: dict[str, Resource] = {}
            for key in resource_keys:
                resource = await session.scalar(
                    select(Resource).where(Resource.key == key)
                )
                if resource is None:
                    resource = Resource(name=key, key=key, valid_state=True)
                    session.add(resource)
                resources[key] = resource
            await session.flush()

            actions: dict[str, Action] = {}
            for perm in role_actions:
                key, action_name = perm.split(":", 1)
                action = await session.scalar(
                    select(Action).where(
                        Action.name == action_name,
                        Action.resource_id == resources[key].id,
                    )
                )
                if action is None:
                    action = Action(
                        name=action_name,
                        resource_id=resources[key].id,
                        valid_state=True,
                    )
                    session.add(action)
                actions[perm] = action
            await session.flush()

            role = Role(
                name=f"role-for-{login_name}",
                code=f"role-for-{login_name}",
                valid_state=True,
                data_scope=data_scope,
            )
            session.add(role)
            await session.flush()
            for action in actions.values():
                session.add(RoleActionLink(role_id=role.id, action_id=action.id))

            user = User(
                login_name=login_name,
                user_name=login_name,
                password=get_hashed_password(password),
                is_active=is_active,
                valid_state=valid_state,
                department_id=department_id,
            )
            session.add(user)
            await session.flush()
            session.add(UserRoleLink(user_id=user.id, role_id=role.id))
            await session.commit()
            await session.refresh(user)
            return user

    return _make_user


@pytest.fixture
async def login(client):
    """Login helper: seeds the captcha in Redis, posts /api/auth/login.

    Returns an ``(response, headers)`` tuple; ``headers`` carries the Bearer
    token on success.
    """

    async def _login(
        login_name: str,
        password: str,
        *,
        captcha: str = TEST_CAPTCHA_CODE,
        seed: bool = True,
    ):
        from uuid import uuid4

        from app.config.settings import settings
        from app.extensions import redis_client

        # Each login consumes its captcha (P0-2); use a fresh uuid per attempt.
        uuid = str(uuid4())
        verify_key = f"{settings.CAPTCHA_LOGIN_REDIS_PREFIX}:{uuid}"
        if seed:
            await redis_client.set(
                verify_key,
                TEST_CAPTCHA_CODE,
                ex=settings.CAPTCHA_LOGIN_EXPIRE_SECONDS,
            )
        response = await client.post(
            "/api/auth/login",
            json={
                "login_name": login_name,
                "password": password,
                "captcha": captcha,
                "uuid": uuid,
            },
        )
        headers = {}
        if response.status_code == 200:
            token = response.json()["data"]["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
        return response, headers

    return _login
