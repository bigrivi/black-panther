"""Delete expired import previews (P5-5)."""

from datetime import datetime, timedelta, timezone

from app.config.settings import settings
from app.extensions import logger
from app.extensions.file_storage import get_storage

from .models import PREVIEW_PREFIX


async def purge_previews(
    *, hours: int | None = None, moment: datetime | None = None
) -> int:
    """Remove preview files older than the retention window.

    Args:
        hours: Override for ``EXPORT_FILE_RETENTION_HOURS``; ``<= 0`` keeps all.
        moment: Injectable "now" for tests; must be timezone aware.

    Returns:
        Number of files removed.
    """
    retention = settings.EXPORT_FILE_RETENTION_HOURS if hours is None else hours
    if retention <= 0:
        return 0
    cutoff = (moment or datetime.now(timezone.utc)) - timedelta(hours=retention)
    storage = get_storage()
    removed = 0
    for key, modified in await storage.list(PREVIEW_PREFIX):
        if modified >= cutoff:
            continue
        try:
            await storage.delete(key)
            removed += 1
        except Exception as exc:  # noqa: BLE001 - one file must not stop cleanup
            logger.error(f"Import preview {key} not removed: {exc}")
    return removed


__all__ = ["purge_previews"]
