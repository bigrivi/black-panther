"""CF-0 spike: can custom_data be filtered, sorted and null-ordered?

Not part of the suite: every test is skipped unless ``CF_SPIKE_DATABASE_URL``
points at a disposable database. Run it per database:

    CF_SPIKE_DATABASE_URL='mysql+aiomysql://bp_test:.../blackpanther_test' \
        .venv/bin/python -m pytest tests/spike_custom_fields -q -s

The module owns its table in a separate ``MetaData``, so it never touches the
application schema or the model-contract snapshots.
"""

from __future__ import annotations

import os
from typing import Any

import pytest
from sqlalchemy import JSON, MetaData, String, func, literal_column
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.common.service.base import ServiceBase

URL = os.environ.get("CF_SPIKE_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not URL, reason="set CF_SPIKE_DATABASE_URL to run the CF-0 spike"
)


class SpikeBase(DeclarativeBase):
    metadata = MetaData()


class SpikeRow(SpikeBase):
    __tablename__ = "cf_spike_row"
    id: Mapped[int] = mapped_column(primary_key=True)
    text_plain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    custom_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)


ROWS = [
    {
        "id": 1,
        "text_plain": "Alpha",
        "custom_data": {
            "t": "Alpha",
            "n": 10,
            "f": 1.5,
            "b": True,
            "d": "2026-01-02",
            "dt": "2026-01-02T03:04:05Z",
        },
    },
    {
        "id": 2,
        "text_plain": "alphabet",
        "custom_data": {
            "t": "alphabet",
            "n": 20,
            "f": 2.5,
            "b": False,
            "d": "2026-01-03",
            "dt": "2026-01-03T03:04:05Z",
        },
    },
    {
        "id": 3,
        "text_plain": "50%_off",
        "custom_data": {"t": "50%_off", "n": 30, "f": 3.5},
    },
    {"id": 4, "text_plain": "50Xoff", "custom_data": {"t": "50Xoff", "n": 40}},
    {"id": 5, "text_plain": "中文😀", "custom_data": {"t": "中文😀"}},
    {"id": 6, "text_plain": None, "custom_data": None},
    {"id": 7, "text_plain": "beta", "custom_data": {"t": None, "other": 1}},
]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class JsonField:
    """Stand-in for CF-5's ``CustomFieldRef``: one column expression per type."""

    def __init__(self, entity: Any, key: str, kind: str, lower_text: bool):
        column = entity.custom_data
        # Text rendering of the value. MariaDB needs JSON_VALUE: JSON_UNQUOTE
        # returns utf8mb3 and turns 4-byte characters into "?".
        text_expr = (
            func.json_value(column, literal_column(f"'$.{key}'"))
            if lower_text
            else column[key].as_string()
        )
        if kind in {"text", "date", "datetime"}:
            expr = func.lower(text_expr) if lower_text else text_expr
            self.caster = (lambda value: value.lower()) if lower_text else None
        elif kind == "number":
            expr = column[key].as_float()
            self.caster = float
        else:
            expr = text_expr
            self.caster = lambda value: value.strip().lower() in {"1", "true"}
        self.expr = expr
        self.text_expr = text_expr
        self.kind = kind
        self.lower_text = lower_text

    def convert(self, value: str) -> Any:
        return self.caster(value) if self.caster else value

    def build(self, operator: str, value: str):
        # $isnull must not use as_boolean() on MariaDB: its CASE falls through
        # to false for a missing key. The text rendering returns SQL NULL.
        if operator == "$isnull":
            return self.text_expr.is_(None)
        if operator == "$notnull":
            return self.text_expr.isnot(None)
        if operator in {"$in", "$notin"}:
            clause = self.expr.in_([self.convert(part) for part in value.split(",")])
            return ~clause if operator == "$notin" else clause
        if operator in {"$between", "$notbetween"}:
            low, high = (self.convert(part) for part in value.split(","))
            clause = self.expr.between(low, high)
            return ~clause if operator == "$notbetween" else clause
        if operator in {"$cont", "$contL", "$excl", "$exclL"}:
            pattern = f"%{_escape_like(value)}%"
            expr = self.expr
            if self.lower_text or operator.endswith("L"):
                if not self.lower_text:
                    expr = func.lower(expr)
                pattern = pattern.lower()
            clause = expr.like(pattern, escape="\\")
            return ~clause if operator.startswith("$excl") else clause
        if operator in {"$starts", "$startsL"}:
            expr, pattern = self.expr, f"{_escape_like(value)}%"
            if self.lower_text or operator.endswith("L"):
                if not self.lower_text:
                    expr = func.lower(expr)
                pattern = pattern.lower()
            return expr.like(pattern, escape="\\")
        if self.kind == "switch":
            # Compare the JSON rendering so a missing key stays unknown.
            # MariaDB JSON_VALUE renders booleans as 1/0; other dialects
            # render true/false.
            truthy = self.convert(value)
            rendered = (
                ("1" if truthy else "0")
                if self.lower_text
                else ("true" if truthy else "false")
            )
            if operator == "$eq":
                return self.text_expr == rendered
            return self.text_expr != rendered
        converted = self.convert(value)
        return {
            "$eq": self.expr == converted,
            "$ne": self.expr != converted,
            "$gt": self.expr > converted,
            "$gte": self.expr >= converted,
            "$lt": self.expr < converted,
            "$lte": self.expr <= converted,
        }[operator]


class SpikeService(ServiceBase):
    """The three CF-5 override points, in miniature."""

    def __init__(self, entity: Any, *, lower_text_on_mariadb: bool):
        super().__init__(entity)
        self.lower_text_on_mariadb = lower_text_on_mariadb

    def _ref(self, field: str) -> JsonField | None:
        if not field.startswith("custom_data."):
            return None
        key = field.removeprefix("custom_data.")
        kind = {
            "t": "text",
            "n": "number",
            "f": "number",
            "b": "switch",
            "d": "date",
            "dt": "datetime",
            "other": "number",
        }[key]
        return JsonField(self.entity, key, kind, self.lower_text_on_mariadb)

    def get_model_field(self, field, joins=None):
        ref = self._ref(field)
        return ref if ref is not None else super().get_model_field(field, joins)

    def build_query_expression(self, field, operator, value):
        if isinstance(field, JsonField):
            return field.build(operator, value)
        return super().build_query_expression(field, operator, value)

    def prepare_order(self, query, sorts, joins=None):
        if not any(sort["field"].startswith("custom_data.") for sort in sorts or []):
            return super().prepare_order(query, sorts, joins)
        order_bys = []
        for sort in sorts or []:
            ref = self._ref(sort["field"])
            if ref is None:
                column = super().get_model_field(sort["field"])
                order_bys.append(
                    column.asc() if sort["sort"] == "ASC" else column.desc()
                )
                continue
            # expr.is_(None) first keeps NULLs last on every dialect.
            order_bys.append(ref.expr.is_(None))
            order_bys.append(
                ref.expr.asc() if sort["sort"] == "ASC" else ref.expr.desc()
            )
        return query.order_by(*order_bys)


@pytest.fixture(scope="module")
async def db():
    engine = create_async_engine(URL)
    async with engine.begin() as conn:
        await conn.run_sync(SpikeBase.metadata.drop_all)
        await conn.run_sync(SpikeBase.metadata.create_all)
    async with AsyncSession(engine) as session:
        session.add_all([SpikeRow(**row) for row in ROWS])
        await session.commit()
    is_mariadb = bool(getattr(engine.dialect, "is_mariadb", False))
    yield engine, is_mariadb
    async with engine.begin() as conn:
        await conn.run_sync(SpikeBase.metadata.drop_all)
    await engine.dispose()


async def run_ids(db, search=None, sorts=None) -> list[int]:
    engine, is_mariadb = db
    service = SpikeService(SpikeRow, lower_text_on_mariadb=is_mariadb)
    stmt = service.build_query(search=search, sorts=sorts, soft_delete=False)
    async with AsyncSession(engine) as session:
        return [row[0].id for row in await session.execute(stmt)]


def field(name: str) -> str:
    return f"custom_data.{name}"


async def test_text_operators(db):
    _, case_insensitive = db

    assert await run_ids(db, {field("t"): {"$eq": "Alpha"}}) == [1]
    assert await run_ids(db, {field("t"): {"$eq": "alpha"}}) == (
        [1] if case_insensitive else []
    )
    assert await run_ids(db, {field("t"): {"$ne": "Alpha"}}) == [2, 3, 4, 5]
    assert await run_ids(db, {field("t"): {"$cont": "lph"}}) == [1, 2]
    assert await run_ids(db, {field("t"): {"$cont": "LPH"}}) == (
        [1, 2] if case_insensitive else []
    )
    assert await run_ids(db, {field("t"): {"$starts": "Al"}}) == (
        [1, 2] if case_insensitive else [1]
    )
    assert await run_ids(db, {field("t"): {"$in": "Alpha,beta"}}) == [1]
    assert await run_ids(db, {field("t"): {"$eq": "中文😀"}}) == [5]


async def test_frontend_operators_are_case_insensitive(db):
    # The list UI maps "contains"/"startsWith" to $contL/$startsL.
    assert await run_ids(db, {field("t"): {"$contL": "LPH"}}) == [1, 2]
    assert await run_ids(db, {field("t"): {"$startsL": "AL"}}) == [1, 2]


async def test_cont_escapes_wildcards(db):
    assert await run_ids(db, {field("t"): {"$cont": "50%_"}}) == [3]
    assert await run_ids(db, {field("t"): {"$cont": "50_"}}) == []
    # A quote is data, not SQL.
    assert await run_ids(db, {field("t"): {"$cont": "' OR 1=1 --"}}) == []


async def test_numbers(db):
    assert await run_ids(db, {field("n"): {"$gt": "15"}}) == [2, 3, 4]
    assert await run_ids(db, {field("n"): {"$gte": "20"}}) == [2, 3, 4]
    assert await run_ids(db, {field("n"): {"$lt": "20"}}) == [1]
    assert await run_ids(db, {field("n"): {"$between": "15,35"}}) == [2, 3]
    assert await run_ids(db, {field("n"): {"$in": "10,30"}}) == [1, 3]
    assert await run_ids(db, {field("f"): {"$gt": "2"}}) == [2, 3]


async def test_switch_and_dates(db):
    assert await run_ids(db, {field("b"): {"$eq": "true"}}) == [1]
    assert await run_ids(db, {field("b"): {"$eq": "false"}}) == [2]
    assert await run_ids(db, {field("b"): {"$isnull": "1"}}) == [3, 4, 5, 6, 7]
    assert await run_ids(db, {field("d"): {"$gt": "2026-01-02"}}) == [2]
    assert await run_ids(db, {field("dt"): {"$gte": "2026-01-02T00:00:00Z"}}) == [1, 2]


async def test_isnull_covers_missing_and_json_null(db):
    # 6 = NULL column, 7 = explicit JSON null.
    assert await run_ids(db, {field("t"): {"$isnull": "1"}}) == [6, 7]
    assert await run_ids(db, {field("t"): {"$notnull": "1"}}) == [1, 2, 3, 4, 5]
    assert await run_ids(db, {field("other"): {"$isnull": "1"}}) == [1, 2, 3, 4, 5, 6]


async def test_null_order_is_identical_across_dialects(db):
    asc = await run_ids(db, sorts=[{"field": field("n"), "sort": "ASC"}])
    desc = await run_ids(db, sorts=[{"field": field("n"), "sort": "DESC"}])

    assert asc == [1, 2, 3, 4, 5, 6, 7]
    assert desc == [4, 3, 2, 1, 5, 6, 7]
