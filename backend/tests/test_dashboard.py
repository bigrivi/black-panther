"""P5-8: declarative widget config and execution."""

import pytest
from sqlalchemy import delete, select, update

from app.database.core import SessionLocal
from app.modules.dashboard.service import widget_data
from app.modules.parameter.models import Parameter

pytestmark = pytest.mark.integration


async def _seed():
    async with SessionLocal() as session:
        await session.execute(delete(Parameter))
        for name, value in (("alpha", "10"), ("beta", "20"), ("gone", "30")):
            session.add(Parameter(name=name, key=name, value=value))
        await session.commit()
        await session.execute(
            update(Parameter)
            .where(Parameter.key == "gone")
            .values(expiry_at=__import__("app.utils.datetime", fromlist=["now"]).now())
        )
        await session.commit()


class _User:
    def __init__(self, permissions):
        self.id = 1
        self.permissions = permissions


async def test_count_and_group_by(_database):
    await _seed()
    user = _User(["parameter:list"])
    count = await widget_data(
        "parameter", {"module": "parameter", "aggregate": {"fn": "count"}}, user
    )
    assert count["data"][0]["value"] == 2

    grouped = await widget_data(
        "parameter",
        {
            "module": "parameter",
            "aggregate": {"fn": "count"},
            "group_by": {"field": "key"},
        },
        user,
    )
    assert {row["label"] for row in grouped["data"]} == {"alpha", "beta"}


async def test_forbidden_and_invalid_configs(_database):
    forbidden = await widget_data("parameter", {"module": "parameter"}, _User([]))
    assert forbidden["status"] == "forbidden"

    user = _User(["parameter:list"])
    for config in (
        {"module": "parameter", "filter": [{"field": "nope", "op": "eq", "value": 1}]},
        {"module": "parameter", "filter": [{"field": "key", "op": "drop", "value": 1}]},
        {"module": "parameter", "aggregate": {"fn": "sum", "field": "name"}},
    ):
        with pytest.raises(Exception):
            await widget_data("parameter", config, user)


async def test_group_limit_reports_truncation(_database):
    await _seed()
    result = await widget_data(
        "parameter",
        {
            "module": "parameter",
            "group_by": {"field": "key"},
            "limit": 1,
            "aggregate": {"fn": "count"},
        },
        _User(["parameter:list"]),
    )
    assert result["truncated"] is True
    assert len(result["data"]) == 1


async def test_saved_dashboards_are_owner_scoped(client, make_user, login):
    await make_user(
        "dash-owner", "dash-owner-pass", ["dashboard:create", "dashboard:list"]
    )
    _, headers = await login("dash-owner", "dash-owner-pass")
    created = await client.post(
        "/api/dashboards",
        headers=headers,
        json={
            "name": "Mine",
            "is_default": True,
            "widgets": [
                {
                    "type": "metric",
                    "title": "Params",
                    "size": "S",
                    "config": {
                        "module": "parameter",
                        "aggregate": {"fn": "count"},
                    },
                }
            ],
        },
    )
    assert created.status_code == 200, created.text
    dashboard_id = created.json()["data"]["id"]

    invalid = await client.post(
        "/api/dashboards", headers=headers, json={"widgets": [{"config": {}}]}
    )
    assert invalid.status_code == 400, invalid.text

    listed = await client.get("/api/dashboards", headers=headers)
    assert [row["id"] for row in listed.json()["data"]] == [dashboard_id]

    await make_user(
        "dash-other", "dash-other-pass", ["dashboard:list", "dashboard:edit"]
    )
    _, other = await login("dash-other", "dash-other-pass")
    hidden = await client.get("/api/dashboards", headers=other)
    assert hidden.json()["data"] == []
    denied = await client.put(
        f"/api/dashboards/{dashboard_id}", headers=other, json={"name": "stolen"}
    )
    assert denied.status_code == 404, denied.text


async def test_time_series_is_capped_at_366_buckets(_database):
    from datetime import datetime, timedelta
    from uuid import uuid4

    from app.exception import errors
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    name = f"dash-bucket-{uuid4().hex[:8]}"
    async with SessionLocal() as session:
        position = Position(name=name, code=name)
        session.add(position)
        await session.flush()
        position_id = position.id
        session.add_all(
            [
                Toy(
                    text1=f"bucket-{index}",
                    text2=name,
                    position_id=position.id,
                    created_at=datetime(2024, 1, 1) + timedelta(days=index),
                )
                for index in range(400)
            ]
        )
        await session.commit()

    try:
        with pytest.raises(errors.BadRequestError) as rejected:
            await widget_data(
                "toy",
                {
                    "module": "toy",
                    "aggregate": {"fn": "count"},
                    "group_by": {"field": "created_at", "bucket": "day"},
                },
                _User(["toy:list"]),
            )
        assert "366" in rejected.value.msg
    finally:
        async with SessionLocal() as session:
            await session.execute(delete(Toy).where(Toy.text2 == name))
            await session.execute(delete(Position).where(Position.id == position_id))
            await session.commit()


async def test_default_dashboard_seed_is_idempotent(_database):
    from app.modules.dashboard.models import Dashboard, DashboardWidget
    from app.modules.dashboard.seed import seed_default_dashboard

    async with SessionLocal() as session:
        await session.execute(delete(DashboardWidget))
        await session.execute(delete(Dashboard))
        await session.commit()

    for _ in range(2):
        async with SessionLocal() as session:
            await seed_default_dashboard(session)
            await session.commit()

    async with SessionLocal() as session:
        dashboards = list(await session.scalars(select(Dashboard.id)))
        widgets = list(await session.scalars(select(DashboardWidget.id)))
    assert len(dashboards) == 1
    assert len(widgets) == 3

    async with SessionLocal() as session:
        await session.execute(delete(DashboardWidget))
        await session.execute(delete(Dashboard))
        await session.commit()
