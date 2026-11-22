"""P5-6 core: rules, permission filtering, preferences and idempotency."""

import pytest
from sqlalchemy import delete, select

from app.database.core import SessionLocal
from app.modules.event_bus.dispatcher import EventDispatcher
from app.modules.event_bus.events import publish
from app.modules.notification.models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
    NotificationRule,
    NotificationTemplate,
)
from app.modules.notification.render import render, safe_link

pytestmark = pytest.mark.integration


async def _template(key="test_template"):
    async with SessionLocal() as session:
        row = NotificationTemplate(
            key=key,
            locale="en",
            channel="inapp",
            subject="Changed {{ entity }}",
            body="Record {{ entity_id }} changed",
        )
        session.add(row)
        await session.commit()


async def _rule(**overrides):
    data = {
        "name": "test rule",
        "event_type": "toy.updated",
        "entity": "toy",
        "recipients": {"users": []},
        "template_key": "test_template",
        "channels": ["inapp"],
        "mandatory": False,
        "enabled": True,
    }
    data.update(overrides)
    async with SessionLocal() as session:
        row = NotificationRule(**data)
        session.add(row)
        await session.commit()
        return row


async def _publish(user_ids, entity_id: int = 42, **payload):
    from app.modules.event_bus.models import EventOutbox

    async with SessionLocal() as session:
        await session.execute(delete(EventOutbox))
        await publish(
            "toy.updated",
            entity="toy",
            entity_id=entity_id,
            payload=payload,
            session=session,
        )
        await session.commit()


@pytest.fixture(autouse=True)
async def _clean(_database):
    async with SessionLocal() as session:
        from app.modules.event_bus.models import EventOutbox

        for model in (
            NotificationDelivery,
            Notification,
            NotificationPreference,
            NotificationRule,
            NotificationTemplate,
            EventOutbox,
        ):
            await session.execute(delete(model))
        await session.commit()
    yield


async def test_only_users_with_show_permission_are_notified(make_user):
    allowed = await make_user("noti-allowed", "noti-allowed-pass", ["toy:show"])
    denied = await make_user("noti-denied", "noti-denied-pass", [])
    await _template()
    await _rule(recipients={"users": [allowed.id, denied.id]})

    await _publish([allowed.id, denied.id])
    await EventDispatcher().run_once()

    async with SessionLocal() as session:
        recipients = list(await session.scalars(select(Notification.user_id)))
    assert recipients == [allowed.id]


async def test_render_ignores_non_whitelisted_expressions():
    variables = {"entity": "toy", "actor.name": "alice"}
    assert render("{{ entity }} by {{ actor.name }}", variables) == "toy by alice"
    assert render("{{ ''.__class__ }}", variables) == ""
    assert render("{{ actor.__dict__ }}", variables) == ""
    assert safe_link("https://evil.example") is None
    assert safe_link("//evil.example") is None
    assert safe_link("/toy/edit/1") == "/toy/edit/1"
    assert safe_link("javascript:alert(1)") is None


async def test_notification_is_idempotent_for_the_same_event(make_user):
    user = await make_user("noti-once", "noti-once-pass", ["toy:show"])
    await _template()
    await _rule(recipients={"users": [user.id]})

    await _publish([user.id])
    await EventDispatcher().run_once()
    async with SessionLocal() as session:
        event = await session.scalar(select(NotificationDelivery.event_id))
        notifications = list(await session.scalars(select(Notification.title)))

    # Re-dispatch the same event id manually to emulate at-least-once delivery.
    from app.modules.event_bus.subscribers import dispatch

    async with SessionLocal() as session:
        from app.modules.event_bus.models import EventOutbox

        row = await session.get(EventOutbox, event)
    from app.modules.event_bus.dispatcher import _event

    await dispatch(_event(row))

    async with SessionLocal() as session:
        count = len(list(await session.scalars(select(Notification.id))))
    assert count == len(notifications) == 1


async def test_preferences_and_mandatory_rules(make_user):
    user = await make_user("noti-pref", "noti-pref-pass", ["toy:show"])
    await _template()
    await _rule(recipients={"users": [user.id]})
    async with SessionLocal() as session:
        session.add(
            NotificationPreference(
                user_id=user.id,
                event_type="toy.updated",
                channel="inapp",
                enabled=False,
            )
        )
        await session.commit()

    await _publish([user.id])
    await EventDispatcher().run_once()
    async with SessionLocal() as session:
        assert list(await session.scalars(select(Notification.id))) == []

    async with SessionLocal() as session:
        await session.execute(delete(NotificationRule))
        session.add(
            NotificationRule(
                name="mandatory rule",
                event_type="toy.updated",
                entity="toy",
                recipients={"users": [user.id]},
                template_key="test_template",
                channels=["inapp"],
                mandatory=True,
                enabled=True,
            )
        )
        await session.commit()

    await _publish([user.id])
    await EventDispatcher().run_once()
    async with SessionLocal() as session:
        assert len(list(await session.scalars(select(Notification.id)))) == 1


async def test_notification_api_is_owner_scoped(client, make_user, login):
    owner = await make_user("noti-owner", "noti-owner-pass", [])
    await make_user("noti-other", "noti-other-pass", [])
    async with SessionLocal() as session:
        session.add(
            Notification(
                user_id=owner.id,
                type="toy.updated",
                title="hello",
                body="body",
                link="/toy/edit/1",
            )
        )
        await session.commit()

    _, headers = await login("noti-owner", "noti-owner-pass")
    listed = await client.get("/api/notification", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["data"]["total"] == 1
    notification_id = listed.json()["data"]["items"][0]["id"]

    count = await client.get("/api/notification/unread_count", headers=headers)
    assert count.json()["data"]["unread"] == 1

    read = await client.post(
        f"/api/notification/{notification_id}/read", headers=headers
    )
    assert read.status_code == 200, read.text
    assert read.json()["data"]["read_at"]

    _, other_headers = await login("noti-other", "noti-other-pass")
    denied = await client.post(
        f"/api/notification/{notification_id}/read", headers=other_headers
    )
    assert denied.status_code == 404, denied.text


async def test_channel_secrets_are_encrypted_and_masked(monkeypatch):
    from cryptography.fernet import Fernet

    from app.config.settings import settings as app_settings
    from app.modules.notification.crypto import encrypt_config, mask_config

    monkeypatch.setattr(
        app_settings, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode()
    )
    encrypted = encrypt_config({"url": "https://example.com", "token": "s3cret"})
    assert encrypted["url"] == "https://example.com"
    assert encrypted["token"].startswith("enc:")
    assert mask_config(encrypted)["token"] == "***"


async def test_channel_test_rejects_internal_targets(
    client, make_user, login, monkeypatch
):
    from cryptography.fernet import Fernet

    from app.config.settings import settings as app_settings

    monkeypatch.setattr(
        app_settings, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode()
    )
    await make_user(
        "noti-channel",
        "noti-channel-pass",
        ["notification_channel:create", "notification_channel:test"],
    )
    _, headers = await login("noti-channel", "noti-channel-pass")
    created = await client.post(
        "/api/notification_channel",
        headers=headers,
        json={
            "type": "webhook",
            "name": "bad",
            "config": {"url": "http://127.0.0.1:9/x"},
        },
    )
    assert created.status_code == 200, created.text
    channel_id = created.json()["data"]["id"]

    tested = await client.post(
        f"/api/notification_channel/{channel_id}/test", headers=headers
    )
    assert tested.status_code == 400, tested.text


async def test_stream_requires_authentication(client):
    response = await client.get("/api/notification/stream")
    assert response.status_code == 401, response.text


async def test_data_scope_limits_notification_recipients(make_user):
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    owner = await make_user(
        "noti-scope-owner", "noti-scope-owner-pass", ["toy:show"], data_scope=4
    )
    outsider = await make_user(
        "noti-scope-outsider", "noti-scope-outsider-pass", ["toy:show"], data_scope=4
    )
    global_reader = await make_user(
        "noti-scope-all", "noti-scope-all-pass", ["toy:show"], data_scope=1
    )
    async with SessionLocal() as session:
        position = Position(name="noti-scope-pos", code="noti-scope-pos")
        session.add(position)
        await session.flush()
        toy = Toy(
            text1="noti-scope",
            text2="noti-scope",
            position_id=position.id,
            created_by=owner.id,
        )
        session.add(toy)
        await session.commit()
        toy_id = toy.id

    await _template()
    await _rule(recipients={"users": [owner.id, outsider.id, global_reader.id]})

    try:
        await _publish([owner.id], entity_id=toy_id, id=toy_id)
        await EventDispatcher().run_once()

        async with SessionLocal() as session:
            recipients = set(await session.scalars(select(Notification.user_id)))
        assert recipients == {owner.id, global_reader.id}
    finally:
        async with SessionLocal() as session:
            await session.execute(delete(Toy).where(Toy.id == toy_id))
            await session.execute(
                delete(Position).where(Position.name == "noti-scope-pos")
            )
            await session.commit()


async def test_retention_drops_expired_rows_and_caps_each_user(
    _database, monkeypatch, make_user
):
    from datetime import datetime, timedelta

    import app.modules.notification.retention as retention

    monkeypatch.setattr(retention, "MAX_PER_USER", 2)
    user = await make_user("noti-retention", "noti-retention-pass", [])
    other = await make_user("noti-retention-2", "noti-retention-2-pass", [])
    old = datetime.now() - timedelta(days=200)
    recent = datetime.now() - timedelta(days=1)
    async with SessionLocal() as session:
        session.add(
            Notification(
                user_id=user.id,
                type="task.succeeded",
                title="expired",
                created_at=old,
            )
        )
        for index, read_at in enumerate([None, recent, recent]):
            session.add(
                Notification(
                    user_id=user.id,
                    type="task.succeeded",
                    title=f"keep-{index}",
                    read_at=read_at,
                    created_at=recent + timedelta(minutes=index),
                )
            )
        session.add(
            Notification(user_id=other.id, type="task.succeeded", title="other")
        )
        await session.commit()

    removed = await retention.purge_notifications(days=90)

    async with SessionLocal() as session:
        remaining = list(
            await session.scalars(
                select(Notification.title).where(Notification.user_id == user.id)
            )
        )
        other_titles = list(
            await session.scalars(
                select(Notification.title).where(Notification.user_id == other.id)
            )
        )
    assert removed == 2
    assert sorted(remaining) == ["keep-0", "keep-2"]
    assert other_titles == ["other"]


async def test_stream_limit_closes_the_oldest():
    from app.extensions import redis_client
    from app.modules.notification import streams

    user_id = 987654321
    ids = ["stream-a", "stream-b", "stream-c"]
    try:
        assert await streams.claim_stream(user_id, ids[0], 2)
        assert await streams.claim_stream(user_id, ids[1], 2)
        assert await streams.claim_stream(user_id, ids[2], 2)
        assert await streams.is_closed(ids[0])
        assert not await streams.is_closed(ids[1])
        assert await redis_client.zcard(f"notify:streams:{user_id}") == 2

        await streams.release_stream(user_id, ids[2])
        assert await redis_client.zcard(f"notify:streams:{user_id}") == 1
    finally:
        await redis_client.delete(
            f"notify:streams:{user_id}",
            *[f"notify:closed:{stream_id}" for stream_id in ids],
        )


async def test_default_rules_cover_mentions_and_password_email(client):
    from app.modules.notification.seed import ensure_defaults

    async with SessionLocal() as session:
        await ensure_defaults(session)

    async with SessionLocal() as session:
        rules = {
            rule.event_type: rule
            for rule in await session.scalars(select(NotificationRule))
        }
    assert "comment.mentioned" in rules
    assert rules["comment.mentioned"].recipients == {"dynamic": ["recipients"]}
    assert "email" in rules["auth.password_changed"].channels
