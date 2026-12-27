"""P5-5: export rows/sanitization and import preview/commit."""

import io
import json

import pytest
from openpyxl import load_workbook
from sqlalchemy import delete, select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions.file_storage import get_storage, reset_storage
from app.modules.import_export.tasks import export_module  # noqa: F401
from app.modules.parameter.models import Parameter
from app.modules.task_queue.models import Task
from app.modules.task_queue.service import TaskService
from app.modules.task_queue.worker import TaskWorker

pytestmark = pytest.mark.integration

PERMS = [
    "parameter:list",
    "parameter:export",
    "parameter:import",
    "parameter:create",
    "task:list",
]


async def _user(make_user, login, name="ie-user", perms=None):
    user = await make_user(name, f"{name}-pass", PERMS if perms is None else perms)
    response, headers = await login(name, f"{name}-pass")
    assert response.status_code == 200, response.text
    return user, headers


async def _seed_parameters(*names: str) -> None:
    async with SessionLocal() as session:
        for name in names:
            session.add(Parameter(name=name, key=name, value=name))
        await session.commit()


async def _export(module: str, fmt: str = "xlsx", **overrides):
    service = TaskService()
    params = {
        "module": module,
        "format": fmt,
        "s": None,
        "sort": None,
        "ids": None,
        "columns": None,
    }
    params.update(overrides)
    task = await service.enqueue("export.module", params, created_by=1)
    await TaskWorker().run_once()
    async with SessionLocal() as session:
        return await session.get(Task, task.id)


async def _task_file(task: Task) -> bytes:
    assert task.result is not None, task.error
    key = task.result["file_key"]
    with get_storage().open(key) as stream:
        return stream.read()


@pytest.fixture(autouse=True)
def _isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "ATTACHMENT_FILE_FOLDER", str(tmp_path))
    reset_storage()
    yield
    reset_storage()


@pytest.fixture(autouse=True)
async def _clean(_database):
    from app.modules.toy.models import Toy

    async with SessionLocal() as session:
        await session.execute(delete(Task))
        await session.execute(delete(Toy))
        await session.execute(delete(Parameter))
        await session.commit()
    yield


async def test_export_matches_the_filtered_rows(_database):
    await _seed_parameters("alpha", "beta", "gamma")

    task = await _export(
        "parameter",
        s=json.dumps({"$and": [{"key": {"$eq": "beta"}}]}),
    )
    assert task.status == "succeeded"

    workbook = load_workbook(io.BytesIO(await _task_file(task)))
    sheet = workbook[workbook.sheetnames[0]]
    values = list(sheet.iter_rows(min_row=2, values_only=True))
    assert len(values) == 1
    assert "beta" in values[0]


async def test_csv_export_neutralises_formulas(_database):
    await _seed_parameters("=cmd|calc", "+1+1", "plain")

    task = await _export("parameter", fmt="csv")
    text = (await _task_file(task)).decode("utf-8-sig")
    assert "'=cmd|calc" in text
    assert "'+1+1" in text
    assert "\nplain" in text or ",plain" in text


async def test_export_respects_max_rows(_database, monkeypatch):
    monkeypatch.setattr(settings, "EXPORT_MAX_ROWS", 1)
    await _seed_parameters("one", "two")

    task = await _export("parameter")
    assert task.status == "failed"
    assert "EXPORT_MAX_ROWS" in (task.error or "")


async def test_template_adds_select_dropdowns(_database):
    from app.modules.import_export.importer import template_bytes

    workbook = load_workbook(io.BytesIO(template_bytes("toy", "xlsx")))
    validations = workbook["data"].data_validations.dataValidation

    assert len(validations) == 1
    assert "1,2,3" in validations[0].formula1
    assert workbook["fields"].cell(row=1, column=3).value == "type"


async def test_export_streams_keyset_batches(_database):
    from app.modules.import_export.columns import export_columns, module_info
    from app.modules.import_export.models import ExportTaskParams
    from app.modules.import_export.tasks import _iter_batches

    await _seed_parameters(*(f"batch-{index}" for index in range(1001)))
    info = module_info("parameter")
    columns = export_columns("parameter")
    params = ExportTaskParams(module="parameter", format="csv")

    async with SessionLocal() as session:
        sizes = [
            len(batch) async for batch in _iter_batches(session, info, params, columns)
        ]

    assert sizes == [1000, 1]
    async with SessionLocal() as session:
        await session.execute(delete(Parameter).where(Parameter.name.like("batch-%")))
        await session.commit()


async def test_export_requires_module_permission(client, make_user, login):
    _, denied = await _user(make_user, login, "ie-denied")
    denied_response = await client.post(
        "/api/export/toy", headers=denied, json={"format": "csv"}
    )
    assert denied_response.status_code == 403, denied_response.text

    _, allowed = await _user(make_user, login, "ie-allowed")
    response = await client.post(
        "/api/export/parameter", headers=allowed, json={"format": "csv"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["task_id"]


async def test_template_and_preview(client, make_user, login):
    user, headers = await _user(make_user, login, "ie-preview")

    template = await client.get(
        "/api/import/parameter/template?format=xlsx", headers=headers
    )
    assert template.status_code == 200, template.text
    workbook = load_workbook(io.BytesIO(template.content))
    assert workbook["fields"].sheet_state == "hidden"

    csv_bytes = "\ufeffname,key,value\nimported,imported,123\n".encode()
    key = await get_storage().save(csv_bytes, "csv")
    async with SessionLocal() as session:
        from app.modules.attachment_file.models import AttachmentFile

        attachment = AttachmentFile(
            name="params.csv",
            size=len(csv_bytes),
            extension="csv",
            path=key,
            author_id=user.id,
        )
        session.add(attachment)
        await session.commit()
        attachment_id = attachment.id

    preview = await client.post(
        "/api/import/parameter/preview",
        headers=headers,
        json={"attachment_id": attachment_id},
    )
    assert preview.status_code == 200, preview.text
    data = preview.json()["data"]
    assert data["total"] == 1
    assert data["valid"] == 1
    assert data["errors"] == []
    assert data["preview_key"].startswith("import-preview/")

    commit = await client.post(
        "/api/import/parameter/commit",
        headers=headers,
        json={"preview_id": data["preview_key"], "mode": "skip_invalid"},
    )
    assert commit.status_code == 200, commit.text
    await TaskWorker().run_once()

    async with SessionLocal() as session:
        names = list(await session.scalars(select(Parameter.name)))
    assert "imported" in names

    from datetime import datetime, timedelta, timezone

    from app.modules.import_export.retention import purge_previews

    removed = await purge_previews(
        hours=1, moment=datetime.now(timezone.utc) + timedelta(days=2)
    )
    assert removed >= 1
    assert not get_storage().exists(data["preview_key"])


async def test_expired_preview_is_rejected(client, make_user, login):
    from datetime import datetime, timedelta

    user, headers = await _user(make_user, login, "ie-expired")
    payload = {
        "owner_id": user.id,
        "module": "parameter",
        "total": 0,
        "valid": [],
        "errors": [],
        "expires_at": (datetime.now() - timedelta(hours=1)).isoformat(),
    }
    key = await get_storage().save(json.dumps(payload).encode(), "json")
    response = await client.post(
        "/api/import/parameter/commit",
        headers=headers,
        json={"preview_id": key, "mode": "skip_invalid"},
    )
    assert response.status_code == 400, response.text
    assert "expired" in response.text


async def test_macro_files_are_rejected(client, make_user, login):
    user, headers = await _user(make_user, login, "ie-macro")
    key = await get_storage().save(b"whatever", "xlsm")
    async with SessionLocal() as session:
        from app.modules.attachment_file.models import AttachmentFile

        attachment = AttachmentFile(
            name="book.xlsm",
            size=8,
            extension="xlsm",
            path=key,
            author_id=user.id,
        )
        session.add(attachment)
        await session.commit()
        attachment_id = attachment.id

    response = await client.post(
        "/api/import/parameter/preview",
        headers=headers,
        json={"attachment_id": attachment_id},
    )
    assert response.status_code == 400, response.text


async def _commit(module: str, rows: list[dict], mode: str) -> Task:
    payload = {
        "owner_id": 1,
        "module": module,
        "total": len(rows),
        "valid": rows,
        "errors": [],
    }
    key = await get_storage().save(json.dumps(payload).encode(), "json")
    task = await TaskService().enqueue(
        "import.module.commit",
        {
            "module": module,
            "preview_key": key,
            "owner_id": 1,
            "mode": mode,
            "on_duplicate": "error",
        },
        created_by=1,
    )
    await TaskWorker().run_once()
    async with SessionLocal() as session:
        return await session.get(Task, task.id)


async def test_all_or_nothing_rolls_back_on_any_failure(_database, monkeypatch):
    from app.common.service.base import ServiceBase

    def row(name: str) -> dict:
        return {"name": name, "key": name, "value": "1"}

    ok = await _commit(
        "parameter", [row("rb-ok-one"), row("rb-ok-two")], "all_or_nothing"
    )
    assert ok.result is not None, ok.error
    assert ok.result["created"] == 2

    original = ServiceBase._create_one_entity
    calls = {"n": 0}

    async def flaky(self, request, model, db_session, background_tasks=None):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        return await original(
            self, request, model, db_session, background_tasks=background_tasks
        )

    monkeypatch.setattr(ServiceBase, "_create_one_entity", flaky)
    failed = await _commit(
        "parameter", [row("rb-bad-one"), row("rb-bad-two")], "all_or_nothing"
    )
    assert failed.result is not None, failed.error
    assert failed.result["failed"] == 2

    async with SessionLocal() as session:
        names = set(await session.scalars(select(Parameter.name)))
    assert {"rb-ok-one", "rb-ok-two"} <= names
    assert not {"rb-bad-one", "rb-bad-two"} & names


async def test_export_applies_the_requesting_users_scope(_database, make_user):
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    owner = await make_user("ie-scope-owner", "ie-scope-owner-pass", [], data_scope=4)
    other = await make_user("ie-scope-other", "ie-scope-other-pass", [], data_scope=4)
    async with SessionLocal() as session:
        position = Position(name="ie-scope-pos", code="ie-scope-pos")
        session.add(position)
        await session.flush()
        session.add(
            Toy(
                text1="scope-mine",
                text2="scope-mine",
                position_id=position.id,
                created_by=owner.id,
            )
        )
        session.add(
            Toy(
                text1="scope-other",
                text2="scope-other",
                position_id=position.id,
                created_by=other.id,
            )
        )
        await session.commit()

    task = await _export("toy", fmt="csv", user_id=owner.id)
    text = (await _task_file(task)).decode("utf-8-sig")
    assert "scope-mine" in text
    assert "scope-other" not in text

    async with SessionLocal() as session:
        await session.execute(delete(Toy).where(Toy.text1.like("scope-%")))
        await session.execute(delete(Position).where(Position.name == "ie-scope-pos"))
        await session.commit()


async def test_import_resolves_reference_display_names(_database):
    from uuid import uuid4

    from app.modules.import_export.importer import resolve_references, validate
    from app.modules.position.models import Position

    token = uuid4().hex[:8]
    unique = f"Alpha-{token}"
    duplicate = f"Dupe-{token}"
    async with SessionLocal() as session:
        first = Position(name=unique, code=unique)
        second = Position(name=duplicate, code=f"{duplicate}-1")
        third = Position(name=duplicate, code=f"{duplicate}-2")
        session.add_all([first, second, third])
        await session.commit()
        ids = [first.id, second.id, third.id]

    try:
        rows = [
            {"position_id": unique, "text1": "named", "details": []},
            {"position_id": str(ids[0]), "text1": "numeric", "details": []},
            {"position_id": f"Missing-{token}", "text1": "missing", "details": []},
            {"position_id": duplicate, "text1": "dupe", "details": []},
        ]
        rows, errors, failed = await resolve_references("toy", rows)

        assert rows[0]["position_id"] == ids[0]
        assert rows[1]["position_id"] == ids[0]
        assert failed == {2, 3}
        messages = [error["message"] for error in errors]
        assert any("no position named" in message for message in messages)
        assert any("several position match" in message for message in messages)

        valid, problems = validate("toy", rows, skip_rows=failed)
        assert problems == []
        assert [row["text1"] for row in valid] == ["named", "numeric"]
    finally:
        async with SessionLocal() as session:
            await session.execute(delete(Position).where(Position.id.in_(ids)))
            await session.commit()


async def test_preview_reports_unresolved_reference_name(
    client, make_user, login, monkeypatch
):
    from uuid import uuid4

    from app.modules.attachment_file.models import AttachmentFile
    from app.modules.import_export import api as import_api

    user, headers = await _user(make_user, login, "ie-ref", perms=["toy:import"])
    key = await get_storage().save(b"ignored", "csv")
    async with SessionLocal() as session:
        attachment = AttachmentFile(
            name="toys.csv",
            size=7,
            extension="csv",
            path=key,
            author_id=user.id,
        )
        session.add(attachment)
        await session.commit()
        attachment_id = attachment.id

    missing = f"Missing-{uuid4().hex[:8]}"
    monkeypatch.setattr(
        import_api,
        "parse",
        lambda *_args, **_kwargs: [
            {"position_id": missing, "text1": "x", "details": []}
        ],
    )
    preview = await client.post(
        "/api/import/toy/preview",
        headers=headers,
        json={"attachment_id": attachment_id},
    )
    assert preview.status_code == 200, preview.text
    data = preview.json()["data"]
    assert data["valid"] == 0
    assert data["errors"][0]["row"] == 2
    assert "no position named" in data["errors"][0]["message"]
