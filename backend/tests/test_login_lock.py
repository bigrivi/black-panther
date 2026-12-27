"""P0-11: lock duration handling and username enumeration defence."""

from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.integration


def test_lock_duration_supports_both_units():
    from app.config.settings import Settings

    base = Settings.model_fields
    assert base["LOGIN_LOCK_TIME_UNIT"].default == "min"

    min_settings = Settings(
        ENVIRONMENT="test",
        TOKEN_SECRET_KEY="x" * 32,
        LOGIN_LOCK_TIME_UNIT="min",
        LOGIN_LOCK_TIME_VALUE=30,
    )
    assert min_settings.get_lock_duration() == timedelta(minutes=30)
    assert min_settings.get_lock_duration_text() == "30 minutes"

    hour_settings = Settings(
        ENVIRONMENT="test",
        TOKEN_SECRET_KEY="x" * 32,
        LOGIN_LOCK_TIME_UNIT="hour",
        LOGIN_LOCK_TIME_VALUE=2,
    )
    assert hour_settings.get_lock_duration() == timedelta(hours=2)
    assert hour_settings.get_lock_duration_text() == "2 hours"


def test_unsupported_lock_unit_is_rejected_at_startup():
    from app.config.settings import Settings

    with pytest.raises(ValueError, match="LOGIN_LOCK_TIME_UNIT"):
        Settings(
            ENVIRONMENT="test",
            TOKEN_SECRET_KEY="x" * 32,
            LOGIN_LOCK_TIME_UNIT="day",
        )


async def test_unknown_user_and_wrong_password_look_identical(client, make_user, login):
    await make_user("known", "known-password-1", ["toy:list"])

    wrong_password, _ = await login("known", "not-the-password")
    unknown_user, _ = await login("nobody-here", "not-the-password")

    assert wrong_password.status_code == unknown_user.status_code == 400
    assert wrong_password.json()["msg"] == unknown_user.json()["msg"]


async def test_lock_counts_errors_and_blocks_then_expires(client, make_user, login):
    from sqlmodel import select

    from app.config.settings import settings
    from app.database.core import SessionLocal
    from app.extensions import redis_client
    from app.modules.user.models import User

    async def attempt(login_name: str, password: str):
        # The per-IP rate limit would otherwise mask the lockout behaviour.
        await redis_client.delete_prefix("rate_limit")
        return await login(login_name, password)

    await make_user("locky", "locky-password-1", ["toy:list"])

    for _ in range(settings.MAX_ERROR_LOGIN_NUM - 1):
        response, _ = await attempt("locky", "wrong-password")
        assert response.status_code == 400

    # The final failure locks the account.
    locked, _ = await attempt("locky", "wrong-password")
    assert locked.status_code in (400, 401)
    assert "locked" in locked.json()["msg"].lower()

    # Even the right password is refused while the lock is active.
    blocked, _ = await attempt("locky", "locky-password-1")
    assert blocked.status_code in (400, 401)
    assert "locked" in blocked.json()["msg"].lower()

    # Backdate the last error beyond the lock window: login works again.
    async with SessionLocal() as session:
        user = (
            await session.exec(select(User).where(User.login_name == "locky"))
        ).first()
        user.last_error_login = datetime.now() - settings.get_lock_duration()
        session.add(user)
        await session.commit()

    ok, _ = await attempt("locky", "locky-password-1")
    assert ok.status_code == 200


async def test_successful_login_resets_error_counter(client, make_user, login):
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.user.models import User

    await make_user("resetter", "resetter-password-1", ["toy:list"])

    await login("resetter", "wrong-password")
    ok, _ = await login("resetter", "resetter-password-1")
    assert ok.status_code == 200

    async with SessionLocal() as session:
        user = (
            await session.exec(select(User).where(User.login_name == "resetter"))
        ).first()
        assert user.num_error_login == 0
