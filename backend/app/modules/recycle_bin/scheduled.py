from app.extensions import logger
from app.extensions.scheduler import scheduler_service

from .service import purge_expired


@scheduler_service.scheduled_job(
    "cron",
    job_id="recycle_bin.purge_expired",
    day_of_week="*",
    hour="02",
    minute="00",
    second="00",
)
async def purge_old_recycled_rows() -> None:
    removed = await purge_expired()
    if removed:
        summary = ", ".join(f"{key}={value}" for key, value in sorted(removed.items()))
        logger.info(f"recycle bin: purged {summary}")
