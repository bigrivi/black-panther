"""Background export task (P5-5)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from better_crud.helper import parse_query_search, parse_query_sort
from sqlalchemy import func
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.config.settings import settings
from app.database.core import SessionLocal
from app.middleware.request_context import use_request
from app.modules.event_bus.events import publish
from app.modules.task_queue.context import TaskContext
from app.modules.task_queue.registry import task

from .columns import display_value, export_columns, module_info
from .exporters import CsvExporter, XlsxExporter
from .models import ExportTaskParams


def _sorts(raw: list[str] | None):
    return parse_query_sort(raw) if raw else []


def _search(raw: str | None) -> dict | None:
    return parse_query_search(search_spec=json.loads(raw)) if raw else None


async def _iter_batches(
    session, info, params: ExportTaskParams, columns: list[dict[str, Any]]
) -> AsyncIterator[list[list[Any]]]:
    """Yield row values in chunks of 1000 (keyset or offset pagination)."""
    primary_key = getattr(info.entity, info.service.primary_key)
    criterion = []
    if params.ids:
        criterion.append(primary_key.in_(params.ids))
    await info.service.preload_custom_query_access()
    query = info.service.build_query(
        search=_search(params.s),
        sorts=_sorts(params.sort),
        criterions=criterion,
        include_deleted=False,
    )
    references = {
        field["name"]
        for field in columns
        if field.get("reference")
        and field["name"] in info.entity.__mapper__.relationships
    }
    if references:
        query = query.options(
            *[selectinload(getattr(info.entity, name)) for name in sorted(references)]
        )

    last_id = None
    offset = 0
    while True:
        if params.sort:
            page = query.offset(offset).limit(1000)
            offset += 1000
        else:
            page = query
            if last_id is not None:
                page = page.where(primary_key > last_id)
            page = page.order_by(primary_key).limit(1000)
        batch = list(await session.scalars(page))
        if not batch:
            return
        yield [[display_value(row, column) for column in columns] for row in batch]
        if params.sort:
            if len(batch) < 1000:
                return
        else:
            last_id = getattr(batch[-1], info.service.primary_key, None)
            if len(batch) < 1000:
                return


@task("export.module", params_model=ExportTaskParams, timeout=1800)
async def export_module(ctx: TaskContext, params: ExportTaskParams) -> dict:
    info = module_info(params.module)
    columns = export_columns(params.module, params.columns)
    headers = [column["label"] for column in columns]

    async with SessionLocal() as session:
        scoped = await _scoped_request(params.user_id, session)
        criterion = []
        if params.ids:
            criterion.append(
                getattr(info.entity, info.service.primary_key).in_(params.ids)
            )
        total = await session.scalar(
            select(func.count()).select_from(
                info.service.build_query(
                    search=_search(params.s),
                    criterions=criterion,
                    include_deleted=False,
                ).subquery()
            )
        )
        if (total or 0) > settings.EXPORT_MAX_ROWS:
            raise ValueError(
                f"export has {total} rows, more than "
                f"EXPORT_MAX_ROWS={settings.EXPORT_MAX_ROWS}; narrow the filter"
            )

        exporter = (
            XlsxExporter(headers) if params.format == "xlsx" else CsvExporter(headers)
        )
        await ctx.progress(20, "querying")
        with use_request(scoped) if scoped else _nullcontext():
            async for batch in _iter_batches(session, info, params, columns):
                if ctx.cancel_requested():
                    from app.modules.task_queue.context import TaskCanceled

                    raise TaskCanceled()
                exporter.add(batch)
        data = exporter.finish()
        await publish(
            f"{params.module}.exported",
            entity=info.entity.__tablename__,
            payload={"format": params.format, "rows": total},
            session=session,
        )
        await session.commit()

    await ctx.progress(90, "writing")
    return await ctx.save_result(data, params.format)


class _NullContext:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


def _nullcontext() -> _NullContext:
    return _NullContext()


async def _scoped_request(user_id: int | None, session):
    """Load the requesting user with roles so data scope applies in the task."""
    if not user_id:
        return None
    from sqlalchemy.orm import selectinload

    from app.modules.user.models import User

    user = await session.scalar(
        select(User).options(selectinload(User.roles)).where(User.id == user_id)
    )
    if user is None:
        return None
    return type("ScopedRequest", (), {"user": user, "state": type("S", (), {})()})()


__all__ = ["export_module"]
