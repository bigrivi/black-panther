"""Dialect compilation for custom_data filter/sort expressions (no DB)."""

from types import SimpleNamespace

from sqlalchemy.dialects import mysql, postgresql

from app.modules.custom_field.query import CustomFieldRef
from app.modules.toy.models import Toy


def _ref(
    field_type: str,
    key: str = "score",
    *,
    mariadb: bool,
    dialect_name: str | None = None,
) -> CustomFieldRef:
    return CustomFieldRef(
        Toy,
        SimpleNamespace(key=key, type=field_type),
        on_mariadb=mariadb,
        dialect_name=dialect_name,
    )


def test_postgres_number_and_array_expressions_compile():
    number = _ref("number", mariadb=False)
    sql = str(number.build("$gt", "5").compile(dialect=postgresql.dialect()))
    assert "custom_data" in sql
    assert "->>" in sql

    tags = _ref("multiSelect", key="tags", mariadb=False, dialect_name="postgresql")
    sql = str(tags.build("$in", "a").compile(dialect=postgresql.dialect()))
    assert "@>" in sql


def test_mariadb_text_uses_json_value_lowercased():
    ref = _ref("text", key="title_text", mariadb=True)
    sql = str(ref.build("$contL", "Alp").compile(dialect=mysql.dialect()))
    assert "json_value" in sql.lower()
    assert "lower" in sql.lower()
