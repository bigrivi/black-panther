"""Activity timeline and comments (P5-7)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_
from sqlmodel import select as sql_select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors
from app.modules.audit_log.models import AuditLog
from app.modules.event_bus.events import publish
from app.modules.schema.api import get_module_ui_schema
from app.modules.user.models import User, UserRoleLink
from app.utils.datetime import now

from .models import CommentCreate, RecordComment, RecordCommentAttachment


def _labels(module: str) -> dict[str, str]:
    try:
        schema = get_module_ui_schema(module, "list")
    except Exception:
        return {}
    return {field["name"]: field["label"] for field in schema["fields"]}


def _references(module: str) -> dict[str, str]:
    try:
        schema = get_module_ui_schema(module, "list")
    except Exception:
        return {}
    return {
        field["name"]: field["reference"]
        for field in schema["fields"]
        if field.get("reference")
    }


async def _reference_names(
    references: dict[str, str], audits: list[AuditLog]
) -> dict[tuple[str, str], str]:
    """Resolve foreign-key ids in audit changes to display names (max 100)."""
    from app.modules.import_export.columns import display_field, module_info

    wanted: dict[str, set[str]] = {}
    seen: set[tuple[str, str]] = set()
    for audit in audits:
        for change in audit.changes or []:
            reference = references.get(change.get("field"))
            if not reference:
                continue
            for key in ("old", "new"):
                value = change.get(key)
                if value is None or value == "":
                    continue
                pair = (reference, str(value))
                if pair in seen or len(seen) >= 100:
                    continue
                seen.add(pair)
                wanted.setdefault(reference, set()).add(str(value))
    names: dict[tuple[str, str], str] = {}
    for reference, values in wanted.items():
        try:
            info = module_info(reference)
        except Exception:
            continue
        display = display_field(reference, info.entity)
        if not display:
            continue
        ids = []
        for value in values:
            try:
                ids.append(int(value))
            except (TypeError, ValueError):
                continue
        if not ids:
            continue
        primary = getattr(info.entity, info.service.primary_key)
        async with SessionLocal() as session:
            rows = await session.execute(
                sql_select(primary, getattr(info.entity, display)).where(
                    primary.in_(ids)
                )
            )
        for row_id, label in rows:
            names[(reference, str(row_id))] = str(label)
    return names


def _formatted_changes(
    audit: AuditLog,
    labels: dict[str, str],
    references: dict[str, str],
    names: dict[tuple[str, str], str],
) -> list[dict[str, Any]]:
    formatted = []
    for change in audit.changes or []:
        field = change.get("field")
        if field in {"password", "custom_data"}:
            formatted.append(
                {
                    "field": field,
                    "label": labels.get(field, field),
                    "redacted": True,
                }
            )
            continue
        reference = references.get(field)
        old = change.get("old")
        new = change.get("new")
        if reference:
            if old is not None:
                old = names.get((reference, str(old)), old)
            if new is not None:
                new = names.get((reference, str(new)), new)
        formatted.append(
            {
                "field": field,
                "label": labels.get(field, field),
                "old": old,
                "new": new,
            }
        )
    return formatted


async def load_record(module: str, record_id: int, user: Any):
    """Load a visible record through the module service (scope + soft delete)."""
    from app.modules.import_export.columns import module_info

    info = module_info(module)
    row = await info.service.get_one(
        [getattr(info.entity, info.service.primary_key) == record_id],
        include_deleted=False,
    )
    if row is None:
        raise errors.NotFoundError(msg="Record not found")
    return info, row


def _can(user: Any, permission: str) -> bool:
    return permission in (getattr(user, "permissions", None) or [])


async def _users_with_show(session, module: str, ids: set[int] | list[int]) -> set[int]:
    """Users whose active roles grant ``{module}:show``."""
    if not ids:
        return set()
    from app.common.model.link import RoleActionLink
    from app.modules.resource.action.models import Action
    from app.modules.resource.models import Resource
    from app.modules.role.models import Role

    rows = await session.scalars(
        sql_select(UserRoleLink.user_id)
        .join(Role, Role.id == UserRoleLink.role_id)
        .join(RoleActionLink, RoleActionLink.role_id == Role.id)
        .join(Action, Action.id == RoleActionLink.action_id)
        .join(Resource, Resource.id == Action.resource_id)
        .where(
            Resource.key == module,
            Action.name == "show",
            Role.valid_state == True,  # noqa: E712
            or_(Role.expiry_at.is_(None), Role.expiry_at > datetime.now()),
            UserRoleLink.user_id.in_(ids),
        )
        .distinct()
    )
    return {row for row in rows}


async def _user_sees_record(module: str, record_id: int, user_id: int) -> bool:
    """Whether ``user_id`` may see the record under its own data scope."""
    from types import SimpleNamespace

    from sqlalchemy import select as sa_select

    from app.common.security.data_scope import data_scope_condition
    from app.common.security.jwt import load_current_user
    from app.exception.errors import TokenError
    from app.modules.import_export.columns import module_info

    try:
        viewer = await load_current_user(user_id)
    except TokenError:
        return False
    info = module_info(module)
    entity = info.entity
    condition = data_scope_condition(
        entity,
        SimpleNamespace(user=viewer),
        owner_field=getattr(entity, "__data_scope_owner_field__", "created_by"),
    )
    if condition is None:
        return True
    statement = sa_select(1).where(
        getattr(entity, info.service.primary_key) == record_id,
        condition,
    )
    if hasattr(entity, "expiry_at"):
        statement = statement.where(
            or_(entity.expiry_at.is_(None), entity.expiry_at > now())
        )
    async with SessionLocal() as session:
        return (await session.execute(statement)).first() is not None


async def _resolve_mentions(
    module: str, ids: list[int], record_id: int
) -> tuple[list[int], list[int]]:
    if not ids:
        return [], []
    async with SessionLocal() as session:
        active = set(
            await session.scalars(
                sql_select(User.id).where(
                    User.id.in_(ids),
                    User.is_active == True,  # noqa: E712
                    User.valid_state == True,  # noqa: E712
                )
            )
        )
        allowed = await _users_with_show(session, module, active)
    allowed = {
        uid
        for uid in allowed
        if uid in active and await _user_sees_record(module, record_id, uid)
    }
    return [uid for uid in ids if uid in allowed], [
        uid for uid in ids if uid not in allowed
    ]


async def timeline(
    module: str,
    record_id: int,
    user: Any,
    *,
    kind: str = "all",
    cursor: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    _info, _row = await load_record(module, record_id, user)
    if not _can(user, f"{module}:show"):
        raise errors.ForbiddenError(msg="Permission denied")
    table = _info.entity.__tablename__

    after = None
    after_audit_id = after_comment_id = None
    if cursor:
        boundary, _sep, rest = cursor.partition("|")
        try:
            after = datetime.fromisoformat(boundary)
        except ValueError:
            raise errors.BadRequestError(msg="invalid cursor")
        audit_part, _sep, comment_part = rest.partition("|")
        after_audit_id = int(audit_part) if audit_part.isdigit() else None
        after_comment_id = int(comment_part) if comment_part.isdigit() else None

    async with SessionLocal() as session:
        audits: list[AuditLog] = []
        comments: list[RecordComment] = []
        if kind in {"all", "changes"}:
            query = sql_select(AuditLog).where(
                AuditLog.entity == table, AuditLog.entity_id == record_id
            )
            if after and after_audit_id is None:
                query = query.where(AuditLog.created_at <= after)
            elif after:
                query = query.where(
                    or_(
                        AuditLog.created_at < after,
                        and_(
                            AuditLog.created_at == after,
                            AuditLog.id < after_audit_id,
                        ),
                    )
                )
            audits = list(
                await session.scalars(
                    query.order_by(
                        AuditLog.created_at.desc(), AuditLog.id.desc()
                    ).limit(limit)
                )
            )
        if kind in {"all", "comments"}:
            query = sql_select(RecordComment).where(
                RecordComment.entity == table, RecordComment.entity_id == record_id
            )
            if after and after_comment_id is None:
                query = query.where(RecordComment.created_at <= after)
            elif after:
                query = query.where(
                    or_(
                        RecordComment.created_at < after,
                        and_(
                            RecordComment.created_at == after,
                            RecordComment.id < after_comment_id,
                        ),
                    )
                )
            comments = list(
                await session.scalars(
                    query.order_by(
                        RecordComment.created_at.desc(), RecordComment.id.desc()
                    ).limit(limit)
                )
            )

        author_ids = {comment.author_id for comment in comments}
        authors = {}
        if author_ids:
            authors = {
                row.id: row.login_name
                for row in await session.scalars(
                    sql_select(User).where(User.id.in_(author_ids))
                )
            }

    entries: list[dict[str, Any]] = []
    labels = _labels(module)
    references = _references(module)
    names = await _reference_names(references, audits)
    for audit in audits:
        entries.append(
            {
                "kind": "change",
                "id": f"a{audit.id}",
                "action": audit.action,
                "actor": audit.actor_name,
                "created_at": audit.created_at.isoformat()
                if audit.created_at
                else None,
                "changes": _formatted_changes(audit, labels, references, names),
            }
        )
    for comment in comments:
        entries.append(
            {
                "kind": "comment",
                "id": f"c{comment.id}",
                "comment_id": comment.id,
                "author": authors.get(comment.author_id),
                "author_id": comment.author_id,
                "body": comment.body,
                "mentions": comment.mentions,
                "edited_at": comment.edited_at.isoformat()
                if comment.edited_at
                else None,
                "created_at": comment.created_at.isoformat()
                if comment.created_at
                else None,
                "deleted": comment.expiry_at is not None,
                "can_edit": comment.author_id == getattr(user, "id", None)
                and comment.expiry_at is None
                and comment.created_at
                and now() - comment.created_at
                < timedelta(minutes=settings.COMMENT_EDIT_WINDOW_MINUTES),
                "can_delete": comment.author_id == getattr(user, "id", None)
                or _can(user, "activity:moderate"),
            }
        )
    entries.sort(key=lambda item: (item["created_at"] or "", item["id"]), reverse=True)
    page = entries[:limit]
    next_cursor = None
    exhausted = len(entries) <= limit and len(audits) < limit and len(comments) < limit
    if page and not exhausted:
        last_audit = next((item for item in page if item["kind"] == "change"), None)
        last_comment = next((item for item in page if item["kind"] == "comment"), None)
        next_cursor = "|".join(
            [
                page[-1]["created_at"] or "",
                str(last_audit["id"][1:]) if last_audit else "",
                str(last_comment["comment_id"]) if last_comment else "",
            ]
        )
    return {"items": page, "next_cursor": next_cursor}


async def create_comment(
    module: str, record_id: int, user: Any, payload: CommentCreate
) -> RecordComment:
    if not _can(user, f"{module}:comment"):
        raise errors.ForbiddenError(msg="Permission denied")
    info, _row = await load_record(module, record_id, user)
    body = (payload.body or "").strip()
    if not body:
        raise errors.BadRequestError(msg="body must not be empty")
    if len(body) > 5000:
        raise errors.BadRequestError(msg="body is limited to 5000 characters")
    if len(payload.attachment_ids) > 5:
        raise errors.BadRequestError(msg="at most 5 attachments")

    async with SessionLocal() as session:
        if payload.parent_id is not None:
            parent = await session.get(RecordComment, payload.parent_id)
            if (
                parent is None
                or parent.parent_id is not None
                or parent.entity != info.entity.__tablename__
                or parent.entity_id != record_id
            ):
                raise errors.BadRequestError(msg="invalid parent comment")
        mentions, ignored = await _resolve_mentions(module, payload.mentions, record_id)
        attachments = []
        if payload.attachment_ids:
            from app.modules.attachment_file.models import AttachmentFile

            attachments = list(
                await session.scalars(
                    sql_select(AttachmentFile).where(
                        AttachmentFile.id.in_(payload.attachment_ids),
                        AttachmentFile.author_id == getattr(user, "id", None),
                    )
                )
            )
            if len(attachments) != len(payload.attachment_ids):
                raise errors.BadRequestError(msg="attachment not owned or missing")

        comment = RecordComment(
            entity=info.entity.__tablename__,
            entity_id=record_id,
            parent_id=payload.parent_id,
            author_id=getattr(user, "id", None),
            body=body,
            mentions=mentions,
        )
        session.add(comment)
        await session.flush()
        for attachment in attachments:
            session.add(
                RecordCommentAttachment(
                    comment_id=comment.id, attachment_id=attachment.id
                )
            )
            attachment.is_used = True
        await publish(
            "comment.created",
            entity=info.entity.__tablename__,
            entity_id=record_id,
            payload={
                "comment_id": comment.id,
                "recipient_id": getattr(user, "id", None),
            },
            session=session,
        )
        if mentions:
            await publish(
                "comment.mentioned",
                entity=info.entity.__tablename__,
                entity_id=record_id,
                payload={
                    "comment_id": comment.id,
                    "recipients": mentions,
                    "recipient_id": getattr(user, "id", None),
                },
                session=session,
            )
        await session.commit()
        return comment


async def update_comment(comment_id: int, user: Any, body: str) -> RecordComment:
    async with SessionLocal() as session:
        comment = await session.get(RecordComment, comment_id)
        if comment is None or comment.expiry_at is not None:
            raise errors.NotFoundError(msg="Comment not found")
        if comment.author_id != getattr(user, "id", None):
            raise errors.ForbiddenError(msg="Permission denied")
        if comment.created_at and now() - comment.created_at > timedelta(
            minutes=settings.COMMENT_EDIT_WINDOW_MINUTES
        ):
            raise errors.BadRequestError(msg="the edit window has closed")
        if len(body) > 5000:
            raise errors.BadRequestError(msg="body is limited to 5000 characters")
        comment.body = body
        comment.edited_at = now()
        await session.commit()
        return comment


async def delete_comment(comment_id: int, user: Any) -> None:
    async with SessionLocal() as session:
        comment = await session.get(RecordComment, comment_id)
        if comment is None or comment.expiry_at is not None:
            raise errors.NotFoundError(msg="Comment not found")
        if comment.author_id != getattr(user, "id", None) and not _can(
            user, "activity:moderate"
        ):
            raise errors.ForbiddenError(msg="Permission denied")
        comment.expiry_at = now()
        await session.commit()


async def mentionable(
    module: str, record_id: int, user: Any, query: str
) -> list[dict[str, Any]]:
    if not _can(user, f"{module}:comment"):
        raise errors.ForbiddenError(msg="Permission denied")
    await load_record(module, record_id, user)
    async with SessionLocal() as session:
        users = list(
            await session.scalars(
                sql_select(User)
                .where(
                    User.is_active == True,  # noqa: E712
                    User.valid_state == True,  # noqa: E712
                    or_(
                        User.login_name.like(f"%{query}%"),
                        User.user_name.like(f"%{query}%"),
                    ),
                )
                .limit(10)
            )
        )
    async with SessionLocal() as session:
        allowed = await _users_with_show(session, module, {row.id for row in users})
    allowed = {
        uid for uid in allowed if await _user_sees_record(module, record_id, uid)
    }
    return [
        {"id": row.id, "name": row.user_name or row.login_name}
        for row in users
        if row.id in allowed
    ]


__all__ = [
    "create_comment",
    "delete_comment",
    "mentionable",
    "timeline",
    "update_comment",
]
