"""Capture field-level changes for the audit trail.

Why session events instead of the service hooks: BetterCRUD's ``on_*`` hooks
only fire for the generated CRUD routes, while the handwritten services
(``UserService.update_password``, ``RoleService``, the seed, the CLI) write
through the session directly. A session event sees all of them, and because the
rows go into the *same* transaction a rollback takes the audit row with it.

Deletes are the exception: BetterCRUD deletes with a Core ``DELETE``/``UPDATE``
statement (``_batch_delete`` / ``_soft_delete``), which bypasses the unit of
work entirely. Those are recorded from ``ServiceBase.on_before_delete``, which
runs inside the same transaction.
"""

import json
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy import event, insert, inspect
from sqlalchemy.orm import Session as SyncSession

from app.config.settings import settings
from app.extensions import logger
from app.middleware.request_context import get_request
from app.utils.trace_id import get_request_trace_id

from .enums import ActorType, AuditAction
from .models import AuditLog

MASK = "***"
MAX_VALUE_LENGTH = 2000

#: Bookkeeping columns: ``updated_at`` moves on every write, so auditing it
#: would add a second, meaningless entry to every change.
ALWAYS_EXCLUDED = frozenset({"created_at", "updated_at", "expiry_at"})

#: Sensitive attribute names, reused from the operation-log masking (P0-7).
SENSITIVE_FIELDS = frozenset(key.lower() for key in settings.OPERA_LOG_MASK_KEYS)

#: Audit action to the past tense an event name uses (``user.created``).
WEBHOOK_EVENT_ACTIONS = {
    AuditAction.CREATE: "created",
    AuditAction.UPDATE: "updated",
    AuditAction.DELETE: "deleted",
}

_EVENT_FIELDS = (
    "trace_id",
    "entity",
    "entity_id",
    "action",
    "changes",
    "actor_id",
    "actor_name",
    "actor_type",
    "token_name",
    "created_at",
)

_registered = False


def _jsonable(value: Any) -> Any:
    """Coerce a column value into something ``json.dumps`` accepts."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str):
        return value[:MAX_VALUE_LENGTH]
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)[:MAX_VALUE_LENGTH]
    return text[:MAX_VALUE_LENGTH]


def _audited_attributes(model: Any) -> list[str]:
    """Column names of ``model`` that participate in the audit trail."""
    excluded = ALWAYS_EXCLUDED | set(getattr(model, "__audit_exclude_fields__", ()))
    return [
        attr.key
        for attr in inspect(model).mapper.column_attrs
        if attr.key not in excluded
    ]


def is_audited(obj: Any) -> bool:
    """Whether writes to ``obj`` are recorded.

    Excluded: models that opt out with ``__audit_exclude__``, the ``sys_*``
    tables (the audit table itself plus the two log tables, which are logs
    rather than business data), and the ``*_link`` association tables.
    """
    if getattr(type(obj), "__audit_exclude__", False):
        return False
    table = getattr(obj, "__tablename__", "")
    return not (table.startswith("sys_") or table.endswith("_link"))


def _value(obj: Any, field: str) -> Any:
    if field.lower() in SENSITIVE_FIELDS:
        return MASK
    return _jsonable(getattr(obj, field, None))


def _changes_for_new(obj: Any) -> list[dict]:
    return [
        {"field": field, "old": None, "new": _value(obj, field)}
        for field in _audited_attributes(obj)
    ]


def _changes_for_dirty(obj: Any) -> list[dict]:
    state = inspect(obj)
    changes = []
    for field in _audited_attributes(obj):
        history = state.attrs[field].history
        if not history.has_changes():
            continue
        if field.lower() in SENSITIVE_FIELDS:
            changes.append({"field": field, "old": MASK, "new": MASK})
            continue
        old = history.deleted[0] if history.deleted else None
        new = history.added[0] if history.added else None
        changes.append({"field": field, "old": _jsonable(old), "new": _jsonable(new)})
    return changes


def _changes_for_deleted(obj: Any) -> list[dict]:
    """The values a deleted record held, as ``old`` entries."""
    return [
        {"field": field, "old": _value(obj, field), "new": None}
        for field in _audited_attributes(obj)
    ]


def actor_context() -> dict[str, Any]:
    """Identify the writer from the current request, if there is one."""
    request = get_request()
    if request is None:
        return {
            "trace_id": None,
            "actor_id": None,
            "actor_name": None,
            "actor_type": ActorType.SYSTEM,
            "token_name": None,
        }
    # ``request.scope`` rather than ``request.user``: a session write can happen
    # while AuthenticationMiddleware is still resolving the user (PAT
    # ``last_used_at``), where ``request.user`` would raise.
    user = request.scope.get("user")
    trace_id = get_request_trace_id(request)
    return {
        "trace_id": None if trace_id == "-" else trace_id,
        "actor_id": getattr(user, "id", None),
        "actor_name": getattr(user, "login_name", None),
        "actor_type": getattr(request.state, "actor_type", ActorType.HUMAN),
        "token_name": getattr(request.state, "token_name", None),
    }


def _row(action: str, obj: Any, changes: list[dict]) -> dict:
    return {
        **actor_context(),
        "action": action,
        "entity": obj.__tablename__,
        "entity_id": getattr(obj, "id", None),
        "changes": changes,
        "created_at": datetime.now(),
    }


def set_audit_action(session: SyncSession, obj: Any, action: str) -> None:
    """Record the next flush of ``obj`` with a custom action name.

    Used by the recycle bin so a restore/purge shows up as such instead of a
    generic update/delete. The override applies once and is forgotten if the
    flush fails.
    """
    session.info.setdefault("audit_action_override", {})[id(obj)] = action


def _rows_for_flush(session: SyncSession) -> list[dict]:
    """Build the audit rows a flush implies, before the unit of work runs.

    The ORM object is carried alongside the values because a freshly inserted
    row has no primary key yet; it is read again after the flush.
    """
    rows: list[dict] = []
    overrides: dict[int, str] = session.info.get("audit_action_override") or {}
    for obj in session.new:
        if is_audited(obj):
            row = _row(AuditAction.CREATE, obj, _changes_for_new(obj))
            # Not generated yet: read back after the insert.
            row["entity_id"] = None
            rows.append({"obj": obj, **row})
    for obj in session.dirty:
        if not is_audited(obj) or not session.is_modified(
            obj, include_collections=False
        ):
            continue
        changes = _changes_for_dirty(obj)
        override = overrides.pop(id(obj), None)
        # A write that only moved ``updated_at`` is not a business change.
        if not changes and override:
            # Recycle restore only clears ``expiry_at``, which is normally not
            # audited; keep the action meaningful with an explicit entry.
            history = inspect(obj).attrs["expiry_at"].history
            old = history.deleted[0] if history.deleted else None
            new = history.added[0] if history.added else None
            changes = [
                {
                    "field": "expiry_at",
                    "old": _jsonable(old),
                    "new": _jsonable(new),
                }
            ]
        if changes:
            action = override or AuditAction.UPDATE
            rows.append({"obj": obj, **_row(action, obj, changes)})
    for obj in session.deleted:
        if is_audited(obj):
            action = overrides.pop(id(obj), AuditAction.DELETE)
            rows.append({"obj": obj, **_row(action, obj, _changes_for_deleted(obj))})
    return rows


def _insert(session: SyncSession, values: dict) -> None:
    """Insert one row in its own savepoint, never failing the caller.

    A failed audit insert must not fail the business write: the savepoint is
    rolled back, the error is logged, and the request continues. Losing an
    audit row is bad; losing a committed business change is worse.
    """
    try:
        with session.begin_nested():
            session.execute(insert(AuditLog).values(**values))
    except Exception as exc:  # noqa: BLE001 - audit must never break the write
        logger.error(f"Audit row for {values['entity']} not written: {exc}")


def _before_flush(session: SyncSession, _flush_context, _instances) -> None:
    # Re-entered by the audit insert itself; the pending rows are already built.
    if session.info.get("audit_writing"):
        return
    # Overwritten on every flush so a failed flush cannot replay stale rows.
    session.info["audit_pending"] = _rows_for_flush(session)


def _after_flush(session: SyncSession, _flush_context) -> None:
    rows = session.info.pop("audit_pending", None)
    if not rows:
        return
    session.info["audit_writing"] = True
    try:
        for row in rows:
            obj = row.pop("obj")
            if row["entity_id"] is None:
                row["entity_id"] = getattr(obj, "id", None)
            _insert(session, row)
            _queue_event(session, row)
            _enqueue_outbox(session, row)
    finally:
        session.info.pop("audit_writing", None)


def _queue_event(session: SyncSession, row: dict[str, Any]) -> None:
    """Remember an event to publish once the transaction commits (P4-12)."""
    action = row["action"]
    if action not in WEBHOOK_EVENT_ACTIONS:
        return
    event = f"{row['entity']}.{WEBHOOK_EVENT_ACTIONS[action]}"
    payload = {key: row[key] for key in _EVENT_FIELDS if key in row}
    payload["event"] = event
    session.info.setdefault("audit_events", []).append(payload)


def _enqueue_outbox(
    session: SyncSession, row: dict[str, Any], *, savepoint: bool = True
) -> None:
    """Mirror the audit event into the transactional outbox (P5-1).

    Written in the same transaction, so a rollback removes it. A failure is
    logged and swallowed: the business write must still commit.
    """
    action = row["action"]
    if action not in WEBHOOK_EVENT_ACTIONS:
        return
    from app.modules.event_bus.events import enqueue_sync

    event_type = f"{row['entity']}.{WEBHOOK_EVENT_ACTIONS[action]}"
    values = dict(
        entity=row["entity"],
        entity_id=row["entity_id"],
        payload={"changes": row["changes"]},
        actor_id=row.get("actor_id"),
        actor_type=row.get("actor_type"),
        trace_id=row.get("trace_id"),
    )
    try:
        if savepoint:
            with session.begin_nested():
                enqueue_sync(session, event_type, **values)
        else:
            enqueue_sync(session, event_type, **values)
    except Exception as exc:  # noqa: BLE001 - the outbox must not break the write
        logger.error(f"Event outbox row for {event_type} not written: {exc}")


def _after_commit(session: SyncSession) -> None:
    """Publish queued events only after the business write is durable."""
    events = session.info.pop("audit_events", None)
    if not events:
        return
    from app.modules.webhook.dispatcher import schedule_events

    schedule_events(events)


def _after_rollback(session: SyncSession) -> None:
    session.info.pop("audit_events", None)
    session.info.pop("audit_pending", None)
    session.info.pop("audit_action_override", None)


async def record_deletes(entities: list[Any] | None) -> None:
    """Record records deleted through a Core statement, in the same transaction.

    Called from ``ServiceBase.on_before_delete``, which BetterCRUD runs right
    before its bulk ``DELETE``/``UPDATE``.
    """
    from app.middleware.fastapi_sqlalchemy import db

    for obj in entities or []:
        if not is_audited(obj):
            continue
        values = {
            **_row(AuditAction.DELETE, obj, _changes_for_deleted(obj)),
            "entity_id": getattr(obj, "id", None),
        }
        try:
            async with db.session.begin_nested():
                await db.session.execute(insert(AuditLog).values(**values))
        except Exception as exc:  # noqa: BLE001 - audit must never break the write
            logger.error(f"Audit row for {values['entity']} not written: {exc}")
            continue
        _queue_event(db.session.sync_session, values)
        # Already inside the async nested transaction; a second savepoint would
        # cross greenlet boundaries.
        _enqueue_outbox(db.session.sync_session, values, savepoint=False)


def register_audit_listeners() -> None:
    """Attach the session events once per process."""
    global _registered
    if _registered:
        return
    event.listen(SyncSession, "before_flush", _before_flush)
    event.listen(SyncSession, "after_flush", _after_flush)
    event.listen(SyncSession, "after_commit", _after_commit)
    event.listen(SyncSession, "after_rollback", _after_rollback)
    _registered = True
