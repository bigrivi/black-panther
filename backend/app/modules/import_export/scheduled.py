"""Scheduled import preview cleanup (P5-5)."""

from app.extensions.scheduler import scheduler_service


@scheduler_service.scheduled_job(
    "cron",
    job_id="import_export.purge_previews",
    day_of_week="*",
    hour="04",
    minute="40",
    second="00",
)
async def purge_previews_job() -> None:
    from app.extensions import logger

    from .retention import purge_previews

    removed = await purge_previews()
    if removed:
        logger.info(f"import previews: removed {removed} files")
