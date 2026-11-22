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
from app.exception import errors

from .columns import module_info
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


def _headers(module: str) -> list[tuple[str, str]]:
    """``(label, field name)`` pairs for the create form."""
    from app.modules.schema.api import get_module_ui_schema

    schema = get_module_ui_schema(module, "create")
    return [
        (field["label"], field["name"])
        for field in schema["fields"]
        if field.get("type")
        and not field.get("readOnly")
        and field.get("exportable", True)
    ]


def template_bytes(module: str, fmt: str) -> bytes:
    """A template with visible labels and a hidden key/type sheet."""
    headers = _headers(module)
    if fmt == "csv":
        return ("\ufeff" + ",".join(label for label, _ in headers) + "\n").encode()
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "data"
    sheet.append([label for label, _ in headers])
    hidden = workbook.create_sheet("fields")
    hidden.sheet_state = "hidden"
    hidden.append(["key", "label"])
    for label, name in headers:
        hidden.append([name, label])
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


def validate(module: str, rows: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    """Validate rows against the create DTO; returns (valid, errors)."""
    if len(rows) > settings.IMPORT_MAX_ROWS:
        raise errors.BadRequestError(
            msg=f"at most {settings.IMPORT_MAX_ROWS} rows can be imported"
        )
    info = module_info(module)
    if info.create_model is None:
        raise errors.BadRequestError(msg="module has no create schema")
    valid: list[dict] = []
    problems: list[dict] = []
    for index, row in enumerate(rows, start=2):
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


__all__ = ["parse", "template_bytes", "validate"]
