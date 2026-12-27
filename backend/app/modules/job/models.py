"""Scheduler bookkeeping (P4-5).

``sys_job`` mirrors the jobs declared by ``scheduled_job`` decorators and holds
the administrator's ``enabled`` / cron edits; ``sys_job_log`` is append-only.
Only jobs present in code can be listed, edited or run — the API never accepts
a job definition from the client.
"""

import json
from datetime import datetime

from apscheduler.triggers.cron import CronTrigger
from pydantic import field_validator
from sqlmodel import Field, SQLModel

from app.common.model import BaseMixin
from app.common.model.types import BoolDefault
from app.extensions.scheduler import CRON_FIELDS


class JobBase(SQLModel):
    job_id: str = Field(index=True, unique=True)
    #: ``cron`` today; ``interval`` is accepted from a decorator but not editable.
    trigger_type: str
    #: JSON object with the APScheduler trigger kwargs.
    trigger_args: str
    enabled: bool = Field(
        default=True, sa_column_kwargs={"server_default": BoolDefault(True)}
    )
    last_run_at: datetime | None = None
    last_status: str | None = None


class Job(JobBase, BaseMixin, table=True):
    __tablename__ = "sys_job"


class JobPublic(JobBase):
    """One row of the admin page, with the crontab rendered for display."""

    id: int
    crontab: str | None = None
    #: Next fire time for cron jobs (preview only; the scheduler owns firing).
    next_run_at: datetime | None = None

    @classmethod
    def from_row(cls, job: "Job") -> "JobPublic":
        """Render a stored job, translating ``trigger_args`` into a crontab."""
        args = json.loads(job.trigger_args)
        crontab = (
            " ".join(str(args.get(field, "*")) for field in CRON_FIELDS)
            if job.trigger_type == "cron"
            else None
        )
        next_run_at = None
        if crontab is not None:
            try:
                next_run_at = CronTrigger.from_crontab(crontab).get_next_fire_time(
                    None, datetime.now()
                )
            except (TypeError, ValueError):
                next_run_at = None
        return cls(
            id=job.id,
            job_id=job.job_id,
            trigger_type=job.trigger_type,
            trigger_args=job.trigger_args,
            crontab=crontab,
            next_run_at=next_run_at,
            enabled=bool(job.enabled),
            last_run_at=job.last_run_at,
            last_status=job.last_status,
        )


class JobUpdate(SQLModel):
    """Partial edit: the switch and/or the crontab expression."""

    enabled: bool | None = None
    crontab: str | None = None

    @field_validator("crontab")
    @classmethod
    def _check_crontab(cls, value: str | None) -> str | None:
        """Reject a bad expression as a 422 before it reaches the scheduler."""
        if value is None:
            return value
        try:
            CronTrigger.from_crontab(value)
        except ValueError as exc:
            raise ValueError(f"invalid crontab: {exc}") from exc
        return value


class JobLogBase(SQLModel):
    job_id: str = Field(index=True)
    started_at: datetime = Field(index=True)
    ended_at: datetime | None = None
    status: str
    error: str | None = None
    trace_id: str | None = None


class JobLog(JobLogBase, BaseMixin, table=True):
    __tablename__ = "sys_job_log"


class JobLogPublic(JobLogBase):
    id: int
