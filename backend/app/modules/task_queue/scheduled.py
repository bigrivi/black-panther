from app.extensions import logger
from app.extensions.scheduler import scheduler_service

from .retention import purge_results


@scheduler_service.scheduled_job(
    "cron",
    job_id="task_queue.purge_results",
    day_of_week="*",
    hour="04",
    minute="00",
    second="00",
)
async def purge_task_results() -> None:
    removed = await purge_results()
    if removed:
        logger.info(f"task queue: removed {removed} expired result files")
