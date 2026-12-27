"""Derive the permissions the code declares and insert the missing DB rows.

``resource`` / ``action`` rows are what RBAC checks at runtime, but they used to
be maintained by hand, so a new CRUD module was unreachable for everyone until
someone inserted rows manually. This module collects the permissions actually
registered by the application and upserts them.

The upsert is add-only: existing rows are never renamed, revived or deleted, so
an administrator's edits and soft deletions survive a restart.
"""

from dataclasses import dataclass, field

from better_crud import BetterCrudGlobalConfig, get_crud_routes
from better_crud.depends import CrudAction
from better_crud.enums import RoutesEnum
from fastapi.routing import iter_route_contexts
from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.common.security.permissions import declared_custom_permissions
from app.database.core import SessionLocal
from app.extensions import logger
from app.modules.resource.action.models import Action
from app.modules.resource.models import Resource


@dataclass
class SyncReport:
    """Rows created by one ``sync_permissions`` run."""

    created_resources: list[str] = field(default_factory=list)
    created_actions: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        """Whether anything was inserted."""
        return bool(self.created_resources or self.created_actions)

    def describe(self) -> str:
        """One-line summary for logs."""
        return f"resources+{self.created_resources} actions+{self.created_actions}"


def _walk_dependencies(dependant, seen: set[int]):
    """Yield every callable in a route's dependency tree, once each."""
    stack = [dependant]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if current.call is not None:
            yield current.call
        stack.extend(current.dependencies)


def _action_name(crud_action: CrudAction) -> str | None:
    """Resolve the permission action of one CRUD route."""
    if crud_action.action:
        return crud_action.action
    member = getattr(RoutesEnum, crud_action.router_name, None)
    if member is None:
        return None
    return BetterCrudGlobalConfig.action_map.get(member)


def collect_declared_permissions() -> dict[str, set[str]]:
    """Return ``{feature: {action}}`` for every enabled route plus custom ones.

    Reading the registered routes (instead of ``routes.only``/``exclude``)
    reflects what the router really serves, including per-route ``action``
    overrides such as ``enum:create-item``.

    ``iter_route_contexts`` flattens nested ``include_router`` calls, which
    FastAPI >= 0.137 stores as an ``_IncludedRouter`` instead of cloning the
    child routes into ``router.routes``.

    Returns:
        Feature name mapped to the set of action names it requires.
    """
    from app.modules.activity.permissions import register_activity_permissions
    from app.modules.import_export.permissions import (
        register_import_export_permissions,
    )
    from app.modules.recycle_bin.permissions import register_recycle_permissions

    # Dynamic permissions (recycle bin, import/export) depend on which routers
    # exist; declare them here so every caller sees the same set.
    register_recycle_permissions()
    register_import_export_permissions()
    register_activity_permissions()

    permissions: dict[str, set[str]] = {}
    for router, _controller, options in get_crud_routes():
        if not options.feature:
            continue
        actions = permissions.setdefault(options.feature, set())
        for route in iter_route_contexts(router.routes):
            for call in _walk_dependencies(route.dependant, set()):
                if not isinstance(call, CrudAction) or call.feature != options.feature:
                    continue
                action = _action_name(call)
                if action:
                    actions.add(action)
    for resource_key, action_name in declared_custom_permissions():
        permissions.setdefault(resource_key, set()).add(action_name)
    return permissions


async def sync_permissions(session: AsyncSession) -> SyncReport:
    """Insert missing ``resource`` / ``action`` rows; never modify existing ones.

    Args:
        session: An open async session. The function commits.

    Returns:
        The rows that were created.
    """
    report = SyncReport()
    for feature, action_names in sorted(collect_declared_permissions().items()):
        resource = await session.scalar(select(Resource).where(Resource.key == feature))
        if resource is None:
            resource = Resource(name=feature, key=feature)
            session.add(resource)
            await session.flush()
            report.created_resources.append(feature)
        existing = set(
            await session.scalars(
                select(Action.name).where(Action.resource_id == resource.id)
            )
        )
        for action_name in sorted(action_names - existing):
            session.add(Action(name=action_name, resource_id=resource.id))
            report.created_actions.append(f"{feature}:{action_name}")
    await session.commit()
    return report


async def sync_permissions_on_startup() -> None:
    """Run the sync at startup when enabled; never block the application."""
    from app.config.settings import settings

    if not settings.SYNC_PERMISSIONS_ON_STARTUP:
        return
    try:
        async with SessionLocal() as session:
            report = await sync_permissions(session)
    except Exception:
        # Deliberately broad: a broken sync must not stop the server.
        logger.exception("Permission sync failed; continuing startup")
        return
    if report.changed:
        logger.info(f"Permissions synced: {report.describe()}")
