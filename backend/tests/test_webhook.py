"""P4-12: outgoing webhooks and their SSRF guard."""

import hashlib
import hmac
from types import SimpleNamespace

import pytest
from aiohttp import web


@pytest.mark.unit
@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/hook",
        "http://127.0.0.1/hook",
        "http://localhost/hook",
        "http://169.254.169.254/latest/meta-data",
        "http://10.1.2.3/hook",
        "http://[::1]/hook",
        "http://[::ffff:127.0.0.1]/hook",
        "http://user:pass@example.com/hook",
    ],
)
async def test_ssrf_guard_rejects_internal_targets(url):
    from app.modules.webhook.dispatcher import _ensure_safe_url

    with pytest.raises(ValueError):
        await _ensure_safe_url(url)


@pytest.mark.unit
async def test_signature_can_be_verified_by_the_receiver():
    from app.modules.webhook import dispatcher

    received: dict = {}

    async def handler(request):
        received["body"] = await request.read()
        received["signature"] = request.headers["X-BP-Signature"]
        received["timestamp"] = request.headers["X-BP-Timestamp"]
        return web.Response(status=201)

    app = web.Application()
    app.router.add_post("/hook", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]
        hook = SimpleNamespace(url=f"http://127.0.0.1:{port}/hook", secret="s3cret")
        status, error = await dispatcher._post(hook, b'{"event":"x.created"}')
        assert (status, error) == (201, None)

        expected = hmac.new(
            b"s3cret",
            f"{received['timestamp']}.".encode() + received["body"],
            hashlib.sha256,
        ).hexdigest()
        assert received["signature"] == f"v1={expected}"
    finally:
        await runner.cleanup()


@pytest.mark.integration
async def test_commit_publishes_audit_events_after_the_write(_database, monkeypatch):
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter
    from app.modules.webhook import dispatcher

    captured: list[dict] = []
    monkeypatch.setattr(dispatcher, "schedule_events", captured.extend)

    async with SessionLocal() as session:
        session.add(Parameter(name="hook-probe", key="hook-probe", value="v"))
        await session.commit()

    events = [event for event in captured if event["event"] == "parameter.created"]
    assert events
    assert events[-1]["entity"] == "parameter"
    assert events[-1]["entity_id"]


@pytest.mark.integration
async def test_api_token_hash_never_reaches_an_event(_database, monkeypatch):
    from app.database.core import SessionLocal
    from app.modules.api_token.models import ApiToken
    from app.modules.user.models import User
    from app.modules.webhook import dispatcher

    captured: list[dict] = []
    monkeypatch.setattr(dispatcher, "schedule_events", captured.extend)

    async with SessionLocal() as session:
        user = User(
            login_name="token-owner",
            user_name="token-owner",
            password="x",
        )
        session.add(user)
        await session.flush()
        session.add(
            ApiToken(
                user_id=user.id,
                name="leaky",
                prefix="bp_pat_deadbeef",
                token_hash="super-secret-hash",
            )
        )
        await session.commit()

    events = [event for event in captured if event["entity"] == "api_token"]
    assert events
    fields = {change["field"] for change in events[-1]["changes"]}
    assert "token_hash" not in fields


@pytest.mark.integration
async def test_webhook_infrastructure_is_not_audited(_database, monkeypatch):
    from app.database.core import SessionLocal
    from app.modules.webhook import dispatcher
    from app.modules.webhook.models import Webhook

    captured: list[dict] = []
    monkeypatch.setattr(dispatcher, "schedule_events", captured.extend)

    async with SessionLocal() as session:
        session.add(Webhook(url="https://example.com/hook", secret="s", events=["*"]))
        await session.commit()

    assert [event for event in captured if event["entity"] == "webhook"] == []


@pytest.mark.integration
async def test_delivery_retries_are_recorded(_database, monkeypatch):
    from sqlalchemy import select

    from app.config.settings import settings
    from app.database.core import SessionLocal
    from app.modules.webhook import dispatcher
    from app.modules.webhook.models import Webhook, WebhookDelivery

    async with SessionLocal() as session:
        hook = Webhook(
            url="https://example.com/hook", secret="s", events=["parameter.created"]
        )
        session.add(hook)
        await session.commit()
        await session.refresh(hook)

    async def _allow(_url: str) -> None:
        return None

    async def _fail(_hook, _body) -> tuple[int, str]:
        return 500, "nope"

    monkeypatch.setattr(dispatcher, "_ensure_safe_url", _allow)
    monkeypatch.setattr(dispatcher, "_post", _fail)
    monkeypatch.setattr(settings, "WEBHOOK_RETRY_BASE_SECONDS", 0)

    await dispatcher._deliver(hook, {"event": "parameter.created"})

    async with SessionLocal() as session:
        rows = list(
            await session.scalars(
                select(WebhookDelivery)
                .where(WebhookDelivery.webhook_id == hook.id)
                .order_by(WebhookDelivery.attempt)
            )
        )
    assert [row.attempt for row in rows] == list(
        range(1, settings.WEBHOOK_MAX_ATTEMPTS + 1)
    )
    assert all(row.status_code == 500 for row in rows)
