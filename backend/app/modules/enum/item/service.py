from typing import Any

from sqlmodel import select

from app.common.service.base import ServiceBase
from app.middleware.fastapi_sqlalchemy import db

from .models import EnumItem


def _enum_id_from_request() -> int | None:
    """The enum id is a path param on the item routes (not on the DTO)."""
    from app.middleware.request_context import get_request

    request = get_request()
    if request is None:
        return None
    raw = (request.path_params or {}).get("enum_id")
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


class EnumItemService(ServiceBase[EnumItem]):
    def __init__(self):
        super().__init__(EnumItem)

    async def _clear_other_defaults(
        self, enum_id: int | None, *, exclude_id: int | None = None
    ) -> None:
        """Keep at most one default item per enum."""
        if enum_id is None:
            return
        statement = select(EnumItem).where(
            EnumItem.enum_id == enum_id,
            EnumItem.is_default.is_(True),  # noqa: E712 - SQL expression
        )
        if exclude_id is not None:
            statement = statement.where(EnumItem.id != exclude_id)
        for row in (await db.session.scalars(statement)).all():
            row.is_default = False

    async def on_before_create(
        self, model: Any, background_tasks: Any = None
    ) -> dict[str, Any] | None:
        """Clear sibling defaults when the new item is the default."""
        extra = await super().on_before_create(model, background_tasks)
        if getattr(model, "is_default", False):
            await self._clear_other_defaults(_enum_id_from_request())
        return extra

    async def on_before_update(
        self, entity: EnumItem, model: Any, background_tasks: Any = None
    ) -> dict[str, Any] | None:
        """Clear sibling defaults when this item becomes the default."""
        extra = await super().on_before_update(entity, model, background_tasks)
        if getattr(model, "is_default", False):
            enum_id = _enum_id_from_request()
            if enum_id is None:
                enum_id = entity.__dict__.get("enum_id")
            await self._clear_other_defaults(
                enum_id, exclude_id=entity.__dict__.get("id")
            )
        return extra


enum_item_service = EnumItemService()
