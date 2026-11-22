"""Remove expired task result files (P5-2)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import logger
from app.extensions.file_storage import get_storage
from app.utils.datetime import now

from .models import STATUS_SUCCEEDED, Task


async def purge_results(
    *, hours: int | None = None, moment: datetime | None = None
) -> int:
    """Delete result files older than the retention window.

    Args:
        hours: Override for ``TASK_RESULT_RETENTION_HOURS``; ``<= 0`` keeps all.
        moment: Injectable "now" for tests.

    Returns:
        Number of files removed.
    """
    retention = settings.TASK_RESULT_RETENTION_HOURS if hours is None else hours
    if retention <= 0:
        return 0
    cutoff = (moment or now()) - timedelta(hours=retention)
    storage = get_storage()
    removed = 0
    async with SessionLocal() as session:
        rows = list(
            await session.scalars(
                select(Task).where(
                    Task.status == STATUS_SUCCEEDED,
                    Task.finished_at < cutoff,
                    Task.result.is_not(None),
                )
            )
        )
        for row in rows:
            key = (row.result or {}).get("file_key")
            if key:
                try:
                    await storage.delete(key)
                    removed += 1
                except Exception as exc:  # noqa: BLE001 - one file must not stop cleanup
                    logger.error(f"Task result {key} not removed: {exc}")
                    continue
            row.result = None
        await session.commit()
    return removed


__all__ = ["purge_results"]
