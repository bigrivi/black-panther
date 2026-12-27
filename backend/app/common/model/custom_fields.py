"""Runtime custom fields shared by the models that opt in (CF-1).

A model mixes in :class:`CustomFieldsMixin` and declares a stable entity id::

    class Toy(CustomFieldsMixin, ..., table=True):
        __custom_fields_entity__ = "toy"

The mixin adds one nullable JSON column, ``custom_data``. Definitions live in
``app.modules.custom_field``; ``custom_field_entities()`` is the registry the
write and read paths use to map an entity id back to its model.
"""

from typing import Any, ClassVar

from sqlmodel import Field, SQLModel

from app.common.model.types import JSON_TYPE

_ENTITIES: dict[str, type[SQLModel]] = {}


class CustomFieldsMixin(SQLModel):
    """Add ``custom_data`` and register ``__custom_fields_entity__``."""

    __custom_fields_entity__: ClassVar[str | None] = None

    custom_data: dict[str, Any] | None = Field(
        default=None,
        sa_type=JSON_TYPE,
        nullable=True,
    )

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        entity = cls.__dict__.get("__custom_fields_entity__")
        if not entity:
            return
        existing = _ENTITIES.get(entity)
        if existing is not None and existing is not cls:
            raise ValueError(
                f"duplicate __custom_fields_entity__ {entity!r}: "
                f"{existing.__name__} and {cls.__name__}"
            )
        _ENTITIES[entity] = cls


def custom_field_entities() -> dict[str, type[SQLModel]]:
    """Models that opted into custom fields, keyed by entity id."""
    return dict(_ENTITIES)
