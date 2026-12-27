"""P4-1: log retention purge, and both log lists default to newest first."""

from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.integration


async def _insert_logs(now: datetime, days_old: tuple[int, ...]) -> list[int]:
    """Insert one login and one operation log per age, returning the ids."""
    from app.database.core import SessionLocal
    from app.modules.login_log.models import LoginLog
    from app.modules.operation_log.models import OperationLog

    ids = []
    async with SessionLocal() as session:
        for age in days_old:
            stamp = now - timedelta(days=age)
            login_log = LoginLog(
                trace_id=f"login-{age}",
                user_name="tester",
                ip="127.0.0.1",
                user_agent="pytest",
                login_time=stamp,
                status=1,
            )
            operation_log = OperationLog(
                trace_id=f"op-{age}",
                user_name="tester",
                method="GET",
                path="/api/user",
                ip="127.0.0.1",
                user_agent="pytest",
                args={},
                code="200",
                cost_time=1.0,
                operation_time=stamp,
                status=1,
            )
            session.add(login_log)
            session.add(operation_log)
        await session.commit()
        ids = [login_log.id, operation_log.id]
    return ids


async def _remaining() -> tuple[list[int], list[int]]:
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.login_log.models import LoginLog
    from app.modules.operation_log.models import OperationLog

    async with SessionLocal() as session:
        login_ids = list(await session.scalars(select(LoginLog.id)))
        operation_ids = list(await session.scalars(select(OperationLog.id)))
    return login_ids, operation_ids


@pytest.fixture
async def log_tables(_database):
    """Start and end with empty log tables."""
    from sqlalchemy import text
    from sqlmodel import SQLModel

    from app.database.core import engine

    async def _truncate() -> None:
        async with engine.begin() as conn:
            quote = conn.dialect.identifier_preparer.quote
            for table in ("sys_login_log", "sys_operation_log"):
                await conn.execute(text(f"DELETE FROM {quote(table)}"))

    assert {"sys_login_log", "sys_operation_log"} <= set(SQLModel.metadata.tables), (
        "log models must be registered"
    )
    await _truncate()
    yield
    await _truncate()


async def test_purge_deletes_only_rows_past_the_retention_window(log_tables):
    from app.config.settings import settings
    from app.modules.operation_log.scheduled import purge_expired_logs

    now = datetime(2026, 6, 1, 12, 0, 0)
    retention = settings.LOG_RETENTION_DAYS
    fresh, expired = 0, retention + 1
    await _insert_logs(now, (fresh, expired))
    before_login, before_operation = await _remaining()
    assert len(before_login) == 2 and len(before_operation) == 2

    deleted = await purge_expired_logs(now=now)

    assert deleted == {"login_log": 1, "operation_log": 1}
    after_login, after_operation = await _remaining()
    assert len(after_login) == 1
    assert len(after_operation) == 1


async def test_purge_is_idempotent(log_tables):
    from app.modules.operation_log.scheduled import purge_expired_logs

    now = datetime(2026, 6, 1, 12, 0, 0)
    await _insert_logs(now, (0, 400))

    first = await purge_expired_logs(now=now)
    second = await purge_expired_logs(now=now)

    assert first["login_log"] == 1
    assert second == {"login_log": 0, "operation_log": 0}


async def test_purge_job_is_registered():
    import main  # noqa: F401  # registers routers and scheduled jobs
    from app.extensions import scheduler_service

    job_ids = {job["id"] for job in scheduler_service.registered_jobs}
    assert "purge_expired_logs" in job_ids
    assert "clear_un_used_attachment" in job_ids


async def test_log_lists_default_to_newest_first(client, make_user, login):
    """A plain ``GET`` (no ``sort`` param) returns the newest row first."""
    now = datetime.now()
    await _insert_logs(now, (5, 1))
    await make_user(
        "log-reader", "password-123", ["login_log:list", "operation_log:list"]
    )
    response, headers = await login("log-reader", "password-123")
    assert response.status_code == 200, response.text

    for feature, stamp in (
        ("login_log", "login_time"),
        ("operation_log", "operation_time"),
    ):
        response = await client.get(f"/api/{feature}", headers=headers)
        assert response.status_code == 200, response.text
        items = response.json()["data"]
        assert len(items) >= 2, items
        stamps = [item[stamp] for item in items[:2]]
        assert stamps == sorted(stamps, reverse=True), (feature, stamps)


async def test_log_lists_require_list_permission(client, make_user, login):
    """Without ``*:list`` the API is forbidden, which also hides the menu."""
    await make_user("log-outsider", "password-123", ["toy:list"])
    response, headers = await login("log-outsider", "password-123")
    assert response.status_code == 200, response.text

    for feature in ("login_log", "operation_log"):
        forbidden = await client.get(f"/api/{feature}", headers=headers)
        assert forbidden.status_code == 403, (feature, forbidden.text)


async def test_log_list_accepts_the_page_filters(client, make_user, login):
    """The ``s`` payload the log pages send filters by time range and status."""
    import json

    now = datetime(2026, 6, 1, 12, 0, 0)
    await _insert_logs(now, (5, 1))
    await make_user(
        "log-filter", "password-123", ["login_log:list", "operation_log:list"]
    )
    response, headers = await login("log-filter", "password-123")
    assert response.status_code == 200, response.text

    for feature, stamp in (
        ("login_log", "login_time"),
        ("operation_log", "operation_time"),
    ):
        search = {
            "$and": [
                {
                    stamp: {
                        "$between": "2026-05-31 00:00:00,2026-06-02 00:00:00",
                    }
                },
                {"status": {"$eq": "1"}},
            ]
        }
        filtered = await client.get(
            f"/api/{feature}", params={"s": json.dumps(search)}, headers=headers
        )
        assert filtered.status_code == 200, filtered.text
        items = filtered.json()["data"]
        # Only the one-day-old row is inside the range; the five-day-old is not.
        assert len(items) == 1, (feature, items)
        assert items[0][stamp].startswith("2026-05-31")
