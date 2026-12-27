"""Resolve module DTOs, services and exportable columns (P5-5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.common.service.base import ServiceBase
from app.exception import errors
from app.modules.schema.api import get_crud_options_index, get_module_ui_schema


@dataclass(frozen=True)
class ModuleInfo:
    module: str
    entity: type
    service: ServiceBase
    create_model: type[BaseModel] | None
    update_model: type[BaseModel] | None


def module_info(module: str) -> ModuleInfo:
    """Resolve one CRUD feature or raise 404."""
    options = get_crud_options_index().get(module)
    if options is None:
        raise errors.NotFoundError(msg=f"Unknown module {module!r}")
    dependency = getattr(options, "service", None)
    # ``CrudOptions`` has no service; the controller holds it.
    from better_crud import get_crud_routes

    for _router, controller, route_options in get_crud_routes():
        if route_options.feature != module:
            continue
        dependency = getattr(controller, "service", None)
        service_cls = getattr(dependency, "dependency", None)
        if service_cls is None:
            continue
        service = service_cls()
        return ModuleInfo(
            module=module,
            entity=service.entity,
            service=service,
            create_model=getattr(options.dto, "create", None),
            update_model=getattr(options.dto, "update", None),
        )
    raise errors.NotFoundError(msg=f"Unknown module {module!r}")


def export_columns(
    module: str, requested: list[str] | None = None
) -> list[dict[str, Any]]:
    """List-schema columns the caller may export, in display order."""
    schema = get_module_ui_schema(module, "list")
    fields = [
        field
        for field in schema["fields"]
        if field.get("type")
        and field.get("exportable", True)
        # Sensitive fields never leave through an export file.
        and not field.get("sensitive")
        and not field.get("readOnly")
    ]
    if requested:
        allowed = {field["name"] for field in fields}
        unknown = set(requested) - allowed
        if unknown:
            raise errors.BadRequestError(
                msg=f"Unknown export columns: {sorted(unknown)}"
            )
        fields = [field for field in fields if field["name"] in requested]
    return fields


def display_field(module: str, entity: type) -> str | None:
    """Declared ``__display_field__`` or the module's first text field."""
    declared = getattr(entity, "__display_field__", None)
    if declared:
        return declared
    try:
        schema = get_module_ui_schema(module, "list")
    except Exception:
        return None
    for field in schema["fields"]:
        if field.get("type") == "text":
            return field["name"]
    return None


def display_value(row: Any, field: dict[str, Any]) -> Any:
    """Cell value: foreign keys resolve to the related display field."""
    name = field["name"]
    if field.get("reference"):
        related = getattr(row, name, None)
        if related is not None:
            display = getattr(type(related), "__display_field__", None)
            if display:
                return getattr(related, display, None)
            return getattr(related, "id", None)
        return getattr(row, field.get("searchKey") or f"{name}_id", None)
    return getattr(row, name, None)


__all__ = ["ModuleInfo", "display_value", "export_columns", "module_info"]
