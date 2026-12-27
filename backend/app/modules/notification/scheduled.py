from app.database.core import SessionLocal
from app.extensions.scheduler import scheduler_service

from .seed import ensure_defaults


@scheduler_service.add_start_task()
async def seed_notification_defaults() -> None:
    async with SessionLocal() as session:
        await ensure_defaults(session)


@scheduler_service.scheduled_job(
    "cron",
    job_id="notification.purge",
    day_of_week="*",
    hour="04",
    minute="30",
    second="00",
)
async def purge_notifications_job() -> None:
    from app.extensions import logger

    from .retention import purge_notifications

    removed = await purge_notifications()
    if removed:
        logger.info(f"notifications: removed {removed} rows")
