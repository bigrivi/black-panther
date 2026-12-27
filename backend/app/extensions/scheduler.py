"""In-process scheduler with a Redis lock per run (P4-5).

Every worker process runs its own scheduler, so each entry point is wrapped in
``_execute``: before the function runs it must win a Redis ``SET NX EX`` whose
key carries both the job id and the scheduled fire time, which makes one
execution per slot across all instances. Every run is also written to
``sys_job_log`` and mirrored onto ``sys_job.last_run_at`` / ``last_status``.

Registration stays a decorator so ``app/modules/*/scheduled.py`` did not change:
importing the module queues the job and ``main.lifespan`` starts the scheduler,
which first syncs the queue into ``sys_job`` (add-only, so an administrator's
``enabled`` / cron edits survive a restart) and then schedules from the stored
copy.
"""

import inspect
import json
from collections.abc import Callable
from datetime import datetime, timezone
from functools import wraps
from typing import Any
from uuid import uuid4

from apscheduler.events import EVENT_JOB_SUBMITTED, JobSubmissionEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config.settings import settings
from app.extensions.logger import logger
from app.extensions.redis import redis_client

#: The five fields of a crontab, in the order ``CronTrigger.from_crontab`` reads.
CRON_FIELDS = ("minute", "hour", "day", "month", "day_of_week")


def _cron_args(kwargs: dict[str, Any]) -> dict[str, str]:
    """Turn decorator kwargs into the crontab fields the admin page edits.

    ``second`` is not part of a crontab. Everything registered today fires on
    a whole minute, so a sub-minute schedule is refused instead of silently
    losing its precision.
    """
    second = str(kwargs.get("second", "0"))
    if second not in ("0", "00"):
        raise ValueError(f"sub-minute cron schedules are not supported: {kwargs!r}")
    return {field: str(kwargs.get(field, "*")) for field in CRON_FIELDS}


class AsyncIOSchedulerService:
    def __init__(self) -> None:
        self.registered_jobs: list[dict[str, Any]] = []
        self.start_tasks: list[Callable] = []
        self.scheduler: AsyncIOScheduler | None = None
        #: job id -> {"enabled": bool, "trigger_args": dict}
        self._state: dict[str, dict[str, Any]] = {}
        #: job id -> the fire time APScheduler handed to the runner.
        self._slots: dict[str, str] = {}

    async def start(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self.scheduler.add_listener(self._remember_scheduled_time, EVENT_JOB_SUBMITTED)
        self.scheduler.start()
        await self.sync_jobs()
        for task in self.start_tasks:
            await task()

    def scheduled_job(self, trigger: str, job_id: str, **kwargs):
        def decorator(func):
            trigger_args = _cron_args(kwargs) if trigger == "cron" else kwargs
            self.registered_jobs.append(
                {
                    "id": job_id,
                    "func": func,
                    "trigger": trigger,
                    "trigger_args": trigger_args,
                }
            )
            return func

        return decorator

    def add_start_task(self):
        def decorator(func):
            self.start_tasks.append(func)

        return decorator

    # --- scheduling ---------------------------------------------------------

    def registered(self, job_id: str) -> dict[str, Any] | None:
        """The registered job, or ``None`` when no module declares it."""
        return next((job for job in self.registered_jobs if job["id"] == job_id), None)

    def state(self, job_id: str) -> dict[str, Any]:
        """The persisted ``enabled`` / trigger settings of one job."""
        return self._state[job_id]

    def reload(self) -> None:
        """(Re)schedule every registered job from ``_state``."""
        if self.scheduler is None:
            return
        for job in self.registered_jobs:
            if self.scheduler.get_job(job["id"]) is not None:
                self.scheduler.remove_job(job["id"])
            state = self._state.get(job["id"])
            if state is None or not state["enabled"]:
                continue
            self.scheduler.add_job(
                self._runner(job),
                job["trigger"],
                id=job["id"],
                **state["trigger_args"],
            )

    def update(
        self, job_id: str, *, enabled: bool, trigger_args: dict[str, Any]
    ) -> None:
        """Apply an administrator's edit and reschedule the job."""
        self._state[job_id] = {"enabled": enabled, "trigger_args": trigger_args}
        self.reload()

    async def sync_jobs(self) -> None:
        """Insert jobs missing from ``sys_job`` and load the stored settings.

        Rows are never deleted (a job removed from code keeps its history) and
        never overwritten, so an administrator's ``enabled`` / cron edit wins
        over the decorator defaults on every restart.
        """
        from sqlmodel import select

        from app.database.core import SessionLocal
        from app.modules.job.models import Job

        state: dict[str, dict[str, Any]] = {}
        try:
            async with SessionLocal() as session:
                rows = {
                    row.job_id: row
                    for row in (await session.scalars(select(Job))).all()
                }
                for job in self.registered_jobs:
                    row = rows.get(job["id"])
                    if row is None:
                        session.add(
                            Job(
                                job_id=job["id"],
                                trigger_type=job["trigger"],
                                trigger_args=json.dumps(job["trigger_args"]),
                                enabled=True,
                            )
                        )
                        state[job["id"]] = {
                            "enabled": True,
                            "trigger_args": dict(job["trigger_args"]),
                        }
                    else:
                        state[job["id"]] = {
                            "enabled": bool(row.enabled),
                            "trigger_args": json.loads(row.trigger_args),
                        }
                await session.commit()
        except Exception as exc:  # noqa: BLE001 -- a stale schema must not stop the app
            logger.error(f"could not sync scheduled jobs, using defaults: {exc}")
            state = {
                job["id"]: {"enabled": True, "trigger_args": job["trigger_args"]}
                for job in self.registered_jobs
            }
        self._state = state
        self.reload()

    # --- execution ----------------------------------------------------------

    def _remember_scheduled_time(self, event: JobSubmissionEvent) -> None:
        """Keep the fire time of the run about to start, as a lock slot."""
        fire = event.scheduled_run_time.astimezone(timezone.utc)
        self._slots[event.job_id] = f"{fire:%Y%m%d%H%M%S}"

    def _runner(self, job: dict[str, Any]):
        @wraps(job["func"])
        async def run() -> None:
            await self.execute(job["id"])

        return run

    async def execute(self, job_id: str, *, manual: bool = False) -> str:
        """Run one job under the distributed lock and log the outcome.

        Args:
            job_id: A job id declared by a ``scheduled_job`` decorator.
            manual: Use a fresh slot, i.e. an explicit "run now" that is not
                deduplicated against the scheduled slot.

        Returns:
            ``"success"``, ``"failure"`` or ``"skipped"`` (lock held elsewhere).

        Raises:
            KeyError: When ``job_id`` is not registered in code.
        """
        job = self.registered(job_id)
        if job is None:
            raise KeyError(job_id)

        # A scheduled run already has its fire time; a direct call (tests, the
        # run-now route) falls back to the current minute, which is identical
        # on every instance as long as their clocks agree.
        slot = (
            f"manual:{uuid4().hex}"
            if manual
            else self._slots.pop(job_id, None) or f"{datetime.now():%Y%m%d%H%M}"
        )
        key = f"scheduler_lock:{job_id}:{slot}"
        if not await redis_client.set(
            key, "1", nx=True, ex=settings.SCHEDULER_LOCK_TTL_SECONDS
        ):
            logger.info(f"scheduled job {job_id} skipped: already running")
            return "skipped"

        # The key needs no explicit release: it is scoped to this slot and the
        # TTL expires it long before the slot comes round again.
        started = datetime.now()
        status, error = "success", None
        try:
            result = job["func"]()
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001 -- one job must not stop the scheduler
            status = "failure"
            error = f"{type(exc).__name__}: {exc}"
            logger.error(f"scheduled job {job_id} failed: {exc}")
        await self._record(job_id, started, status, error)
        return status

    async def _record(
        self, job_id: str, started_at: datetime, status: str, error: str | None
    ) -> None:
        """Write the run to ``sys_job_log`` and update the job's summary."""
        from asgi_correlation_id import correlation_id
        from sqlmodel import select

        from app.database.core import SessionLocal
        from app.modules.job.models import Job, JobLog

        try:
            async with SessionLocal() as session:
                job = await session.scalar(select(Job).where(Job.job_id == job_id))
                if job is None:
                    return
                job.last_run_at = started_at
                job.last_status = status
                session.add(
                    JobLog(
                        job_id=job_id,
                        started_at=started_at,
                        ended_at=datetime.now(),
                        status=status,
                        # The column is a VARCHAR(255); a driver traceback must not
                        # turn a recorded failure into an insert error.
                        error=error[:255] if error else None,
                        trace_id=correlation_id.get(),
                    )
                )
                await session.commit()
        except Exception as exc:  # noqa: BLE001 -- logging must not break scheduling
            logger.error(f"could not record scheduled job {job_id}: {exc}")


scheduler_service = AsyncIOSchedulerService()
