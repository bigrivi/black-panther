"""Tests for the rate limiter dependency."""

import asyncio
from types import SimpleNamespace

import fakeredis.aioredis
import pytest

import app.common.security.rate_limit as rate_limit_module
from app.common.security.rate_limit import rate_limit, repeat_submit
from app.exception.errors import BadRequestError, TooManyRequestsError


def _fake_request(user_id: int | None = None, body: bytes = b"{}") -> SimpleNamespace:
    return SimpleNamespace(
        client=SimpleNamespace(host="1.2.3.4"),
        url=SimpleNamespace(path="/login"),
        user=SimpleNamespace(id=user_id) if user_id is not None else None,
        headers={},
        body=_body_reader(body),
    )


def _body_reader(body: bytes):
    async def read() -> bytes:
        return body

    return read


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


def test_rate_limit_can_key_by_user(fake_redis) -> None:
    async def scenario() -> None:
        check = rate_limit(times=1, seconds=60, scope="search", per_user=True)
        await check(_fake_request(1))
        await check(_fake_request(2))
        try:
            await check(_fake_request(1))
        except TooManyRequestsError:
            return
        raise AssertionError("expected TooManyRequestsError for the same user")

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


def test_repeat_submit_blocks_identical_body(fake_redis) -> None:
    async def scenario() -> None:
        check = repeat_submit(10, scope="comment")
        await check(_fake_request(1, b'{"body":"hi"}'))
        await check(_fake_request(1, b'{"body":"other"}'))
        await check(_fake_request(2, b'{"body":"hi"}'))
        try:
            await check(_fake_request(1, b'{"body":"hi"}'))
        except BadRequestError:
            return
        raise AssertionError("expected BadRequestError on duplicate submit")

    asyncio.run(scenario())


def test_repeat_submit_uses_idempotency_key_header(fake_redis) -> None:
    async def scenario() -> None:
        check = repeat_submit(10, scope="import")
        first = _fake_request(1, b"{}")
        first.headers = {"Idempotency-Key": "abc-1"}
        second = _fake_request(1, b"{}")
        second.headers = {"Idempotency-Key": "abc-1"}
        await check(first)
        try:
            await check(second)
        except BadRequestError:
            return
        raise AssertionError("expected BadRequestError for repeated key")

    asyncio.run(scenario())
