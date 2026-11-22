"""Execute declarative widgets through the module service layer (P5-8)."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from sqlalchemy import func, select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors
from app.extensions import redis_client
from contextlib import asynccontextmanager

from app.middleware.fastapi_sqlalchemy import (
    MissingSessionError,
    SessionNotInitialisedError,
    db,
)
from app.modules.import_export.columns import module_info

from .config import OPS, validate_config

MAX_BUCKETS = 366

DATE_FORMATS = {
    "day": "%Y-%m-%d",
    "week": "%x-W%v",
    "month": "%Y-%m",
    "year": "%Y",
}


def _search(filters) -> dict | None:
    if not filters:
        return None
    return {"$and": [{item.field: {OPS[item.op]: item.value}} for item in filters]}


def _bucket(column, bucket: str, session):
    dialect = session.get_bind().dialect.name
    if dialect in {"mysql", "mariadb"}:
        return func.date_format(column, DATE_FORMATS[bucket])
    return func.date_trunc(bucket, column)


@asynccontextmanager
async def _session():
    try:
        session = db.session
    except (MissingSessionError, SessionNotInitialisedError):
        async with SessionLocal() as session:
            yield session
    else:
        yield session


async def widget_data(module: str, raw_config: dict, user: Any) -> dict[str, Any]:
    if f"{module}:list" not in (getattr(user, "permissions", None) or []):
        return {"status": "forbidden", "data": [], "truncated": False}

    config = validate_config(module, raw_config, user)
    key = (
        "dash:"
        + hashlib.sha256(
            json.dumps(
                {"module": module, "config": config.model_dump(), "user": user.id},
                sort_keys=True,
                default=str,
            ).encode()
        ).hexdigest()
    )
    cached = await redis_client.get(key)
    if cached:
        return json.loads(cached)

    info = module_info(module)
    service = info.service
    search = _search(config.filter)
    base = service.build_query(search=search, include_deleted=False)
    where = base.whereclause if base.whereclause is not None else None

    field = (
        getattr(info.entity, config.aggregate.field, None)
        if config.aggregate.field
        else None
    )
    agg = {
        "count": func.count(),
        "sum": func.sum(field),
        "avg": func.avg(field),
        "min": func.min(field),
        "max": func.max(field),
    }[config.aggregate.fn]

    async with _session() as session:
        if config.group_by:
            group_column = getattr(info.entity, config.group_by.field)
            label = (
                _bucket(group_column, config.group_by.bucket, session)
                if config.group_by.bucket
                else group_column
            )
            statement = (
                select(label.label("label"), agg.label("value"))
                .where(where)
                .group_by(label)
                .order_by(label)
                .limit(MAX_BUCKETS + 1 if config.group_by.bucket else config.limit + 1)
            )
        else:
            statement = select(agg.label("value")).where(where)
        try:
            rows = (
                await asyncio.wait_for(
                    session.execute(statement),
                    timeout=settings.DASHBOARD_QUERY_TIMEOUT_SECONDS,
                )
            ).all()
        except TimeoutError:
            raise errors.BadRequestError(msg="dashboard query timed out")

    if config.group_by and config.group_by.bucket and len(rows) > MAX_BUCKETS:
        raise errors.BadRequestError(
            msg=f"a time series is limited to {MAX_BUCKETS} buckets"
        )
    truncated = len(rows) > config.limit
    rows = rows[: config.limit]

    data = [
        {
            "label": str(row.label) if config.group_by else None,
            "value": float(row.value)
            if isinstance(row.value, (int, float))
            else row.value,
        }
        for row in rows
    ]
    result = {"status": "ok", "data": data, "truncated": truncated}
    await redis_client.set(
        key, json.dumps(result, default=str), ex=settings.DASHBOARD_CACHE_TTL_SECONDS
    )
    return result
