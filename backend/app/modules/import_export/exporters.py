"""Write export bytes with formula-injection protection (P5-5)."""

from __future__ import annotations

import csv
import io
from typing import Any, Iterable

from openpyxl import Workbook

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_cell(value: Any) -> Any:
    """Prefix a leading formula character so spreadsheet apps keep it text."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return f"'{value}"
    return value


def write_csv(headers: list[str], rows: Iterable[list[Any]]) -> bytes:
    """UTF-8 BOM CSV so Excel shows non-ASCII text correctly."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([sanitize_cell(header) for header in headers])
    for row in rows:
        writer.writerow([sanitize_cell(value) for value in row])
    return buffer.getvalue().encode("utf-8-sig")


def write_xlsx(headers: list[str], rows: Iterable[list[Any]]) -> bytes:
    """Write-only workbook: rows are not held by openpyxl after append."""
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("data")
    sheet.append([sanitize_cell(header) for header in headers])
    for row in rows:
        sheet.append([sanitize_cell(value) for value in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


__all__ = ["sanitize_cell", "write_csv", "write_xlsx"]
