"""Tests for the per-IP rate limiter dependency."""

import asyncio
from types import SimpleNamespace

import fakeredis.aioredis
import pytest

import app.common.security.rate_limit as rate_limit_module
from app.common.security.rate_limit import rate_limit
from app.exception.errors import TooManyRequestsError


def _fake_request() -> SimpleNamespace:
    return SimpleNamespace(
        client=SimpleNamespace(host="1.2.3.4"),
        url=SimpleNamespace(path="/login"),
    )


@pytest.fixture()
def fake_redis(monkeypatch) -> None:
    monkeypatch.setattr(
        rate_limit_module, "redis_client", fakeredis.aioredis.FakeRedis()
    )


def test_rate_limit_blocks_after_threshold(fake_redis) -> None:
    check = rate_limit(times=2, seconds=60, scope="login")
    request = _fake_request()

    async def scenario() -> None:
        await check(request)
        await check(request)
        try:
            await check(request)
        except TooManyRequestsError:
            return
        raise AssertionError("expected TooManyRequestsError on 3rd request")

    asyncio.run(scenario())


def test_rate_limit_scopes_are_independent(fake_redis) -> None:
    async def scenario() -> None:
        await rate_limit(times=1, seconds=60, scope="a")(_fake_request())
        await rate_limit(times=1, seconds=60, scope="b")(_fake_request())

    asyncio.run(scenario())


def test_rate_limit_uses_settings_defaults(fake_redis, monkeypatch) -> None:
    monkeypatch.setattr(rate_limit_module.settings, "RATE_LIMIT_TIMES", 1)
    monkeypatch.setattr(rate_limit_module.settings, "RATE_LIMIT_SECONDS", 30)

    async def scenario() -> None:
        check = rate_limit()
        await check(_fake_request())
        try:
            await check(_fake_request())
        except TooManyRequestsError:
            return
        raise AssertionError("expected TooManyRequestsError on 2nd request")

    asyncio.run(scenario())
