"""Spreadsheet parsing/validation for imports (P5-5)."""

from __future__ import annotations

import csv
import io
import zipfile
from typing import Any

from defusedxml import ElementTree  # noqa: F401 - rejects external entities
from openpyxl import load_workbook
from pydantic import ValidationError

from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors

from .columns import display_field, module_info
from .exporters import sanitize_cell

MAX_ZIP_ENTRIES = 200
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024


def _check_xlsx_archive(data: bytes) -> None:
    """Reject huge/deep archives before openpyxl decompresses them."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise errors.BadRequestError(msg="Not a valid xlsx file") from exc
    infos = archive.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise errors.BadRequestError(msg="xlsx contains too many files")
    if sum(info.file_size for info in infos) > MAX_UNCOMPRESSED_BYTES:
        raise errors.BadRequestError(msg="xlsx is too large when uncompressed")


def _create_fields(module: str) -> list[dict[str, Any]]:
    """Create-schema fields the template may fill (labels become headers)."""
    from app.modules.schema.api import get_module_ui_schema

    schema = get_module_ui_schema(module, "create")
    return [
        field
        for field in schema["fields"]
        if field.get("type")
        and not field.get("readOnly")
        and field.get("exportable", True)
    ]


def _headers(module: str) -> list[tuple[str, str]]:
    """``(label, field name)`` pairs for the create form."""
    return [(field["label"], field["name"]) for field in _create_fields(module)]


def _option_values(field: dict[str, Any]) -> list[str]:
    """Values for an xlsx dropdown; empty when Excel's list rules would break."""
    values = [
        str(option.get("value"))
        for option in field.get("options") or []
        if isinstance(option, dict)
    ]
    if not values or any('"' in value or "," in value for value in values):
        return []
    if len(",".join(values)) > 255:
        return []
    return values


def template_bytes(module: str, fmt: str) -> bytes:
    """A template with visible labels and a hidden key/type sheet."""
    fields = _create_fields(module)
    headers = [(field["label"], field["name"]) for field in fields]
    if fmt == "csv":
        return ("\ufeff" + ",".join(label for label, _ in headers) + "\n").encode()
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "data"
    sheet.append([label for label, _ in headers])
    for index, field in enumerate(fields, start=1):
        values = _option_values(field)
        if not values:
            continue
        letter = get_column_letter(index)
        validation = DataValidation(
            type="list",
            formula1=f'"{",".join(values)}"',
            allow_blank=True,
        )
        validation.error = "Choose a value from the list"
        validation.errorTitle = "Invalid value"
        sheet.add_data_validation(validation)
        validation.add(f"{letter}2:{letter}1000")
    hidden = workbook.create_sheet("fields")
    hidden.sheet_state = "hidden"
    hidden.append(["key", "label", "type"])
    for field in fields:
        hidden.append([field["name"], field["label"], field.get("type")])
    info = workbook.create_sheet("readme")
    info.append(["This sheet is ignored; keep the data sheet layout unchanged."])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def parse(data: bytes, filename: str, module: str) -> list[dict[str, Any]]:
    """Parse rows into ``{field: value}`` dictionaries using header labels."""
    lowered = filename.lower()
    if lowered.endswith(".xlsm"):
        raise errors.BadRequestError(msg="macro-enabled workbooks are not accepted")
    labels = {label: name for label, name in _headers(module)}
    if lowered.endswith(".xlsx"):
        _check_xlsx_archive(data)
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        rows = sheet.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            return []
        keys = [labels.get(str(cell).strip()) for cell in header]
        result = []
        for values in rows:
            if not any(value not in (None, "") for value in values):
                continue
            result.append(
                {key: value for key, value in zip(keys, values) if key is not None}
            )
        return result
    if lowered.endswith(".csv"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("gbk", errors="replace")
        reader = csv.reader(io.StringIO(text))
        header = next(reader, None)
        if not header:
            return []
        keys = [labels.get(cell.strip()) for cell in header]
        return [
            {key: value for key, value in zip(keys, row) if key is not None}
            for row in reader
            if any(cell.strip() for cell in row)
        ]
    raise errors.BadRequestError(msg="only .xlsx and .csv are accepted")


async def _lookup_ids(session: Any, module: str, name: str) -> list[int]:
    """Ids of rows whose display field equals ``name`` (at most two)."""
    info = module_info(module)
    display = display_field(module, info.entity)
    if display is None or not hasattr(info.entity, display):
        return []
    column = getattr(info.entity, display)
    query = (
        info.service.build_query(criterions=[column == name], scope=False)
        .with_only_columns(info.entity.id)
        .limit(2)
    )
    return list(await session.scalars(query))


async def resolve_references(
    module: str, rows: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict], set[int]]:
    """Replace display names with ids for single-reference columns.

    Numeric values and ints pass through as ids. A name that matches no row or
    several rows is reported and its row is skipped by :func:`validate`.

    Args:
        module: The CRUD feature being imported.
        rows: Parsed rows; they are updated in place.

    Returns:
        ``(rows, errors, failed)`` where ``failed`` holds the 0-based row
        positions whose reference could not be resolved.
    """
    from app.modules.schema.api import get_module_ui_schema

    fields = [
        field
        for field in get_module_ui_schema(module, "create")["fields"]
        if field.get("reference")
        and field.get("type") in {"reference", "referenceNode"}
    ]
    if not fields:
        return rows, [], set()

    cache: dict[tuple[str, str], list[int]] = {}
    errors: list[dict] = []
    failed: set[int] = set()
    async with SessionLocal() as session:
        for position, row in enumerate(rows):
            for field in fields:
                value = row.get(field["name"])
                if value is None or value == "" or isinstance(value, (int, float)):
                    continue
                text = str(value).strip()
                if not text:
                    continue
                if text.isdigit():
                    row[field["name"]] = int(text)
                    continue
                target = field["reference"]
                key = (target, text)
                if key not in cache:
                    cache[key] = await _lookup_ids(session, target, text)
                matches = cache[key]
                if len(matches) == 1:
                    row[field["name"]] = matches[0]
                    continue
                failed.add(position)
                if not matches:
                    message = f"{field['label']}: no {target} named {text!r}"
                else:
                    message = (
                        f"{field['label']}: several {target} match {text!r}; use the id"
                    )
                errors.append(
                    {
                        "row": position + 2,
                        "column": field["name"],
                        "message": message,
                    }
                )
    return rows, errors, failed


def validate(
    module: str,
    rows: list[dict[str, Any]],
    skip_rows: set[int] | None = None,
) -> tuple[list[dict], list[dict]]:
    """Validate rows against the create DTO; returns (valid, errors).

    Args:
        module: The CRUD feature being imported.
        rows: Parsed rows, with references already resolved.
        skip_rows: 0-based positions that failed reference resolution.
    """
    if len(rows) > settings.IMPORT_MAX_ROWS:
        raise errors.BadRequestError(
            msg=f"at most {settings.IMPORT_MAX_ROWS} rows can be imported"
        )
    info = module_info(module)
    if info.create_model is None:
        raise errors.BadRequestError(msg="module has no create schema")
    skipped = skip_rows or set()
    valid: list[dict] = []
    problems: list[dict] = []
    for position, row in enumerate(rows):
        if position in skipped:
            continue
        index = position + 2
        cleaned = {
            key: sanitize_cell(value) if isinstance(value, str) else value
            for key, value in row.items()
        }
        try:
            model = info.create_model.model_validate(cleaned)
        except ValidationError as exc:
            for error in exc.errors():
                problems.append(
                    {
                        "row": index,
                        "column": ".".join(str(part) for part in error["loc"]),
                        "message": error["msg"],
                    }
                )
            continue
        valid.append(model.model_dump(mode="json"))
    return valid, problems[:50]


__all__ = ["parse", "resolve_references", "template_bytes", "validate"]
