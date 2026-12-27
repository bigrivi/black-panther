"""Background commit of a validated import preview (P5-5)."""

from __future__ import annotations

import json

from sqlalchemy.future import select

from app.database.core import SessionLocal
from app.extensions.file_storage import get_storage
from app.modules.task_queue.context import TaskContext
from app.modules.task_queue.registry import task

from .columns import module_info
from .models import ImportCommitParams


def _report_csv(rows: list[dict]) -> bytes:
    lines = ["row,message"]
    for row in rows:
        message = str(row.get("message", "")).replace('"', '""')
        lines.append(f'{row.get("row", "")},"{message}"')
    return ("\ufeff" + "\n".join(lines) + "\n").encode()


@task("import.module.commit", params_model=ImportCommitParams, timeout=1800)
async def import_commit(ctx: TaskContext, params: ImportCommitParams) -> dict:
    storage = get_storage()
    with storage.open(params.preview_key) as stream:
        payload = json.loads(stream.read())
    if payload.get("owner_id") != params.owner_id:
        raise ValueError("preview does not belong to this user")
    if payload.get("module") != params.module:
        raise ValueError("preview belongs to another module")

    info = module_info(params.module)
    rows = payload.get("valid") or []
    created = updated = skipped = failed = 0
    failures: list[dict] = []
    key_field = getattr(info.entity, "__import_key__", None)

    async with SessionLocal() as session:
        transactional = params.mode == "all_or_nothing"
        for index, data in enumerate(rows, start=2):
            if ctx.cancel_requested():
                from app.modules.task_queue.context import TaskCanceled

                raise TaskCanceled()
            existing = None
            if key_field and data.get(key_field) is not None:
                query = select(info.entity).where(
                    getattr(info.entity, key_field) == data[key_field]
                )
                existing = await session.scalar(query)
            try:
                if existing is not None:
                    if params.on_duplicate == "skip":
                        skipped += 1
                        continue
                    if params.on_duplicate == "error":
                        raise ValueError(f"duplicate {key_field}={data[key_field]!r}")
                    model = info.update_model(**data)
                    if transactional:
                        await info.service._update_one_entity(
                            existing.id, model, db_session=session
                        )
                    else:
                        await info.service.crud_update_one(
                            None, existing.id, model, db_session=session
                        )
                    updated += 1
                else:
                    model = info.create_model(**data)
                    if transactional:
                        await info.service._create_one_entity(
                            None, model, db_session=session
                        )
                    else:
                        await info.service.crud_create_one(
                            None, model, db_session=session
                        )
                    created += 1
            except Exception as exc:  # noqa: BLE001 - reported per row
                failed += 1
                failures.append({"row": index, "message": str(exc)})
                if transactional:
                    await session.rollback()
                    created = updated = 0
                    failed = len(rows) - skipped
                    failures = [{"row": index, "message": str(exc)}]
                    break
            await ctx.progress(int((index - 1) / max(len(rows), 1) * 100), "importing")
        if transactional and not failures:
            await session.commit()

    report = None
    if failures:
        report = await ctx.save_result(_report_csv(failures), "csv")
    return {
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "failed": failed,
        "report": report,
    }


__all__ = ["import_commit"]
