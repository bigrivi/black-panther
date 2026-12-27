"""P4-5: distributed lock, persisted settings and the job admin API."""

import asyncio
from uuid import uuid4

import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def extra_jobs():
    """Restore the shared service's registry after a test added a fake job."""
    from app.extensions.scheduler import scheduler_service

    jobs = list(scheduler_service.registered_jobs)
    state = dict(scheduler_service._state)
    try:
        yield scheduler_service
    finally:
        scheduler_service.registered_jobs = jobs
        scheduler_service._state = state


async def _make_admin(client, make_user, login, actions):
    await make_user("job-admin", "password-123", actions)
    response, headers = await login("job-admin", "password-123")
    assert response.status_code == 200, response.text
    return headers


async def test_two_instances_run_the_same_slot_once(client, extra_jobs):
    """Two schedulers firing one slot execute the function once."""
    from app.extensions.scheduler import AsyncIOSchedulerService

    calls: list[str] = []
    slot = uuid4().hex
    first, second = AsyncIOSchedulerService(), AsyncIOSchedulerService()
    for service in (first, second):

        @service.scheduled_job("cron", job_id="lock_test_job", hour="4", minute="0")
        async def job() -> None:
            calls.append("run")

        await service.sync_jobs()
        # The listener fills this from APScheduler before the runner starts; a
        # fixed slot is what two processes see for the same fire.
        service._slots["lock_test_job"] = slot

    results = await asyncio.gather(
        first.execute("lock_test_job"), second.execute("lock_test_job")
    )

    assert sorted(results) == ["skipped", "success"]
    assert calls == ["run"]


async def test_disabled_job_stops_being_scheduled(client, make_user, login):
    from app.extensions.scheduler import scheduler_service

    headers = await _make_admin(client, make_user, login, ["job:list", "job:update"])

    off = await client.put(
        "/api/job/clear_un_used_attachment", headers=headers, json={"enabled": False}
    )
    assert off.status_code == 200, off.text
    assert off.json()["data"]["enabled"] is False
    assert scheduler_service.scheduler.get_job("clear_un_used_attachment") is None

    on = await client.put(
        "/api/job/clear_un_used_attachment", headers=headers, json={"enabled": True}
    )
    assert on.status_code == 200, on.text
    assert scheduler_service.scheduler.get_job("clear_un_used_attachment") is not None


async def test_run_now_writes_a_log(client, make_user, login):
    headers = await _make_admin(client, make_user, login, ["job:run", "job_log:list"])

    ran = await client.post("/api/job/purge_expired_logs/run", headers=headers)

    assert ran.status_code == 200, ran.text
    assert ran.json()["data"]["status"] == "success"
    logs = await client.get(
        "/api/job_log", headers=headers, params={"job_id": "purge_expired_logs"}
    )
    assert logs.status_code == 200, logs.text
    rows = logs.json()["data"]
    assert len(rows) == 1
    assert rows[0]["status"] == "success"
    assert rows[0]["ended_at"]
    assert rows[0]["trace_id"]


async def test_failed_job_is_recorded_and_does_not_raise(
    client, make_user, login, extra_jobs
):
    from app.extensions.scheduler import scheduler_service

    @scheduler_service.scheduled_job(
        "cron", job_id="exploding_job", hour="4", minute="0"
    )
    async def explode() -> None:
        raise RuntimeError("boom")

    await scheduler_service.sync_jobs()
    headers = await _make_admin(client, make_user, login, ["job_log:list"])

    status = await scheduler_service.execute("exploding_job", manual=True)

    assert status == "failure"
    logs = await client.get(
        "/api/job_log", headers=headers, params={"job_id": "exploding_job"}
    )
    rows = logs.json()["data"]
    assert rows[0]["status"] == "failure"
    assert "boom" in rows[0]["error"]


async def test_invalid_crontab_is_rejected(client, make_user, login):
    headers = await _make_admin(client, make_user, login, ["job:update"])

    response = await client.put(
        "/api/job/purge_expired_logs",
        headers=headers,
        json={"crontab": "every midnight"},
    )

    assert response.status_code == 422, response.text


async def test_admin_edit_survives_a_restart(client, make_user, login):
    from app.extensions.scheduler import scheduler_service

    headers = await _make_admin(client, make_user, login, ["job:list", "job:update"])

    saved = await client.put(
        "/api/job/purge_expired_logs",
        headers=headers,
        json={"crontab": "30 4 * * *", "enabled": False},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["crontab"] == "30 4 * * *"

    # A restart re-runs the decorator sync; it must not overwrite the edit.
    await scheduler_service.sync_jobs()

    assert scheduler_service.state("purge_expired_logs") == {
        "enabled": False,
        "trigger_args": {
            "minute": "30",
            "hour": "4",
            "day": "*",
            "month": "*",
            "day_of_week": "*",
        },
    }
    listing = await client.get("/api/job", headers=headers)
    jobs = {item["job_id"]: item for item in listing.json()["data"]}
    assert jobs["purge_expired_logs"]["crontab"] == "30 4 * * *"
    assert jobs["purge_expired_logs"]["enabled"] is False


async def test_only_registered_jobs_are_manageable(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.job.models import Job

    async with SessionLocal() as session:
        session.add(
            Job(
                job_id="ghost",
                trigger_type="cron",
                trigger_args='{"minute": "0", "hour": "0"}',
                enabled=True,
            )
        )
        await session.commit()
    headers = await _make_admin(
        client, make_user, login, ["job:list", "job:update", "job:run"]
    )

    listing = await client.get("/api/job", headers=headers)
    assert "ghost" not in {item["job_id"] for item in listing.json()["data"]}

    for response in (
        await client.put("/api/job/ghost", headers=headers, json={"enabled": False}),
        await client.post("/api/job/ghost/run", headers=headers),
    ):
        assert response.status_code == 404, response.text


async def test_job_endpoints_need_their_permission(client, make_user, login):
    await make_user("job-outsider", "password-123", ["toy:list"])
    _, headers = await login("job-outsider", "password-123")

    assert (await client.get("/api/job", headers=headers)).status_code == 403
    assert (await client.get("/api/job_log", headers=headers)).status_code == 403
    assert (
        await client.put(
            "/api/job/purge_expired_logs", headers=headers, json={"enabled": False}
        )
    ).status_code == 403
    assert (
        await client.post("/api/job/purge_expired_logs/run", headers=headers)
    ).status_code == 403


def test_job_public_previews_next_run():
    """Cron jobs render a next fire time; interval jobs do not."""
    import json
    from datetime import datetime, timedelta

    from app.modules.job.models import Job, JobPublic

    cron = Job(
        id=1,
        job_id="daily",
        trigger_type="cron",
        trigger_args=json.dumps({"hour": "3", "minute": "30"}),
        enabled=True,
    )
    public = JobPublic.from_row(cron)
    assert public.crontab == "30 3 * * *"
    assert public.next_run_at is not None
    naive = public.next_run_at.replace(tzinfo=None)
    assert naive > datetime.now() - timedelta(minutes=1)
    assert naive.hour == 3 and naive.minute == 30

    interval = Job(
        id=2,
        job_id="tick",
        trigger_type="interval",
        trigger_args=json.dumps({"seconds": 30}),
        enabled=True,
    )
    assert JobPublic.from_row(interval).next_run_at is None
