"""System default dashboard rows (P5-8)."""

from sqlalchemy import select

from .models import Dashboard, DashboardWidget

WIDGETS = (
    (
        "metric",
        "Users",
        "S",
        {"module": "user", "aggregate": {"fn": "count"}},
    ),
    (
        "metric",
        "Roles",
        "S",
        {"module": "role", "aggregate": {"fn": "count"}},
    ),
    (
        "table",
        "Recent changes",
        "L",
        {
            "module": "audit_log",
            "fields": ["created_at", "entity", "action", "actor_name"],
            "limit": 10,
            "sort": "-created_at",
        },
    ),
)


async def seed_default_dashboard(session) -> bool:
    """Create the system default dashboard once.

    Returns:
        True when rows were inserted, so the seed report stays accurate.
    """
    existing = await session.scalar(
        select(Dashboard.id).where(Dashboard.owner_id.is_(None))
    )
    if existing is not None:
        return False
    dashboard = Dashboard(name="Overview", owner_id=None, is_default=True, layout={})
    session.add(dashboard)
    await session.flush()
    for index, (kind, title, size, config) in enumerate(WIDGETS):
        session.add(
            DashboardWidget(
                dashboard_id=dashboard.id,
                type=kind,
                title=title,
                size=size,
                config=config,
                order=index,
            )
        )
    return True


__all__ = ["seed_default_dashboard"]
