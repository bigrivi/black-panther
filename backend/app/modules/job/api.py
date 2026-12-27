"""Scheduled-job administration (P4-5).

Only jobs declared by a ``scheduled_job`` decorator are visible: the client can
toggle them, edit their crontab and run them, never define one. Function names
or commands from the request are never executed.
"""

import json

from fastapi import APIRouter, Body, Depends, Path, Query
from sqlmodel import select

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission
from app.database.core import SessionLocal
from app.exception import errors
from app.extensions.scheduler import CRON_FIELDS, scheduler_service

from .models import Job, JobLog, JobLogPublic, JobPublic, JobUpdate

router = APIRouter()
log_router = APIRouter()


def _registered(job_id: str) -> None:
    """Reject a job id that only exists as a stale database row."""
    if scheduler_service.registered(job_id) is None:
        raise errors.NotFoundError(msg="Scheduled job not found")


@router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("job:list")),
        DependsRBAC,
    ],
    response_model=ResponseModel[list[JobPublic]],
)
async def list_jobs():
    """Every job declared in code, with its persisted settings."""
    registered = {job["id"] for job in scheduler_service.registered_jobs}
    async with SessionLocal() as session:
        rows = (await session.scalars(select(Job).order_by(Job.job_id))).all()
        return response_base.success(
            data=[JobPublic.from_row(row) for row in rows if row.job_id in registered]
        )


@router.put(
    "/{job_id}",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("job:update")),
        DependsRBAC,
    ],
    response_model=ResponseModel[JobPublic],
)
async def update_job(
    job_id: str = Path(..., title="The job id declared in code"),
    payload: JobUpdate = Body(...),
):
    """Enable/disable a job or replace its crontab (``m h dom mon dow``)."""
    _registered(job_id)
    if payload.enabled is None and payload.crontab is None:
        raise errors.BadRequestError(msg="Nothing to update")

    async with SessionLocal() as session:
        job = await session.scalar(select(Job).where(Job.job_id == job_id))
        if job is None:
            raise errors.NotFoundError(msg="Scheduled job not found")
        if payload.crontab is not None:
            if job.trigger_type != "cron":
                raise errors.BadRequestError(msg="Only cron jobs have a crontab")
            job.trigger_args = json.dumps(
                dict(zip(CRON_FIELDS, payload.crontab.split(), strict=True))
            )
        if payload.enabled is not None:
            job.enabled = payload.enabled
        public = JobPublic.from_row(job)
        enabled, trigger_args = job.enabled, json.loads(job.trigger_args)
        await session.commit()

    scheduler_service.update(job_id, enabled=bool(enabled), trigger_args=trigger_args)
    return response_base.success(data=public)


@router.post(
    "/{job_id}/run",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("job:run")),
        DependsRBAC,
    ],
)
async def run_job(job_id: str = Path(..., title="The job id declared in code")):
    """Run one job now; the outcome is in ``sys_job_log`` either way."""
    _registered(job_id)
    status = await scheduler_service.execute(job_id, manual=True)
    return response_base.success(data={"status": status})


@log_router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("job_log:list")),
        DependsRBAC,
    ],
    response_model=ResponseModel[list[JobLogPublic]],
)
async def list_job_logs(
    job_id: str | None = Query(None, title="Filter by job"),
    limit: int = Query(50, ge=1, le=200),
):
    """The most recent runs, newest first."""
    async with SessionLocal() as session:
        statement = select(JobLog).order_by(JobLog.started_at.desc()).limit(limit)
        if job_id:
            statement = statement.where(JobLog.job_id == job_id)
        rows = (await session.scalars(statement)).all()
        return response_base.success(
            data=[JobLogPublic.model_validate(row) for row in rows]
        )
