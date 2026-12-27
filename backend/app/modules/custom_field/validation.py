"""Whole-payload validation for ``custom_data`` (CF-2/CF-3).

``validate_values`` applies defaults, checks every supplied key against the
entity's definitions, normalizes the values and enforces the payload size. Raw
single-value rules live in ``schema.py``.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from sqlmodel import select

from app.common.model.custom_fields import custom_field_entities
from app.config.settings import settings
from app.database.core import SessionLocal

from .models import STATUS_ACTIVE, CustomFieldDef
from .registry import custom_field_registry
from .schema import (
    ARCHIVED,
    FORBIDDEN,
    INVALID_TYPE,
    REQUIRED,
    TOO_LARGE,
    UNKNOWN_KEY,
    CustomFieldError,
    CustomFieldValidationError,
    FieldLike,
    validate_value,
)
from .visibility import visible_keys

Mode = Literal["create", "update"]


def _field_like(definition: CustomFieldDef) -> FieldLike:
    return FieldLike(
        key=definition.key,
        type=definition.type,
        config=definition.config or {},
        options=definition.options,
    )


def _reference_model(reference: str):
    """SQLModel class for a reference target entity, when resolvable."""
    entities = custom_field_entities()
    if reference in entities:
        return entities[reference]
    from app.modules.import_export.columns import module_info

    try:
        return module_info(reference).entity
    except Exception:  # noqa: BLE001 - unknown module surfaces as validation error below
        return None


async def _check_reference_exists(
    definition: CustomFieldDef, value: Any, errors: list[CustomFieldError]
) -> None:
    """Verify referenced row(s) exist in the target entity."""
    reference = (definition.config or {}).get("reference")
    if not reference:
        return
    model = _reference_model(reference)
    if model is None:
        errors.append(
            CustomFieldError(
                INVALID_TYPE,
                definition.key,
                f"unknown reference target {reference!r}",
            )
        )
        return
    ids = value if isinstance(value, list) else [value]
    if not ids:
        return
    async with SessionLocal() as session:
        found = set(
            (
                await session.scalars(
                    select(model.id).where(model.id.in_(ids))
                )
            ).all()
        )
    if len(found) != len(set(ids)):
        errors.append(
            CustomFieldError(
                INVALID_TYPE,
                definition.key,
                "referenced record not found",
            )
        )


async def has_custom_data(entity: str, key: str) -> bool:
    """Whether any row of ``entity`` stores a non-null value for ``key``."""
    model = custom_field_entities().get(entity)
    if model is None:
        return False
    column = model.__table__.c.custom_data
    async with SessionLocal() as session:
        statement = select(column[key]).where(column[key].is_not(None)).limit(1)
        return (await session.scalar(statement)) is not None


async def validate_values(
    entity: str,
    data: dict[str, Any] | None,
    *,
    mode: Mode,
    user: object | None,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and normalize a whole ``custom_data`` object.

    Args:
        entity: Entity id declared by ``__custom_fields_entity__``.
        data: The payload to validate; ``None`` means "no keys supplied".
        mode: ``create`` enforces required fields and applies defaults;
            ``update`` shallow merges onto ``existing``.
        user: Current user; its roles gate ``write_roles``.
        existing: The row's stored ``custom_data`` for updates.

    Returns:
        The complete dictionary to persist. Updates always return a new dict.

    Raises:
        CustomFieldValidationError: Collected field errors, mapped to 422.
    """
    if data is not None and not isinstance(data, dict):
        raise CustomFieldValidationError(
            [CustomFieldError(INVALID_TYPE, None, "custom_data must be an object")]
        )

    defs = await custom_field_registry.get_defs(entity)
    every_def = await custom_field_registry.get_defs(entity, include_archived=True)
    archived = {
        definition.key for definition in every_def if definition.status != STATUS_ACTIVE
    }
    by_key = {definition.key: definition for definition in defs}
    allowed = await visible_keys(entity, user, "write")
    payload = data or {}
    existing = existing or {}

    errors: list[CustomFieldError] = []
    result: dict[str, Any] = dict(existing) if mode == "update" else {}

    if mode == "create":
        for definition in defs:
            if definition.key in payload or definition.default_value is None:
                continue
            try:
                result[definition.key] = validate_value(
                    _field_like(definition), definition.default_value
                )
            except CustomFieldError as error:
                errors.append(error)
                continue
            if definition.type in ("reference", "referenceArray"):
                await _check_reference_exists(
                    definition, result[definition.key], errors
                )

    for key, value in payload.items():
        if key in archived:
            errors.append(CustomFieldError(ARCHIVED, key, f"field {key!r} is archived"))
            continue
        definition = by_key.get(key)
        if definition is None:
            errors.append(CustomFieldError(UNKNOWN_KEY, key, f"unknown field {key!r}"))
            continue
        if key not in allowed:
            errors.append(
                CustomFieldError(FORBIDDEN, key, f"no write access to {key!r}")
            )
            continue
        if value is None:
            if mode == "update":
                if definition.required:
                    errors.append(
                        CustomFieldError(REQUIRED, key, f"field {key!r} is required")
                    )
                else:
                    result.pop(key, None)
            continue
        try:
            result[key] = validate_value(
                _field_like(definition), value, existing=existing.get(key)
            )
        except CustomFieldError as error:
            errors.append(error)
            continue
        if definition.type in ("reference", "referenceArray"):
            await _check_reference_exists(definition, result[key], errors)

    if not errors and mode == "create":
        for definition in defs:
            if definition.required and definition.key not in result:
                errors.append(
                    CustomFieldError(
                        REQUIRED,
                        definition.key,
                        f"field {definition.key!r} is required",
                    )
                )

    if not errors:
        size = len(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
        )
        if size > settings.CUSTOM_DATA_MAX_BYTES:
            errors.append(
                CustomFieldError(
                    TOO_LARGE,
                    None,
                    f"custom_data exceeds {settings.CUSTOM_DATA_MAX_BYTES} bytes",
                )
            )

    if errors:
        raise CustomFieldValidationError(errors)
    return result
