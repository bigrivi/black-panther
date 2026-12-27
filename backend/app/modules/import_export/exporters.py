"""Stream rows into an export buffer with formula-injection protection (P5-5)."""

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


def _safe_row(values: Iterable[Any]) -> list[Any]:
    return [sanitize_cell(value) for value in values]


class CsvExporter:
    """CSV written batch by batch; UTF-8 BOM so Excel shows non-ASCII text."""

    def __init__(self, headers: list[str]) -> None:
        self._buffer = io.StringIO()
        self._writer = csv.writer(self._buffer)
        self._writer.writerow(_safe_row(headers))

    def add(self, rows: Iterable[list[Any]]) -> None:
        """Append one batch; rows are not retained."""
        for row in rows:
            self._writer.writerow(_safe_row(row))

    def finish(self) -> bytes:
        """Return the encoded file."""
        return self._buffer.getvalue().encode("utf-8-sig")


class XlsxExporter:
    """Write-only workbook: openpyxl disk-backs rows instead of keeping them."""

    def __init__(self, headers: list[str]) -> None:
        self._workbook = Workbook(write_only=True)
        self._sheet = self._workbook.create_sheet("data")
        self._sheet.append(_safe_row(headers))

    def add(self, rows: Iterable[list[Any]]) -> None:
        """Append one batch; rows are not retained."""
        for row in rows:
            self._sheet.append(_safe_row(row))

    def finish(self) -> bytes:
        """Return the encoded file."""
        buffer = io.BytesIO()
        self._workbook.save(buffer)
        return buffer.getvalue()


__all__ = ["CsvExporter", "XlsxExporter", "sanitize_cell"]
