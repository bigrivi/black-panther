"""Scaffold a dynamic CRUD module from a field spec.

``python -m app.cli gen module blog --fields "title:text,done:switch,owner:reference(user)"``
writes ``app/modules/blog/{models,service,api,router,__init__}.py`` following the
structure of the example ``toy`` module. The files are starting points meant to be
edited; the generator never overwrites an existing directory.

Templates are plain f-strings instead of jinja2 so the CLI adds no dependency.
"""

import re
from dataclasses import dataclass
from pathlib import Path

MAX_LINE = 88
MODULES_DIR = Path(__file__).parent / "modules"

_NAME = r"[a-z][a-z0-9_]*"
_FIELD_SPEC = re.compile(
    rf"^(?P<name>{_NAME}):(?P<value_type>[A-Za-z]+)"
    rf"(?:\((?P<resource>{_NAME})\))?$"
)

# value_type -> (annotation, default literal); a ``None`` default means required.
_SCALAR_TYPES: dict[str, tuple[str, str | None]] = {
    "text": ("str", None),
    "textarea": ("str | None", "None"),
    "switch": ("bool | None", "True"),
    "checkbox": ("bool | None", "True"),
    "number": ("int | None", "None"),
    "date": ("date | None", "None"),
    "datetime": ("datetime | None", "None"),
}


@dataclass(frozen=True)
class FieldSpec:
    """One parsed ``<name>:<value_type>[(<resource>)]`` entry."""

    name: str
    value_type: str
    resource: str | None = None


def parse_fields(spec: str) -> list[FieldSpec]:
    """Parse the ``--fields`` argument.

    Args:
        spec: Comma separated field list, e.g. ``"title:text,owner:reference(user)"``.

    Returns:
        The parsed fields, in declaration order.

    Raises:
        ValueError: On an empty spec, a malformed entry, an unknown value type, a
            reference without a resource, or a duplicate field name.
    """
    fields: list[FieldSpec] = []
    seen: set[str] = set()
    for raw in spec.split(","):
        entry = raw.strip()
        if not entry:
            continue
        match = _FIELD_SPEC.match(entry)
        if match is None:
            raise ValueError(
                f"invalid field {entry!r}; expected name:type or name:reference(module)"
            )
        name = match["name"]
        value_type = match["value_type"]
        resource = match["resource"]
        if name in seen:
            raise ValueError(f"duplicate field {name!r}")
        if value_type == "reference":
            if resource is None:
                raise ValueError(
                    f"field {name!r}: reference needs a module, e.g. {name}:reference(user)"
                )
        elif value_type not in _SCALAR_TYPES:
            raise ValueError(
                f"field {name!r}: unknown value type {value_type!r}; "
                f"supported: {', '.join([*_SCALAR_TYPES, 'reference'])}"
            )
        elif resource is not None:
            raise ValueError(f"field {name!r}: only reference takes a module argument")
        seen.add(name)
        fields.append(FieldSpec(name=name, value_type=value_type, resource=resource))
    if not fields:
        raise ValueError("no fields given")
    return fields


def pascal_case(name: str) -> str:
    """Turn ``blog_post`` into ``BlogPost``.

    Args:
        name: Snake case identifier.

    Returns:
        The PascalCase class name stem.
    """
    return "".join(part.capitalize() for part in name.split("_"))


def _call(target: str, args: list[tuple[str, str]]) -> str:
    """Render ``target(k=v, ...)``, one argument per line when the line is too long.

    Args:
        target: Text before the parenthesis, e.g. ``"title: str = Field"``.
        args: Keyword arguments as ``(name, source)`` pairs.

    Returns:
        A block indented by four spaces, ready to place inside a class body.
    """
    inline = f"{target}({', '.join(f'{key}={value}' for key, value in args)})"
    if len(inline) + 4 <= MAX_LINE:
        return f"    {inline}"
    body = "\n".join(f"        {key}={value}," for key, value in args)
    return f"    {target}(\n{body}\n    )"


def _base_field(spec: FieldSpec) -> str:
    """Render one field of the table model."""
    if spec.value_type == "reference":
        return _call(
            f"{spec.name}_id: int | None = Field",
            [
                ("default", "None"),
                ("sa_type", "BIGINT"),
                ("foreign_key", f'"{spec.resource}.id"'),
                ("value_type", "ValueType.reference"),
                ("reference", f'"{spec.resource}"'),
                ("hide_in_list", "True"),
                ("title", f'"{spec.name}"'),
            ],
        )
    annotation, default = _SCALAR_TYPES[spec.value_type]
    args = [("default", default)] if default is not None else []
    args += [
        ("value_type", f"ValueType.{spec.value_type}"),
        ("title", f'"{spec.name}"'),
    ]
    return _call(f"{spec.name}: {annotation} = Field", args)


def _public_field(spec: FieldSpec) -> str:
    """Render the related object exposed on the public schema."""
    return _call(
        f"{spec.name}: {pascal_case(spec.resource or '')}Public | None = Field",
        [
            ("title", f'"{spec.name}"'),
            ("value_type", "ValueType.reference"),
            ("reference", f'"{spec.resource}"'),
            ("search_key", f'"{spec.name}_id"'),
        ],
    )


def _render_models(name: str, fields: list[FieldSpec]) -> str:
    stem = pascal_case(name)
    references = [field for field in fields if field.value_type == "reference"]

    stdlib = []
    if any(field.value_type == "date" for field in fields):
        stdlib.append("date")
    if any(field.value_type == "datetime" for field in fields):
        stdlib.append("datetime")

    lines = []
    if stdlib:
        lines.append(f"from datetime import {', '.join(stdlib)}")
        lines.append("")
    sqlmodel = ["BIGINT", "Relationship", "SQLModel"] if references else ["SQLModel"]
    lines.append(f"from sqlmodel import {', '.join(sqlmodel)}")
    lines.append("")
    lines.append("from app.common.model import BaseMixin")
    lines.append("from app.common.model.field import Field")
    lines.append("from app.common.model.helper import partial_model")
    lines.append("from app.common.value_types import ValueType")
    for resource in sorted({field.resource for field in references}):
        related = pascal_case(resource)
        lines.append(
            f"from app.modules.{resource}.models import {related}, {related}Public"
        )
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}Base(SQLModel):")
    lines.extend(_base_field(field) for field in fields)
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}({stem}Base, BaseMixin, table=True):")
    # Keep the table name equal to the module/feature name; SQLModel would
    # otherwise derive it from the class name (``blogpost`` for ``BlogPost``).
    lines.append(f'    __tablename__ = "{name}"')
    if references:
        for field in references:
            related = pascal_case(field.resource or "")
            lines.append(
                f"    {field.name}: {related} | None = Relationship("
                'sa_relationship_kwargs={"lazy": "noload"})'
            )
    else:
        lines.append("    pass")
    lines.append("")
    lines.append("")
    lines.append(f"class {stem}Public({stem}Base):")
    lines.append("    id: int | None")
    lines.extend(_public_field(field) for field in references)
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


def _render_service(name: str) -> str:
    stem = pascal_case(name)
    return (
        "from app.common.service.base import ServiceBase\n"
        "\n"
        f"from .models import {stem}\n"
        "\n"
        "\n"
        f"class {stem}Service(ServiceBase[{stem}]):\n"
        "    def __init__(self):\n"
        f"        super().__init__({stem})\n"
        "\n"
        "\n"
        f"{name}_service = {stem}Service()\n"
    )


def _render_api(name: str, fields: list[FieldSpec]) -> str:
    stem = pascal_case(name)
    decorator = [
        "    router,",
        f'    feature="{name}",',
        f'    dto={{"create": {stem}Create, "update": {stem}Update}},',
        f'    serialize={{"base": {stem}Public}},',
    ]
    references = [field.name for field in fields if field.value_type == "reference"]
    if references:
        decorator.extend(["    query={", '        "joins": {'])
        decorator.extend(
            f'            "{field}": {{"select": True}},' for field in references
        )
        decorator.extend(["        }", "    },"])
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
        *decorator,
        ")",
        f"class {stem}Controller:",
        f"    service: {stem}Service = Depends({stem}Service)",
    ]
    return "\n".join(lines) + "\n"


def _render_router(name: str) -> str:
    return (
        "from app.registrar import register_router\n"
        "\n"
        "from .api import router\n"
        "\n"
        "\n"
        f'@register_router("/{name}", ["sys"])\n'
        "def setup():\n"
        "    return router\n"
    )


def create_module(name: str, fields: str, root: Path | None = None) -> Path:
    """Write a new module package.

    Args:
        name: Module name, also the CRUD feature and permission resource.
        fields: ``--fields`` specification.
        root: Directory holding the module packages; defaults to ``app/modules``.

    Returns:
        The created directory.

    Raises:
        ValueError: On an invalid module name or field spec.
        FileExistsError: When the target directory already exists.
    """
    if not re.fullmatch(_NAME, name):
        raise ValueError(f"invalid module name {name!r}; use lower_snake_case")
    parsed = parse_fields(fields)
    directory = (root or MODULES_DIR) / name
    if directory.exists():
        raise FileExistsError(f"{directory} already exists; refusing to overwrite")
    directory.mkdir(parents=True)
    (directory / "__init__.py").write_text("", encoding="utf-8")
    (directory / "models.py").write_text(_render_models(name, parsed), encoding="utf-8")
    (directory / "service.py").write_text(_render_service(name), encoding="utf-8")
    (directory / "api.py").write_text(_render_api(name, parsed), encoding="utf-8")
    (directory / "router.py").write_text(_render_router(name), encoding="utf-8")
    return directory
