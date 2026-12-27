from app.extensions import logger
from app.extensions.scheduler import scheduler_service

from .dispatcher import purge_done


@scheduler_service.scheduled_job(
    "cron",
    job_id="event_bus.purge_done",
    day_of_week="*",
    hour="03",
    minute="00",
    second="00",
)
async def purge_delivered_events() -> None:
    removed = await purge_done()
    if removed:
        logger.info(f"event outbox: removed {removed} delivered events")
