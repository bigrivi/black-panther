"""P5-7: comments, mentions, edit window and activity timeline."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import update

from app.database.core import SessionLocal
from app.modules.activity.models import RecordComment
from app.modules.position.models import Position
from app.modules.toy.models import Toy

pytestmark = pytest.mark.integration

PERMS = ["toy:show", "toy:comment"]


async def _toy(name="activity-toy") -> int:
    async with SessionLocal() as session:
        position = Position(name=f"{name}-pos", code=f"{name}-pos")
        session.add(position)
        await session.flush()
        row = Toy(text1=name, text2=name, position_id=position.id)
        session.add(row)
        await session.commit()
        return row.id


async def _user(make_user, login, name, perms=None):
    user = await make_user(name, f"{name}-pass", PERMS if perms is None else perms)
    response, headers = await login(name, f"{name}-pass")
    assert response.status_code == 200, response.text
    return user, headers


async def test_comment_appears_in_the_timeline(client, make_user, login):
    _, headers = await _user(make_user, login, "act-writer")
    toy_id = await _toy()

    posted = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "<script>alert(1)</script>"},
    )
    assert posted.status_code == 200, posted.text

    timeline = await client.get(f"/api/activity/toy/{toy_id}", headers=headers)
    assert timeline.status_code == 200, timeline.text
    items = timeline.json()["data"]["items"]
    comments = [item for item in items if item["kind"] == "comment"]
    assert comments[0]["body"] == "<script>alert(1)</script>"
    changes = [item for item in items if item["kind"] == "change"]
    assert changes and changes[0]["changes"]


async def test_missing_permissions_are_rejected(client, make_user, login):
    _, headers = await _user(make_user, login, "act-reader", ["toy:show"])
    toy_id = await _toy()
    denied = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "hello"},
    )
    assert denied.status_code == 403, denied.text

    _, blind = await _user(make_user, login, "act-blind", [])
    forbidden = await client.get(f"/api/activity/toy/{toy_id}", headers=blind)
    assert forbidden.status_code == 403, forbidden.text


async def test_mentions_are_filtered_and_reported(client, make_user, login):
    allowed, headers = await _user(make_user, login, "act-allowed")
    denied = await make_user("act-denied", "act-denied-pass", [])
    toy_id = await _toy()

    posted = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "hi", "mentions": [allowed.id, denied.id]},
    )
    assert posted.status_code == 200, posted.text
    data = posted.json()["data"]
    assert data["mentions"] == [allowed.id]
    assert data["ignored_mentions"] == [denied.id]

    mentionable = await client.get(
        f"/api/activity/toy/{toy_id}/mentionable?q=act",
        headers=headers,
    )
    assert mentionable.status_code == 200, mentionable.text
    ids = {row["id"] for row in mentionable.json()["data"]}
    assert allowed.id in ids
    assert denied.id not in ids


async def test_mentions_respect_the_recipient_data_scope(client, make_user, login):
    owner, headers = await _user(make_user, login, "act-owner")
    scoped = await make_user("act-scoped", "act-scoped-pass", PERMS, data_scope=4)
    toy_id = await _toy("activity-scope")
    async with SessionLocal() as session:
        await session.execute(
            update(Toy).where(Toy.id == toy_id).values(created_by=owner.id)
        )
        await session.commit()

    posted = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "hi", "mentions": [scoped.id]},
    )
    assert posted.status_code == 200, posted.text
    assert posted.json()["data"]["ignored_mentions"] == [scoped.id]

    mentionable = await client.get(
        f"/api/activity/toy/{toy_id}/mentionable?q=act-scoped",
        headers=headers,
    )
    assert mentionable.status_code == 200, mentionable.text
    assert scoped.id not in {row["id"] for row in mentionable.json()["data"]}


async def test_change_entries_resolve_foreign_key_names(client, make_user, login):
    _, headers = await _user(make_user, login, "act-fk")
    toy_id = await _toy("activity-fk")
    from app.modules.audit_log.models import AuditLog

    async with SessionLocal() as session:
        target = Position(name="activity-fk-target", code="activity-fk-target")
        session.add(target)
        await session.flush()
        session.add(
            AuditLog(
                entity="toy",
                entity_id=toy_id,
                action="update",
                actor_name="alice",
                changes=[{"field": "position_id", "old": None, "new": target.id}],
            )
        )
        await session.commit()
        target_name = target.name

    timeline = await client.get(
        f"/api/activity/toy/{toy_id}?type=changes", headers=headers
    )
    assert timeline.status_code == 200, timeline.text
    changes = timeline.json()["data"]["items"][0]["changes"]
    assert changes[0]["label"] == "position"
    assert changes[0]["new"] == target_name


async def test_edit_window_and_delete_placeholder(client, make_user, login):
    _, headers = await _user(make_user, login, "act-editor")
    toy_id = await _toy()
    posted = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "original"},
    )
    comment_id = posted.json()["data"]["id"]

    edited = await client.put(
        f"/api/activity/comments/{comment_id}",
        headers=headers,
        json={"body": "edited"},
    )
    assert edited.status_code == 200, edited.text

    async with SessionLocal() as session:
        await session.execute(
            update(RecordComment)
            .where(RecordComment.id == comment_id)
            .values(created_at=datetime.now() - timedelta(hours=2))
        )
        await session.commit()
    closed = await client.put(
        f"/api/activity/comments/{comment_id}",
        headers=headers,
        json={"body": "late"},
    )
    assert closed.status_code == 400, closed.text

    deleted = await client.delete(
        f"/api/activity/comments/{comment_id}", headers=headers
    )
    assert deleted.status_code == 200, deleted.text

    timeline = await client.get(f"/api/activity/toy/{toy_id}", headers=headers)
    comments = [
        item for item in timeline.json()["data"]["items"] if item["kind"] == "comment"
    ]
    assert comments[0]["deleted"] is True


async def test_timeline_pages_through_same_second_entries(client, make_user, login):
    user, headers = await _user(make_user, login, "act-pager")
    toy_id = await _toy("activity-pager")
    moment = datetime.now().replace(microsecond=0)
    async with SessionLocal() as session:
        for index in range(3):
            session.add(
                RecordComment(
                    entity="toy",
                    entity_id=toy_id,
                    author_id=user.id,
                    body=f"page-{index}",
                    created_at=moment,
                )
            )
        await session.commit()

    bodies: list[str] = []
    cursor = None
    for _ in range(10):
        params = {"limit": 1, "type": "comments"}
        if cursor:
            params["cursor"] = cursor
        response = await client.get(
            f"/api/activity/toy/{toy_id}", headers=headers, params=params
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        bodies.extend(item["body"] for item in data["items"])
        cursor = data["next_cursor"]
        if not cursor:
            break

    assert sorted(bodies) == ["page-0", "page-1", "page-2"]


async def test_comment_attachments_must_be_owned(client, make_user, login):
    user, headers = await _user(make_user, login, "act-attach")
    other = await make_user("act-attach-other", "act-attach-other-pass", [])
    toy_id = await _toy("activity-attach")

    from app.modules.attachment_file.models import AttachmentFile
    from app.modules.activity.models import RecordCommentAttachment
    from sqlmodel import select

    async with SessionLocal() as session:
        mine = AttachmentFile(
            name="mine.txt", size=1, extension="txt", path="mine", author_id=user.id
        )
        theirs = AttachmentFile(
            name="theirs.txt",
            size=1,
            extension="txt",
            path="theirs",
            author_id=other.id,
        )
        session.add_all([mine, theirs])
        await session.commit()
        mine_id, theirs_id = mine.id, theirs.id

    denied = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "stolen", "attachment_ids": [theirs_id]},
    )
    assert denied.status_code == 400, denied.text

    posted = await client.post(
        f"/api/activity/toy/{toy_id}/comments",
        headers=headers,
        json={"body": "mine", "attachment_ids": [mine_id]},
    )
    assert posted.status_code == 200, posted.text
    async with SessionLocal() as session:
        linked = list(
            await session.scalars(
                select(RecordCommentAttachment.comment_id).where(
                    RecordCommentAttachment.attachment_id == mine_id
                )
            )
        )
    assert linked == [posted.json()["data"]["id"]]
