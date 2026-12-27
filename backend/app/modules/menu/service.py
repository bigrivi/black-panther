"""Menu tree assembly with permission filtering."""

from typing import Any

from sqlmodel import select

from app.common.service.base import ServiceBase
from app.database.core import SessionLocal
from app.exception import errors

from .models import Menu


class MenuService(ServiceBase[Menu]):
    def __init__(self):
        super().__init__(Menu)

    async def on_before_update(
        self, entity: Menu, model: Any, background_tasks: Any = None
    ):
        """A menu cannot be its own parent."""
        extra = await super().on_before_update(entity, model, background_tasks)
        parent_id = getattr(model, "parent_id", None)
        if parent_id is not None and parent_id == entity.id:
            raise errors.BadRequestError(msg="A menu cannot be its own parent")
        return extra

    async def on_before_delete(self, entities: list[Menu], **kwargs: Any) -> None:
        """Refuse to delete a node that still has children."""
        await super().on_before_delete(entities, **kwargs)
        ids = [entity.id for entity in entities]
        async with SessionLocal() as session:
            children = (
                await session.scalars(
                    select(Menu).where(
                        Menu.parent_id.in_(ids), Menu.expiry_at.is_(None)
                    )
                )
            ).all()
        if children:
            raise errors.BadRequestError(msg="Delete the child menus first")


menu_service = MenuService()


async def get_menu_tree(user: Any) -> list[dict[str, Any]]:
    """Visible menu tree for ``user``, pruned to permitted branches.

    A node is kept when it is visible and either it needs no permission or
    the user holds ``{resource_key}:list`` (superusers hold everything).
    Permissionless parents survive only while a child survives.
    """
    permissions = set(getattr(user, "permissions", None) or [])
    is_superuser = bool(getattr(user, "is_superuser", False))

    async with SessionLocal() as session:
        rows = (
            await session.scalars(
                select(Menu)
                .where(Menu.expiry_at.is_(None), Menu.visible.is_(True))
                .order_by(Menu.sort, Menu.id)
            )
        ).all()

    def permitted(row: Menu) -> bool:
        if is_superuser or not row.resource_key:
            return True
        return f"{row.resource_key}:list" in permissions

    kept = {row.id: permitted(row) for row in rows}
    children: dict[int | None, list[Menu]] = {}
    for row in rows:
        children.setdefault(row.parent_id, []).append(row)

    def build(parent_id: int | None) -> list[dict[str, Any]]:
        nodes = []
        for row in children.get(parent_id, []):
            kids = build(row.id)
            if not kept[row.id]:
                continue
            if not row.path and not kids:
                continue
            nodes.append(
                {
                    "id": row.id,
                    "name": row.name,
                    "label_key": row.label_key,
                    "icon": row.icon,
                    "path": row.path,
                    "sort": row.sort,
                    "resource_key": row.resource_key,
                    "children": kids,
                }
            )
        return nodes

    return build(None)
