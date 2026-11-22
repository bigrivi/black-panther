"""Saved dashboards: ownership, defaults and widgets (P5-8)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select

from app.database.core import SessionLocal
from app.exception import errors

from .config import validate_config
from .models import Dashboard, DashboardWidget


def _widget_payload(widget: DashboardWidget) -> dict[str, Any]:
    return {
        "id": widget.id,
        "type": widget.type,
        "title": widget.title,
        "config": widget.config,
        "order": widget.order,
        "size": widget.size,
    }


async def list_dashboards(user: Any) -> list[dict[str, Any]]:
    async with SessionLocal() as session:
        rows = list(
            await session.scalars(
                select(Dashboard).where(
                    (Dashboard.owner_id == user.id)
                    | (Dashboard.owner_id.is_(None) & Dashboard.is_default.is_(True))
                )
            )
        )
        widgets = list(
            await session.scalars(
                select(DashboardWidget).where(
                    DashboardWidget.dashboard_id.in_([row.id for row in rows])
                )
            )
        )
    grouped: dict[int, list[dict]] = {}
    for widget in widgets:
        grouped.setdefault(widget.dashboard_id, []).append(_widget_payload(widget))
    return [
        {
            "id": row.id,
            "name": row.name,
            "owner_id": row.owner_id,
            "is_default": row.is_default,
            "layout": row.layout,
            "widgets": grouped.get(row.id, []),
        }
        for row in rows
    ]


async def save_dashboard(
    user: Any, payload: dict[str, Any], dashboard_id: int | None = None
) -> int:
    widgets = payload.get("widgets") or []
    if not isinstance(widgets, list):
        raise errors.BadRequestError(msg="widgets must be a list")
    for widget in widgets:
        if not isinstance(widget, dict):
            raise errors.BadRequestError(msg="each widget must be an object")
        config = widget.get("config")
        if not isinstance(config, dict) or not config.get("module"):
            raise errors.BadRequestError(msg="widget config.module is required")
        if widget.get("size", "M") not in {"S", "M", "L"}:
            raise errors.BadRequestError(msg="widget size must be S, M or L")
        validate_config(config["module"], config, user)
    async with SessionLocal() as session:
        if dashboard_id is None:
            dashboard = Dashboard(
                name=payload.get("name", "My dashboard"),
                owner_id=user.id,
                is_default=bool(payload.get("is_default", False)),
                layout=payload.get("layout") or {},
            )
            session.add(dashboard)
            await session.flush()
        else:
            dashboard = await session.get(Dashboard, dashboard_id)
            if dashboard is None:
                raise errors.NotFoundError(msg="Dashboard not found")
            if dashboard.owner_id != user.id and "dashboard:manage_default" not in (
                getattr(user, "permissions", None) or []
            ):
                raise errors.NotFoundError(msg="Dashboard not found")
            dashboard.name = payload.get("name", dashboard.name)
            dashboard.is_default = bool(payload.get("is_default", dashboard.is_default))
            dashboard.layout = payload.get("layout", dashboard.layout)
            await session.execute(
                delete(DashboardWidget).where(
                    DashboardWidget.dashboard_id == dashboard.id
                )
            )
        if payload.get("is_default"):
            from sqlalchemy import update

            await session.execute(
                update(Dashboard)
                .where(Dashboard.owner_id == user.id, Dashboard.id != dashboard.id)
                .values(is_default=False)
            )
        for index, widget in enumerate(widgets):
            session.add(
                DashboardWidget(
                    dashboard_id=dashboard.id,
                    type=widget.get("type", "metric"),
                    title=widget.get("title", ""),
                    config=widget["config"],
                    order=index,
                    size=widget.get("size", "M"),
                )
            )
        await session.commit()
        return dashboard.id


async def delete_dashboard(user: Any, dashboard_id: int) -> None:
    async with SessionLocal() as session:
        dashboard = await session.get(Dashboard, dashboard_id)
        if dashboard is None or dashboard.owner_id != user.id:
            raise errors.NotFoundError(msg="Dashboard not found")
        await session.execute(
            delete(DashboardWidget).where(DashboardWidget.dashboard_id == dashboard_id)
        )
        await session.delete(dashboard)
        await session.commit()


__all__ = ["delete_dashboard", "list_dashboards", "save_dashboard"]
