"""P4-11: generate a module from an existing table.

The reflection and rendering are covered as pure units; one integration test
reflects a real table from the test database. Nothing here writes to
``app/modules``: every write goes to ``tmp_path``.
"""

import pytest
import sqlalchemy as sa

from app.table_import import (
    RawColumn,
    RawTable,
    TableSpec,
    _map_type,
    _owning_module,
    _tuple_literal,
    build_table_spec,
    render_module,
    write_module,
)

pytestmark = pytest.mark.unit


def _column(
    name: str,
    type_: sa.types.TypeEngine,
    nullable: bool = False,
    comment: str | None = None,
    default: str | None = None,
) -> RawColumn:
    return RawColumn(
        name=name, type=type_, nullable=nullable, comment=comment, default=default
    )


def _base_mixin_columns() -> list[RawColumn]:
    return [
        _column("id", sa.BigInteger()),
        _column("valid_state", sa.Boolean()),
        _column("created_at", sa.DateTime()),
        _column("updated_at", sa.DateTime()),
        _column("expiry_at", sa.DateTime()),
    ]


def _raw(
    columns: list[RawColumn],
    primary_key: tuple[str, ...] = ("id",),
    foreign_keys: tuple[tuple[str, str, str], ...] = (),
) -> RawTable:
    return RawTable(
        table="imported",
        columns=tuple(columns),
        primary_key=primary_key,
        foreign_keys=foreign_keys,
    )


@pytest.mark.parametrize(
    ("type_", "expected"),
    [
        (sa.Enum("draft", "done", name="state"), ("str", "select")),
        (sa.Boolean(), ("bool", "switch")),
        (sa.Integer(), ("int", "number")),
        (sa.Numeric(10, 2), ("float", "number")),
        (sa.Float(), ("float", "number")),
        (sa.DateTime(), ("datetime", "datetime")),
        (sa.Date(), ("date", "date")),
        (sa.Text(), ("str", "textarea")),
        (sa.String(40), ("str", "text")),
    ],
)
def test_column_types_map_to_value_types(type_, expected):
    python_type, value_type, _, warning = _map_type(type_)

    assert (python_type, value_type) == expected
    assert warning is None


def test_enum_options_come_from_the_type():
    _, _, options, _ = _map_type(sa.Enum("draft", "done", name="state"))

    assert options == ("draft", "done")


@pytest.mark.parametrize(
    ("default", "python_type", "expected"),
    [
        ("'draft'", "str", '"draft"'),
        ("'it''s'", "str", '"it\'s"'),
        ("0", "int", "0"),
        ("'2.5'", "float", "2.5"),
        ("1", "bool", "True"),
        ("0", "bool", "False"),
        ("'x'::character varying", "str", '"x"'),
        ("NULL", "str", "None"),
    ],
)
def test_literal_server_defaults_become_python_defaults(default, python_type, expected):
    from app.table_import import _python_default

    expression, warning = _python_default(default, python_type)

    assert (expression, warning) == (expected, None)


def test_an_unknown_server_default_is_left_to_the_database():
    from app.table_import import _python_default

    expression, warning = _python_default("CURRENT_TIMESTAMP", "datetime")

    assert expression is None
    assert warning and "CURRENT_TIMESTAMP" in warning


def test_a_column_default_reaches_the_generated_model():
    raw = _raw(
        [
            *_base_mixin_columns(),
            _column("status", sa.String(20), default="'draft'"),
        ]
    )

    spec = build_table_spec(raw, "imported", available=set())
    files = render_module(spec)

    assert spec.columns[0].default == '"draft"'
    assert 'default="draft"' in files["models.py"]


def test_unknown_type_falls_back_to_text_with_a_warning():
    python_type, value_type, _, warning = _map_type(sa.LargeBinary())

    assert (python_type, value_type) == ("str", "text")
    assert warning


def test_a_table_with_the_mixin_columns_reuses_base_mixin():
    raw = _raw([*_base_mixin_columns(), _column("name", sa.String(40))])

    spec = build_table_spec(raw, "imported", available=set())

    assert spec.use_base_mixin
    assert [column.name for column in spec.columns] == ["name"]


def test_a_plain_table_gets_its_own_primary_key_and_hard_deletes():
    raw = _raw(
        [
            _column("code", sa.String(8)),
            _column("amount", sa.Numeric(10, 2), nullable=True),
        ],
        primary_key=("code",),
    )

    spec = build_table_spec(raw, "imported", available=set())
    files = render_module(spec)

    assert not spec.use_base_mixin
    assert spec.primary_key == "code"
    assert "code: str = Field(primary_key=True" in files["models.py"]
    assert '"soft_delete": False,' in files["api.py"]
    assert '"sort": [],' in files["api.py"]
    assert "class Imported(ImportedBase, table=True):" in files["models.py"]


def test_column_comment_becomes_the_field_title():
    raw = _raw(
        [*_base_mixin_columns(), _column("name", sa.String(40), comment="Display name")]
    )

    spec = build_table_spec(raw, "imported", available=set())

    assert spec.columns[0].title == "Display name"


def test_a_foreign_key_becomes_a_reference_when_the_target_has_a_public_model():
    raw = _raw(
        [*_base_mixin_columns(), _column("department_id", sa.BigInteger())],
        foreign_keys=(("department_id", "department", "id"),),
    )

    spec = build_table_spec(raw, "imported", available={"department"})
    files = render_module(spec)

    assert spec.depends_on == ("department",)
    model = next(column for column in spec.columns if column.name == "department_id")
    assert model.reference == "department"
    assert 'foreign_key="department.id"' in files["models.py"]
    assert (
        "from app.modules.department.models import Department, DepartmentPublic"
        in files["models.py"]
    )
    assert '"department": {"select": True},' in files["api.py"]
    assert 'depends_on=("department",)' in files["module.py"]


def test_a_foreign_key_without_a_target_module_stays_a_number():
    raw = _raw(
        [*_base_mixin_columns(), _column("widget_id", sa.BigInteger())],
        foreign_keys=(("widget_id", "widget", "id"),),
    )

    spec = build_table_spec(raw, "imported", available=set())

    assert spec.depends_on == ()
    assert not any(column.reference for column in spec.columns)
    assert any("no module with a WidgetPublic" in warning for warning in spec.warnings)


def test_only_the_first_key_to_the_same_target_becomes_a_reference():
    raw = _raw(
        [
            *_base_mixin_columns(),
            _column("owner_id", sa.BigInteger()),
            _column("parent_id", sa.BigInteger(), nullable=True),
        ],
        foreign_keys=(
            ("owner_id", "department", "id"),
            ("parent_id", "department", "id"),
        ),
    )

    spec = build_table_spec(raw, "imported", available={"department"})

    references = [column.reference for column in spec.columns]
    assert references.count("department") == 1


@pytest.mark.parametrize(
    ("primary_key", "message"),
    [((), "no primary key"), (("a", "b"), "composite primary key")],
)
def test_unusable_primary_keys_are_rejected(primary_key, message):
    raw = _raw([_column("a", sa.Integer())], primary_key=primary_key)

    with pytest.raises(ValueError, match=message):
        build_table_spec(raw, "imported", available=set())


def test_tuple_literal_keeps_the_single_element_comma():
    assert _tuple_literal(()) == "()"
    assert _tuple_literal(("a",)) == '("a",)'
    assert _tuple_literal(("a", "b")) == '("a", "b")'


def _spec(**overrides) -> TableSpec:
    base = dict(
        table="imported",
        module="imported",
        columns=(),
        primary_key="id",
        primary_key_type="int",
        use_base_mixin=True,
        depends_on=(),
        warnings=(),
    )
    base.update(overrides)
    return TableSpec(**base)


def test_write_module_refuses_to_overwrite_the_generated_source(tmp_path):
    write_module(_spec(), root=tmp_path)

    with pytest.raises(FileExistsError):
        write_module(_spec(), root=tmp_path)


def test_dry_run_writes_nothing(tmp_path):
    directory = write_module(_spec(), root=tmp_path, dry_run=True)

    assert directory == tmp_path / "imported"
    assert not directory.exists()


def test_a_table_already_mapped_by_a_module_is_rejected(tmp_path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "models.py").write_text(
        'class Legacy(SQLModel, table=True):\n    __tablename__ = "imported"\n',
        encoding="utf-8",
    )

    assert _owning_module("imported", tmp_path) == "legacy"
    with pytest.raises(ValueError, match="already mapped by module 'legacy'"):
        write_module(_spec(), root=tmp_path)


def test_generated_package_is_valid_python_and_imports(tmp_path):
    import importlib.util
    import sys

    from sqlmodel import SQLModel

    raw = _raw(
        [
            *_base_mixin_columns(),
            _column("name", sa.String(40)),
            _column("department_id", sa.BigInteger()),
        ],
        foreign_keys=(("department_id", "department", "id"),),
    )
    spec = build_table_spec(raw, "import_probe", available={"department"})
    directory = write_module(spec, root=tmp_path)
    for name, content in render_module(spec).items():
        compile(content, name, "exec")

    before = set(SQLModel.metadata.tables)
    module_spec = importlib.util.spec_from_file_location(
        "import_probe_models", directory / "models.py"
    )
    module = importlib.util.module_from_spec(module_spec)
    try:
        module_spec.loader.exec_module(module)
        assert module.ImportProbe.__tablename__ == "imported"
        assert "imported" in SQLModel.metadata.tables
    finally:
        sys.modules.pop("import_probe_models", None)
        for name in set(SQLModel.metadata.tables) - before:
            if name == "imported":
                SQLModel.metadata.remove(SQLModel.metadata.tables[name])


def test_a_model_without_tablename_owns_its_lowercase_class_name(tmp_path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "models.py").write_text(
        "class Imported(SQLModel, table=True):\n    pass\n",
        encoding="utf-8",
    )

    assert _owning_module("imported", tmp_path) == "legacy"


def test_a_nested_model_is_owned_by_its_top_level_module(tmp_path):
    nested = tmp_path / "legacy" / "detail"
    nested.mkdir(parents=True)
    (nested / "models.py").write_text(
        'class Detail(SQLModel, table=True):\n    __tablename__ = "imported"\n',
        encoding="utf-8",
    )

    assert _owning_module("imported", tmp_path) == "legacy"


def test_an_unmapped_table_has_no_owner(tmp_path):
    assert _owning_module("imported", tmp_path) is None


def test_inspect_table_reads_a_real_schema_without_changing_it():
    from app.table_import import inspect_table

    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table(
        "widget",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("label", sa.String(40), nullable=False, comment="Label"),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("owner.id")),
    )
    sa.Table("owner", metadata, sa.Column("id", sa.Integer, primary_key=True))
    metadata.create_all(engine)

    with engine.connect() as connection:
        raw = inspect_table(connection, "widget")

    engine.dispose()
    assert raw.table == "widget"
    assert raw.primary_key == ("id",)
    assert raw.foreign_keys == (("owner_id", "owner", "id"),)
    assert {column.name for column in raw.columns} == {"id", "label", "owner_id"}


def test_inspect_table_rejects_a_missing_table():
    from app.table_import import inspect_table

    engine = sa.create_engine("sqlite://")
    try:
        with (
            engine.connect() as connection,
            pytest.raises(ValueError, match="does not exist"),
        ):
            inspect_table(connection, "absent")
    finally:
        engine.dispose()
