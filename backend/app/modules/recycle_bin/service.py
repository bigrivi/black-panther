"""Restore and purge soft-deleted records through the service layer (P5-4)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import MANYTOONE
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import logger
from app.middleware.fastapi_sqlalchemy import db
from app.modules.audit_log.collector import set_audit_action
from app.modules.audit_log.models import AuditLog
from app.modules.event_bus.events import publish
from app.utils.datetime import now

from .models import PurgeResult, RecycleFailure, RestoreResult
from .registry import RecycleTarget


async def _deleted_parent(row: Any) -> bool:
    """Whether a MANYTOONE parent of ``row`` is still in the recycle bin."""
    for relation in row.__mapper__.relationships:
        if relation.direction != MANYTOONE:
            continue
        local_columns = list(relation.local_columns)
        if len(local_columns) != 1:
            continue
        value = getattr(row, local_columns[0].key, None)
        if value is None:
            continue
        parent_cls = relation.mapper.class_
        if not hasattr(parent_cls, "expiry_at"):
            continue
        parent = await db.session.get(parent_cls, value)
        if parent is not None and parent.expiry_at is not None:
            return True
    return False


async def _load_deleted(target: RecycleTarget, record_id: Any) -> Any | None:
    primary_key = getattr(target.entity, target.service.primary_key)
    return await target.service.get_one(
        [primary_key == target.service.coerce_primary_key(record_id)],
        include_deleted=True,
        populate_existing=True,
    )


async def restore(target: RecycleTarget, ids: list[int | str]) -> RestoreResult:
    """Clear ``expiry_at`` for rows that are in the recycle bin.

    Each row is isolated in a savepoint, so a unique-key clash only fails that
    row. No cascade: a parent must be restored before its children.
    """
    result = RestoreResult(restored=[], failed=[])
    restored_ids: list[Any] = []
    for record_id in ids:
        row = await _load_deleted(target, record_id)
        if row is None or row.expiry_at is None:
            result.failed.append(
                RecycleFailure(
                    id=record_id, code="not_found", message="Record not found"
                )
            )
            continue
        if await _deleted_parent(row):
            result.failed.append(
                RecycleFailure(
                    id=record_id,
                    code="parent_deleted",
                    message="A parent record is still in the recycle bin",
                )
            )
            continue
        try:
            async with db.session.begin_nested():
                set_audit_action(db.session.sync_session, row, "restore")
                row.expiry_at = None
                db.session.add(row)
                await db.session.flush()
        except IntegrityError:
            result.failed.append(
                RecycleFailure(
                    id=record_id,
                    code="unique_conflict",
                    message="Restoring would duplicate a unique value",
                )
            )
            continue
        result.restored.append(record_id)
        restored_ids.append(record_id)

    if restored_ids:
        await publish(
            f"{target.feature}.restored",
            entity=target.entity.__tablename__,
            payload={"ids": restored_ids},
            session=db.session,
        )
    await db.session.commit()
    return result


async def purge(target: RecycleTarget, ids: list[int | str]) -> PurgeResult:
    """Delete rows that are already in the recycle bin; no cascade."""
    result = PurgeResult(purged=[], failed=[])
    purged_ids: list[Any] = []
    for record_id in ids:
        row = await _load_deleted(target, record_id)
        if row is None or row.expiry_at is None:
            result.failed.append(
                RecycleFailure(
                    id=record_id, code="not_found", message="Record not found"
                )
            )
            continue
        try:
            async with db.session.begin_nested():
                set_audit_action(db.session.sync_session, row, "purge")
                await db.session.delete(row)
                await db.session.flush()
        except IntegrityError:
            result.failed.append(
                RecycleFailure(
                    id=record_id,
                    code="in_use",
                    message="The record is still referenced by other rows",
                )
            )
            continue
        result.purged.append(record_id)
        purged_ids.append(record_id)

    if purged_ids:
        await publish(
            f"{target.feature}.purged",
            entity=target.entity.__tablename__,
            payload={"ids": purged_ids},
            session=db.session,
        )
    await db.session.commit()
    return result


async def deleted_actor(table_name: str, record_id: Any) -> str | None:
    """Who deleted the record, from the newest delete audit row."""
    async with SessionLocal() as session:
        return await session.scalar(
            select(AuditLog.actor_name)
            .where(
                AuditLog.entity == table_name,
                AuditLog.entity_id == record_id,
                AuditLog.action == "delete",
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(1)
        )


async def purge_expired(
    *,
    days: int | None = None,
    moment: datetime | None = None,
) -> dict[str, int]:
    """Hard-delete recycle-bin rows older than the retention window.

    Args:
        days: Override for ``RECYCLE_BIN_RETENTION_DAYS``; ``<= 0`` keeps all.
        moment: Injectable "now" for tests.

    Returns:
        ``{feature: removed_count}``; skipped rows (foreign keys) are not counted.
    """
    from .registry import recycle_targets

    retention = settings.RECYCLE_BIN_RETENTION_DAYS if days is None else days
    if retention <= 0:
        return {}
    cutoff = (moment or now()) - timedelta(days=retention)
    removed: dict[str, int] = {}
    for feature, target in recycle_targets().items():
        count = 0
        async with SessionLocal() as session:
            rows = list(
                await session.scalars(
                    select(target.entity)
                    .where(
                        target.entity.expiry_at.is_not(None),
                        target.entity.expiry_at < cutoff,
                    )
                    .limit(1000)
                )
            )
            for row in rows:
                try:
                    async with session.begin_nested():
                        set_audit_action(session.sync_session, row, "purge")
                        await session.delete(row)
                        await session.flush()
                except IntegrityError:
                    logger.info(
                        f"recycle bin: skipping {feature} row {getattr(row, 'id', '?')} (in use)"
                    )
                    continue
                count += 1
            await session.commit()
        if count:
            removed[feature] = count
    return removed


__all__ = ["deleted_actor", "purge", "purge_expired", "restore"]
