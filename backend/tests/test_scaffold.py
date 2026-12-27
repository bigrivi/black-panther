"""P2-6: the ``gen module`` scaffold.

The generator is covered as a pure unit: parsing, rendering and the refusal to
overwrite. The generated package is imported once to prove it is valid Python
against the real ``app`` package, then its tables are removed from the metadata
so the shared schema is untouched.
"""

import importlib.util
import sys

import pytest
from sqlmodel import SQLModel

from app.scaffold import FieldSpec, create_module, parse_fields

pytestmark = pytest.mark.unit


def test_parse_fields_reads_types_and_reference_target():
    assert parse_fields("title:text,done:switch,owner:reference(user)") == [
        FieldSpec("title", "text"),
        FieldSpec("done", "switch"),
        FieldSpec("owner", "reference", "user"),
    ]


@pytest.mark.parametrize(
    "spec",
    [
        "",
        "title",
        "Title:text",
        "title:unknown",
        "owner:reference",
        "title:text(user)",
        "title:text,title:text",
    ],
)
def test_parse_fields_rejects_invalid_specs(spec):
    with pytest.raises(ValueError):
        parse_fields(spec)


def test_create_module_writes_a_complete_package(tmp_path):
    directory = create_module(
        "blog_post", "title:text,owner:reference(user)", root=tmp_path
    )

    assert sorted(path.name for path in directory.iterdir()) == [
        "__init__.py",
        "api.py",
        "models.py",
        "router.py",
        "service.py",
    ]
    models = (directory / "models.py").read_text(encoding="utf-8")
    assert "class BlogPostBase(SQLModel):" in models
    assert "class BlogPost(BlogPostBase, BaseMixin, table=True):" in models
    assert "class BlogPostPublic(BlogPostBase):" in models
    assert "owner_id: int | None = Field(" in models
    assert "from app.modules.user.models import User, UserPublic" in models
    api = (directory / "api.py").read_text(encoding="utf-8")
    assert 'feature="blog_post"' in api
    assert '"owner": {"select": True},' in api
    assert '"/blog_post"' in (directory / "router.py").read_text(encoding="utf-8")


def test_create_module_refuses_to_overwrite(tmp_path):
    create_module("blog_post", "title:text", root=tmp_path)

    with pytest.raises(FileExistsError):
        create_module("blog_post", "title:text", root=tmp_path)


def test_create_module_rejects_invalid_names(tmp_path):
    with pytest.raises(ValueError):
        create_module("Blog-Post", "title:text", root=tmp_path)


def test_generated_models_import_against_the_app_package(tmp_path):
    directory = create_module(
        "scaffold_probe", "title:text,seen:date,owner:reference(user)", root=tmp_path
    )
    before = set(SQLModel.metadata.tables)
    spec = importlib.util.spec_from_file_location(
        "scaffold_probe_models", directory / "models.py"
    )
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        assert module.ScaffoldProbe.__tablename__ == "scaffold_probe"
        assert "scaffold_probe" in SQLModel.metadata.tables
    finally:
        sys.modules.pop("scaffold_probe_models", None)
        for name in set(SQLModel.metadata.tables) - before:
            SQLModel.metadata.remove(SQLModel.metadata.tables[name])
