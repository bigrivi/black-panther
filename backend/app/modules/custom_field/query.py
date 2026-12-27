"""SQL expressions for filtering/sorting on ``custom_data.<key>`` (CF-5).

The list endpoints receive field names such as ``custom_data.score``. A
definition's ``type`` decides how the JSON value is compared: numbers as
floats, dates/datetimes as ISO text (lexicographic order is chronological),
switches via their JSON text rendering, and list types via contains-any
checks. Only definitions the caller may filter/sort (see ``visibility``) ever
reach this module; ``ServiceBase`` enforces that gate.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import cast, false, func, literal_column
from sqlalchemy.dialects.postgresql import JSONB

from app.database.core import engine
from app.config.settings import settings

TEXT_TYPES = frozenset(
    {"text", "textarea", "richtext", "select", "color", "time", "date", "datetime"}
)
NUMBER_TYPES = frozenset({"number", "slider", "rate", "reference", "upload"})
ARRAY_TYPES = frozenset({"multiSelect", "referenceArray", "cascader", "daterange"})

_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _on_mariadb() -> bool:
    """MariaDB needs ``JSON_VALUE`` (its ``JSON_UNQUOTE`` is utf8mb3)."""
    if getattr(engine.dialect, "is_mariadb", False):
        return True
    return "mariadb" in str(settings.DATABASE_URL).lower()


def _as_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return ",".join(_as_text(item) for item in value)
    return str(value)


class CustomFieldRef:
    """One ``custom_data.<key>`` JSON path bound to its definition type."""

    def __init__(
        self,
        entity: Any,
        definition: Any,
        *,
        on_mariadb: bool | None = None,
        dialect_name: str | None = None,
    ):
        self.key = definition.key
        if not _KEY_RE.match(self.key):
            raise ValueError(f"invalid custom field key {self.key!r}")
        self.type = definition.type
        self.mariadb = _on_mariadb() if on_mariadb is None else on_mariadb
        self.dialect_name = dialect_name or engine.dialect.name
        column = entity.custom_data
        self._column = column
        self._element = column[self.key]
        # Text rendering of the value; SQL NULL for a missing key or JSON null
        # on every dialect, which is what makes $isnull/$notnull portable.
        if self.mariadb:
            self.text_expr = func.json_value(column, literal_column(f"'$.{self.key}'"))
        else:
            self.text_expr = self._element.as_string()
        if self.type in NUMBER_TYPES:
            self.kind = "number"
            self.expr = self._element.as_float()
        elif self.type == "switch":
            self.kind = "switch"
            self.expr = self.text_expr
        elif self.type in ARRAY_TYPES:
            self.kind = "array"
            self.expr = self.text_expr
        else:
            self.kind = "text"
            # MariaDB comparisons are case-insensitive via collation already;
            # lowering here keeps $cont/$eq behaviour dialect-identical.
            self.expr = func.lower(self.text_expr) if self.mariadb else self.text_expr

    # -- value conversion -------------------------------------------------
    def _convert(self, value: Any) -> Any:
        text = _as_text(value)
        if self.kind == "number":
            return float(text)
        if self.kind == "text":
            return text.lower() if self.mariadb else text
        return text

    def _convert_switch(self, value: Any) -> str:
        truthy = _as_text(value).strip().lower() in {"1", "true", "yes"}
        if self.mariadb:
            return "1" if truthy else "0"
        return "true" if truthy else "false"

    def _convert_element(self, value: Any) -> Any:
        if self.type in ("referenceArray", "cascader"):
            return int(float(_as_text(value)))
        return _as_text(value)

    def _contains(self, value: Any) -> Any:
        """Expression that is true when the JSON array holds ``value``."""
        element = self._convert_element(value)
        if self.dialect_name == "postgresql":
            return self._element.op("@>")(cast(json.dumps([element]), JSONB))
        if isinstance(element, str):
            probe = func.json_quote(element)
        else:
            probe = element
        path = literal_column(f"'$.{self.key}'")
        return func.json_contains(self._column, probe, path) == 1

    def _contains_any(self, parts: list[Any]) -> Any:
        from sqlalchemy import or_

        return or_(*(self._contains(part) for part in parts))

    # -- operator dispatch --------------------------------------------------
    def build(self, operator: str, value: Any):
        """Build the SQLAlchemy clause for one BetterCRUD operator."""
        try:
            return self._build(operator, value)
        except (TypeError, ValueError):
            # An unparsable filter matches nothing instead of erroring out.
            return false()

    def _build(self, operator: str, value: Any):
        if operator == "$isnull":
            return self.text_expr.is_(None)
        if operator == "$notnull":
            return self.text_expr.isnot(None)
        if operator in ("$in", "$notin"):
            parts = (
                list(value)
                if isinstance(value, (list, tuple))
                else _as_text(value).split(",")
            )
            parts = [part for part in parts if _as_text(part) != ""]
            if not parts:
                return false()
            if self.kind == "array":
                clause = self._contains_any(parts)
                return ~clause if operator == "$notin" else clause
            if self.kind == "switch":
                rendered = [self._convert_switch(part) for part in parts]
                return (
                    self.text_expr.notin_(rendered)
                    if operator == "$notin"
                    else self.text_expr.in_(rendered)
                )
            converted = [self._convert(part) for part in parts]
            return (
                self.expr.notin_(converted)
                if operator == "$notin"
                else self.expr.in_(converted)
            )
        if operator in ("$between", "$notbetween"):
            if self.kind == "array" or self.kind == "switch":
                return false()
            low, high = (_as_text(value).split(",", 1) + ["", ""])[:2]
            clause = self.expr.between(self._convert(low), self._convert(high))
            return ~clause if operator == "$notbetween" else clause
        if operator in (
            "$cont",
            "$contL",
            "$excl",
            "$exclL",
            "$starts",
            "$startsL",
            "$ends",
            "$endsL",
            "$notstarts",
            "$notends",
        ):
            if self.kind != "text":
                return false()
            return self._like(operator, _as_text(value))
        if operator in ("$eq", "$ne", "$eqL", "$neL"):
            negate = operator.startswith("$ne")
            if self.kind == "switch":
                clause = self.text_expr == self._convert_switch(value)
                return (
                    self.text_expr != self._convert_switch(value) if negate else clause
                )
            if self.kind == "array":
                clause = self._contains(value)
                return ~clause if negate else clause
            converted = self._convert(value)
            expr = self.expr
            if operator.endswith("L") and self.kind == "text" and not self.mariadb:
                expr = func.lower(expr)
                converted = str(converted).lower()
            return expr != converted if negate else expr == converted
        if operator in ("$gt", "$gte", "$lt", "$lte"):
            if self.kind == "array" or self.kind == "switch":
                return false()
            converted = self._convert(value)
            return {
                "$gt": self.expr > converted,
                "$gte": self.expr >= converted,
                "$lt": self.expr < converted,
                "$lte": self.expr <= converted,
            }[operator]
        if operator == "$length" and self.kind == "text":
            return func.length(self.text_expr) == int(float(_as_text(value)))
        return false()

    def _like(self, operator: str, value: str):
        insensitive = operator.endswith("L") or self.mariadb
        expr = func.lower(self.expr) if insensitive and not self.mariadb else self.expr
        pattern = _escape_like(value.lower() if insensitive else value)
        if operator.startswith("$cont"):
            clause = expr.like(f"%{pattern}%", escape="\\")
        elif operator.startswith("$excl"):
            clause = expr.notlike(f"%{pattern}%", escape="\\")
            return clause
        elif operator.startswith("$starts"):
            clause = expr.like(f"{pattern}%", escape="\\")
        elif operator.startswith("$notstarts"):
            return expr.notlike(f"{pattern}%", escape="\\")
        elif operator.startswith("$ends"):
            clause = expr.like(f"%{pattern}", escape="\\")
        else:  # $notends
            return expr.notlike(f"%{pattern}", escape="\\")
        return clause

    # -- equality fallback for scalar search values ------------------------
    def __eq__(self, other: Any):
        return self.build("$eq", other)

    def __ne__(self, other: Any):
        return self.build("$ne", other)

    __hash__ = object.__hash__

    def asc(self):
        return self.expr.asc()

    def desc(self):
        return self.expr.desc()
