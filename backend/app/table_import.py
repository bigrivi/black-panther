"""Generate a module from an existing table (P4-11).

``python -m app.cli import-table <table> [--module <name>] [--dry-run]``

Reflection is read-only: this generator never issues DDL against the imported
table. It writes ``app/modules/<module>/`` in the shape ``app.scaffold`` uses,
plus a ``module.py`` manifest (P4-10).

Limits, reported instead of guessed: a table needs a single-column primary key,
and a foreign key becomes a reference only when its target already has a module
with a ``<Target>Public`` model. A table without the ``BaseMixin`` columns gets
a plain model and hard deletes.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sqlalchemy as sa

from app.module_spec import MODULES_DIR, module_names
from app.scaffold import _render_router, _render_service, pascal_case

#: Columns ``BaseMixin`` supplies; a table carrying all of them reuses it.
BASE_MIXIN_COLUMNS = frozenset(
    {"id", "valid_state", "created_at", "updated_at", "expiry_at"}
)

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class RawColumn:
    """One column as SQLAlchemy reflects it."""

    name: str
    type: sa.types.TypeEngine[Any]
    nullable: bool
    comment: str | None
    #: Server default as SQL text (``inspect`` spelling), when one exists.
    default: str | None = None


@dataclass(frozen=True)
class RawTable:
    """What ``inspect_table`` reads from the database."""

    table: str
    columns: tuple[RawColumn, ...]
    primary_key: tuple[str, ...]
    #: ``(local column, target table, target column)``, single-column only.
    foreign_keys: tuple[tuple[str, str, str], ...]


@dataclass(frozen=True)
class ColumnSpec:
    """One generated model field."""

    name: str
    python_type: str
    value_type: str
    nullable: bool
    title: str
    reference: str | None = None
    options: tuple[str, ...] = ()
    #: Python default expression translated from the server default, if any.
    default: str | None = None


@dataclass(frozen=True)
class TableSpec:
    """Everything the renderers need about one imported table."""

    table: str
    module: str
    columns: tuple[ColumnSpec, ...]
    primary_key: str
    primary_key_type: str
    use_base_mixin: bool
    depends_on: tuple[str, ...]
    warnings: tuple[str, ...]


def inspect_table(connection: sa.Connection, table: str) -> RawTable:
    """Reflect ``table`` through a sync connection (``run_sync`` in async code).

    Args:
        connection: A sync ``Connection``; on the async engine pass this
            function to ``connection.run_sync``.
        table: The table name to reflect.

    Returns:
        The columns, primary key and single-column foreign keys.

    Raises:
        ValueError: When the table does not exist.
    """
    inspector = sa.inspect(connection)
    if not inspector.has_table(table):
        raise ValueError(f"table {table!r} does not exist")
    columns = tuple(
        RawColumn(
            name=column["name"],
            type=column["type"],
            nullable=bool(column["nullable"]),
            comment=column.get("comment") or None,
            default=column.get("default") or None,
        )
        for column in inspector.get_columns(table)
    )
    primary_key = tuple(
        inspector.get_pk_constraint(table).get("constrained_columns") or ()
    )
    foreign_keys = tuple(
        (
            foreign_key["constrained_columns"][0],
            foreign_key["referred_table"],
            foreign_key["referred_columns"][0],
        )
        for foreign_key in inspector.get_foreign_keys(table)
        if len(foreign_key["constrained_columns"]) == 1
        and len(foreign_key["referred_columns"]) == 1
    )
    return RawTable(
        table=table,
        columns=columns,
        primary_key=primary_key,
        foreign_keys=foreign_keys,
    )


def _map_type(
    column_type: sa.types.TypeEngine[Any],
) -> tuple[str, str, tuple[str, ...], str | None]:
    """Map a column type to ``(python annotation, ValueType, options, warning)``."""
    if isinstance(column_type, sa.Enum):
        return "str", "select", tuple(column_type.enums), None
    if isinstance(column_type, sa.Boolean):
        return "bool", "switch", (), None
    if isinstance(column_type, sa.Integer):
        return "int", "number", (), None
    if isinstance(column_type, (sa.Numeric, sa.Float)):
        return "float", "number", (), None
    if isinstance(column_type, sa.DateTime):
        return "datetime", "datetime", (), None
    if isinstance(column_type, sa.Date):
        return "date", "date", (), None
    if isinstance(column_type, sa.Text):
        return "str", "textarea", (), None
    if isinstance(column_type, sa.String):
        return "str", "text", (), None
    return "str", "text", (), f"type {column_type!r} has no mapping; used text"


def _python_default(default: str, python_type: str) -> tuple[str | None, str | None]:
    """Translate a reflected server default into a Python expression.

    Only literals are translated. A function such as ``CURRENT_TIMESTAMP`` is
    left to the database, which means the generated create form still asks for
    the value; the caller reports that as a warning.

    Args:
        default: The default exactly as ``inspect`` spells it.
        python_type: Annotation chosen by :func:`_map_type`.

    Returns:
        ``(expression or None, warning or None)``.
    """
    text = default.strip()
    if "::" in text:
        text = text.split("::", 1)[0].strip()
    if text.upper() == "NULL":
        return "None", None
    if text.startswith("'") and text.endswith("'"):
        text = text[1:-1].replace("''", "'")
        if python_type == "str":
            return _literal(text), None
    if python_type == "bool":
        if text.lower() in {"1", "true"}:
            return "True", None
        if text.lower() in {"0", "false"}:
            return "False", None
    elif python_type in {"int", "float"}:
        try:
            number = float(text) if python_type == "float" else int(text)
        except ValueError:
            pass
        else:
            return repr(number), None
    elif python_type == "str":
        return _literal(text), None
    return None, f"default {default!r} is left to the database"


def _related_models(target: str, available: set[str]) -> tuple[str, str] | None:
    """Return ``(Model, ModelPublic)`` for a module that can be referenced."""
    if target not in available:
        return None
    path = MODULES_DIR / target / "models.py"
    stem = pascal_case(target)
    if not path.is_file() or f"class {stem}Public" not in path.read_text(
        encoding="utf-8"
    ):
        return None
    return stem, f"{stem}Public"


def build_table_spec(
    raw: RawTable,
    module: str,
    available: set[str] | None = None,
) -> TableSpec:
    """Turn reflected metadata into the specs the renderers consume.

    Args:
        raw: Output of :func:`inspect_table`.
        module: Module (and CRUD feature) name to generate.
        available: Modules that may be referenced; defaults to every module
            directory with a ``models.py``.

    Returns:
        The table spec, including warnings for anything downgraded.

    Raises:
        ValueError: On a missing or composite primary key.
    """
    if not raw.primary_key:
        raise ValueError(f"table {raw.table!r} has no primary key; cannot import")
    if len(raw.primary_key) != 1:
        raise ValueError(
            f"table {raw.table!r} has a composite primary key "
            f"{raw.primary_key!r}; only single-column keys are supported"
        )
    if available is None:
        available = {
            name
            for name in module_names()
            if (MODULES_DIR / name / "models.py").is_file()
        }

    names = {column.name for column in raw.columns}
    primary_key = raw.primary_key[0]
    use_base_mixin = BASE_MIXIN_COLUMNS <= names and primary_key == "id"
    foreign_keys = {
        column: (table, target) for column, table, target in raw.foreign_keys
    }

    warnings: list[str] = []
    columns: list[ColumnSpec] = []
    depends_on: set[str] = set()
    used_references: set[str] = set()
    for column in raw.columns:
        if column.name == primary_key:
            continue
        if use_base_mixin and column.name in BASE_MIXIN_COLUMNS:
            continue
        python_type, value_type, options, warning = _map_type(column.type)
        if warning:
            warnings.append(f"{column.name}: {warning}")
        default = None
        if column.default is not None:
            default, default_warning = _python_default(column.default, python_type)
            if default_warning:
                warnings.append(f"{column.name}: {default_warning}")
        reference = None
        if column.name in foreign_keys:
            target, target_column = foreign_keys[column.name]
            related = (
                _related_models(target, available)
                if target_column == "id" and target not in used_references
                else None
            )
            if related is None:
                warnings.append(
                    f"{column.name}: no module with a {pascal_case(target)}Public "
                    f"for {target!r}; kept as a number"
                )
            else:
                reference = target
                used_references.add(target)
                depends_on.add(target)
        columns.append(
            ColumnSpec(
                name=column.name,
                python_type=python_type,
                value_type=value_type,
                nullable=column.nullable,
                title=column.comment or column.name,
                reference=reference,
                options=options,
                default=default,
            )
        )
    if primary_key != "id":
        warnings.append(
            f"primary key {primary_key!r} is not named 'id'; the Refine pages "
            "expect an 'id' field"
        )
    primary_key_type = next(
        (
            _map_type(column.type)[0]
            for column in raw.columns
            if column.name == primary_key
        ),
        "int",
    )
    return TableSpec(
        table=raw.table,
        module=module,
        columns=tuple(columns),
        primary_key=primary_key,
        primary_key_type=primary_key_type,
        use_base_mixin=use_base_mixin,
        depends_on=tuple(sorted(depends_on)),
        warnings=tuple(warnings),
    )


def _literal(value: str) -> str:
    """Render a Python string literal that is also valid JSON."""
    return json.dumps(value, ensure_ascii=False)


def _tuple_literal(values: tuple[str, ...]) -> str:
    """Render a tuple of strings, keeping the one-element comma."""
    rendered = ", ".join(_literal(value) for value in values)
    return f"({rendered},)" if len(values) == 1 else f"({rendered})"


def _call(target: str, args: list[tuple[str, str]]) -> str:
    """Render ``target(k=v, ...)``, wrapped when the line is too long."""
    inline = f"{target}({', '.join(f'{key}={value}' for key, value in args)})"
    if len(inline) + 4 <= 88:
        return f"    {inline}"
    body = "\n".join(f"        {key}={value}," for key, value in args)
    return f"    {target}(\n{body}\n    )"


def _render_column(column: ColumnSpec, primary_key: bool = False) -> str:
    """Render one field of the base model or the primary key of the table."""
    annotation = f"{column.name}: {column.python_type}"
    args: list[tuple[str, str]] = []
    if not primary_key and (column.nullable or column.default is not None):
        if column.nullable:
            annotation += " | None"
        args.append(("default", column.default or "None"))
    if primary_key:
        args.append(("primary_key", "True"))
    elif column.reference:
        args.extend(
            [
                ("foreign_key", f'"{column.reference}.id"'),
                ("value_type", "ValueType.reference"),
                ("reference", f'"{column.reference}"'),
                ("hide_in_list", "True"),
            ]
        )
    else:
        args.append(("value_type", f"ValueType.{column.value_type}"))
    if column.options:
        rendered = ", ".join(
            f'{{"label": {_literal(value)}, "value": {_literal(value)}}}'
            for value in column.options
        )
        args.append(
            ("schema_extra", f'{{"json_schema_extra": {{"options": [{rendered}]}}}}')
        )
    args.append(("title", _literal(column.title)))
    return _call(f"{annotation} = Field", args)


def _render_models(spec: TableSpec) -> str:
    """Render ``models.py`` for one imported table."""
    stem = pascal_case(spec.module)
    references = sorted(
        {column.reference for column in spec.columns if column.reference}
    )
    annotations = {column.python_type for column in spec.columns}

    lines: list[str] = []
    stdlib = [name for name in ("date", "datetime") if name in annotations]
    if stdlib:
        lines.append(f"from datetime import {', '.join(stdlib)}")
        lines.append("")
    sqlmodel = ["Relationship", "SQLModel"] if references else ["SQLModel"]
    lines.append(f"from sqlmodel import {', '.join(sqlmodel)}")
    lines.append("")
    if spec.use_base_mixin:
        lines.append("from app.common.model import BaseMixin")
    lines.append("from app.common.model.field import Field")
    lines.append("from app.common.model.helper import partial_model")
    lines.append("from app.common.value_types import ValueType")
    for reference in references:
        related = pascal_case(reference)
        lines.append(
            f"from app.modules.{reference}.models import {related}, {related}Public"
        )
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}Base(SQLModel):")
    if spec.columns:
        lines.extend(_render_column(column) for column in spec.columns)
    else:
        lines.append("    pass")
    lines.append("")
    lines.append("")
    bases = f"{stem}Base, BaseMixin" if spec.use_base_mixin else f"{stem}Base"
    lines.append(f"class {stem}({bases}, table=True):")
    lines.append(f'    __tablename__ = "{spec.table}"')
    if not spec.use_base_mixin:
        primary_key_type = spec.primary_key_type
        lines.extend(
            _render_column(
                ColumnSpec(
                    name=spec.primary_key,
                    python_type=primary_key_type,
                    value_type="number",
                    nullable=False,
                    title=spec.primary_key,
                ),
                primary_key=True,
            ).splitlines()
        )
    for reference in references:
        related = pascal_case(reference)
        lines.append(
            f"    {reference}: {related} | None = Relationship("
            'sa_relationship_kwargs={"lazy": "noload"})'
        )
    if not references and spec.use_base_mixin:
        lines.append("    pass")
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}Public({stem}Base):")
    lines.append(f"    {spec.primary_key}: {spec.primary_key_type} | None")
    reference_columns = {
        column.reference: column.name for column in spec.columns if column.reference
    }
    for reference in references:
        search_key = reference_columns[reference]
        lines.extend(
            _call(
                f"{reference}: {pascal_case(reference)}Public | None = Field",
                [
                    ("title", _literal(reference)),
                    ("value_type", "ValueType.reference"),
                    ("reference", f'"{reference}"'),
                    ("search_key", f'"{search_key}"'),
                ],
            ).splitlines()
        )
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}Create({stem}Base):")
    lines.append("    pass")
    lines.append("")
    lines.append("")
    lines.append("@partial_model")
    lines.append(f"class {stem}Update({stem}Base):")
    lines.append("    pass")
    return "\n".join(lines) + "\n"


def _render_api(spec: TableSpec) -> str:
    """Render ``api.py`` with the joins and soft-delete setting it needs."""
    stem = pascal_case(spec.module)
    references = sorted(
        {column.reference for column in spec.columns if column.reference}
    )
    lines = [
        "from better_crud import crud",
        "from fastapi import APIRouter, Depends",
        "",
        f"from .models import {stem}Create, {stem}Public, {stem}Update",
        f"from .service import {stem}Service",
        "",
        "router = APIRouter()",
        "",
        "",
        "@crud(",
        "    router,",
        f'    feature="{spec.module}",',
        f'    dto={{"create": {stem}Create, "update": {stem}Update}},',
        f'    serialize={{"base": {stem}Public}},',
    ]
    query: list[str] = []
    if references:
        query.append('        "joins": {')
        query.extend(
            f'            "{reference}": {{"select": True}},'
            for reference in references
        )
        query.append("        },")
    if not spec.use_base_mixin:
        # No expiry_at column and no updated_at to sort by.
        query.append('        "soft_delete": False,')
        query.append('        "sort": [],')
    if query:
        lines.append("    query={")
        lines.extend(query)
        lines.append("    },")
    lines.append(")")
    lines.append(f"class {stem}Controller:")
    lines.append(f"    service: {stem}Service = Depends({stem}Service)")
    return "\n".join(lines) + "\n"


def _render_manifest(spec: TableSpec) -> str:
    """Render the ``module.py`` manifest with the FK dependencies."""
    return (
        '"""Generated by ``python -m app.cli import-table`` (P4-11)."""\n'
        "\n"
        "from app.module_spec import ModuleSpec\n"
        "\n"
        "\n"
        "module = ModuleSpec(\n"
        f'    name="{spec.module}",\n'
        f"    depends_on={_tuple_literal(spec.depends_on)},\n"
        ")\n"
    )


def render_module(spec: TableSpec) -> dict[str, str]:
    """Render every file of the generated package, keyed by file name."""
    return {
        "__init__.py": "",
        "models.py": _render_models(spec),
        "service.py": _render_service(spec.module),
        "api.py": _render_api(spec),
        "router.py": _render_router(spec.module),
        "module.py": _render_manifest(spec),
    }


def _owning_module(table: str, root: Path | None = None) -> str | None:
    """Return the module whose model already maps ``table``, if any.

    Two SQLModel tables sharing a table name would fight over the schema and
    the CRUD features, so the generator refuses to create a second owner. A
    model without ``__tablename__`` uses SQLModel's default, the lowercase
    class name, so both spellings are checked.
    """
    base = root or MODULES_DIR
    explicit = re.compile(rf"""__tablename__\s*=\s*["']{re.escape(table)}["']""")
    implicit = re.compile(r"class\s+(\w+)\s*\([^)]*\btable\s*=\s*True")
    for models in sorted(base.glob("**/models.py")):
        source = models.read_text(encoding="utf-8")
        if explicit.search(source) or any(
            match.lower() == table for match in implicit.findall(source)
        ):
            return models.relative_to(base).parts[0]
    return None


def write_module(
    spec: TableSpec, root: Path | None = None, dry_run: bool = False
) -> Path:
    """Write the generated package, or only report its path in ``dry_run``.

    Args:
        spec: The table to generate.
        root: Directory holding the module packages; defaults to ``app/modules``.
        dry_run: Do not create anything; the caller prints the contents.

    Returns:
        The (possibly unwritten) module directory.

    Raises:
        ValueError: On an invalid module name, or when another module already
            maps the table.
        FileExistsError: When the target directory already exists.
    """
    if not _NAME.fullmatch(spec.module):
        raise ValueError(f"invalid module name {spec.module!r}; use lower_snake_case")
    directory = (root or MODULES_DIR) / spec.module
    if directory.exists():
        raise FileExistsError(f"{directory} already exists; refusing to overwrite")
    owner = _owning_module(spec.table, root)
    if owner is not None:
        raise ValueError(
            f"table {spec.table!r} is already mapped by module {owner!r}; "
            "import it once or pick another table"
        )
    if dry_run:
        return directory
    directory.mkdir(parents=True)
    for name, content in render_module(spec).items():
        (directory / name).write_text(content, encoding="utf-8")
    return directory


async def reflect_table(table: str, module: str | None = None) -> TableSpec:
    """Read ``table`` from ``DATABASE_URL`` and build its spec.

    Args:
        table: Existing table name.
        module: Module name to generate; defaults to the table name.

    Returns:
        The table spec. Nothing is written.

    Raises:
        ValueError: When the table is missing or has no single-column PK.
    """
    from app.database.core import engine

    async with engine.connect() as connection:
        raw = await connection.run_sync(inspect_table, table)
    return build_table_spec(raw, module or table)
