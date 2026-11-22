"""Database-level global search over searchable columns (P5-9)."""

from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy import or_

from app.config.settings import settings
from app.database.core import SessionLocal
from app.modules.import_export.columns import module_info
from app.modules.schema.api import get_crud_options_index, get_module_ui_schema

MODULE_TIMEOUT = 1.5
PER_MODULE_LIMIT = 5


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _searchable_fields(module: str) -> list[dict]:
    try:
        schema = get_module_ui_schema(module, "list")
    except Exception:
        return []
    return [field for field in schema["fields"] if field.get("searchable")]


async def _searchable_custom_keys(entity: type, user: Any) -> set[str]:
    """Custom field keys on ``entity`` the user may read and the admin marked searchable."""
    entity_id = getattr(entity, "__custom_fields_entity__", None)
    if not entity_id:
        return set()
    from app.modules.custom_field.registry import custom_field_registry
    from app.modules.custom_field.visibility import visible_keys

    marked = {
        definition.key
        for definition in await custom_field_registry.get_defs(entity_id)
        if definition.searchable
    }
    if not marked:
        return set()
    return marked & await visible_keys(entity_id, user, "read")


async def _searchable(module: str, user: Any) -> bool:
    """A module participates when it has built-in *or* custom searchable fields."""
    if _searchable_fields(module):
        return True
    try:
        entity = module_info(module).entity
    except Exception:
        return False
    return bool(await _searchable_custom_keys(entity, user))


async def _search_module(module: str, q: str, user: Any) -> list[dict[str, Any]]:
    fields = _searchable_fields(module)
    info = module_info(module)
    conditions = [
        getattr(info.entity, field["name"]).ilike(f"%{_escape(q)}%", escape="\\")
        for field in fields
        if hasattr(info.entity, field["name"])
    ]
    column = getattr(info.entity, "custom_data", None)
    keys = (
        await _searchable_custom_keys(info.entity, user)
        if column is not None
        else set()
    )
    if not conditions and not keys:
        return []
    async with SessionLocal() as session:
        for key in keys:
            expression = column[key].as_string()
            conditions.append(expression.ilike(f"%{_escape(q)}%", escape="\\"))
        query = info.service.build_query(
            include_deleted=False, criterions=[or_(*conditions)]
        )
        order = getattr(info.entity, "updated_at", None)
        if order is not None:
            query = query.order_by(order.desc())
        rows = list(await session.scalars(query.limit(PER_MODULE_LIMIT)))
    display = getattr(info.entity, "__display_field__", None)
    link_template = getattr(info.entity, "__search_link__", f"/{module}/edit/{{id}}")
    results = []
    for row in rows:
        title = (
            getattr(row, display, None)
            if display
            else getattr(row, fields[0]["name"] if fields else "id", None)
        )
        subtitle = [
            str(getattr(row, field["name"], ""))
            for field in fields[1:3]
            if getattr(row, field["name"], None)
        ]
        results.append(
            {
                "module": module,
                "id": getattr(row, "id", None),
                "title": str(title or ""),
                "subtitle": subtitle,
                "link": link_template.format(
                    module=module, id=getattr(row, "id", None)
                ),
            }
        )
    return results


async def search(q: str, user: Any, limit: int = 5) -> dict[str, Any]:
    """Search every permitted module with searchable fields.

    Returns:
        ``{items, partial}``; ``partial`` is true when a module timed out.
    """
    permissions = set(getattr(user, "permissions", None) or [])
    modules = [
        module
        for module in get_crud_options_index()
        if f"{module}:list" in permissions and await _searchable(module, user)
    ][: settings.SEARCH_MAX_MODULES]

    async def guarded(module: str):
        try:
            return await asyncio.wait_for(
                _search_module(module, q, user), MODULE_TIMEOUT
            )
        except Exception:
            return None

    results = await asyncio.gather(*(guarded(module) for module in modules))
    items = [item for group in results if group for item in group][:limit]
    partial = any(group is None for group in results)
    return {"items": items, "partial": partial}
