"""Daily purge of login and operation logs older than ``LOG_RETENTION_DAYS``.

Registered like the other module jobs: importing this module queues the cron
entry, and ``install_router_module`` imports ``app.modules.*.scheduled`` at
startup. The purge is a plain ``DELETE`` (logs are never soft-deleted), so
running it twice in a row is a no-op.
"""

from datetime import datetime, timedelta

from sqlalchemy import delete

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions.scheduler import scheduler_service
from app.modules.login_log.models import LoginLog

from .models import OperationLog


async def purge_expired_logs(now: datetime | None = None) -> dict[str, int]:
    """Delete log rows whose timestamp is older than the retention window.

    Args:
        now: Clock override for tests; defaults to the current local time.

    Returns:
        Number of deleted rows per table, keyed by feature name.
    """
    cutoff = (now or datetime.now()) - timedelta(days=settings.LOG_RETENTION_DAYS)
    async with SessionLocal() as session:
        login_result = await session.execute(
            delete(LoginLog).where(LoginLog.login_time < cutoff)
        )
        operation_result = await session.execute(
            delete(OperationLog).where(OperationLog.operation_time < cutoff)
        )
        await session.commit()
    return {
        "login_log": login_result.rowcount,
        "operation_log": operation_result.rowcount,
    }


@scheduler_service.scheduled_job(
    "cron",
    job_id="purge_expired_logs",
    hour="03",
    minute="00",
)
async def purge_expired_logs_job() -> None:
    await purge_expired_logs()
