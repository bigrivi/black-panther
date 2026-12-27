"""Recycle bin endpoints (P5-4).

Every route uses ``AllowAuthenticated`` for the guard and checks the
path-dependent permission (``{module}:recycle`` / ``:restore`` / ``:purge``)
inside the handler, as required for permissions derived from path params.
"""

from __future__ import annotations

from typing import Any

from better_crud.depends import GetQuerySearch, GetQuerySorts
from fastapi import APIRouter, Body, Depends, Path, Query, Request
from sqlalchemy import func
from sqlalchemy.future import select

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.config.settings import settings
from app.exception import errors
from app.middleware.fastapi_sqlalchemy import db
from app.modules.audit_log.models import AuditLog

from .models import PurgeResult, RestoreResult
from .registry import RecycleTarget, recycle_targets
from .service import purge, restore

router = APIRouter()


def _target(module: str) -> RecycleTarget:
    target = recycle_targets().get(module)
    if target is None:
        raise errors.NotFoundError(msg=f"No recycle bin for {module!r}")
    return target


def _require(user: Any, permission: str) -> None:
    if permission not in (getattr(user, "permissions", None) or []):
        raise errors.ForbiddenError(msg="Permission denied")


def _batch(ids: list[int | str]) -> None:
    if not ids:
        raise errors.BadRequestError(msg="ids must not be empty")
    if len(ids) > settings.RECYCLE_BIN_MAX_BATCH:
        raise errors.BadRequestError(
            msg=f"at most {settings.RECYCLE_BIN_MAX_BATCH} ids per request"
        )


async def _deleted_by(table: str, ids: list[Any]) -> dict[Any, str | None]:
    if not ids:
        return {}
    rows = list(
        await db.session.scalars(
            select(AuditLog)
            .where(
                AuditLog.entity == table,
                AuditLog.entity_id.in_(ids),
                AuditLog.action == "delete",
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        )
    )
    actors: dict[Any, str | None] = {}
    for row in rows:
        actors.setdefault(row.entity_id, row.actor_name)
    return actors


def _public(target: RecycleTarget, row: Any, actor: str | None) -> dict[str, Any]:
    if target.public is not None:
        data = target.public.model_validate(row, from_attributes=True).model_dump(
            mode="json"
        )
    else:
        data = {"id": row.id}
    data["deleted_at"] = row.expiry_at.isoformat() if row.expiry_at else None
    data["deleted_by"] = actor
    return data


@router.get(
    "/{module}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def list_deleted(
    request: Request,
    module: str = Path(...),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: dict = Depends(GetQuerySearch()),
    sorts: list = Depends(GetQuerySorts()),
):
    """Deleted rows of one module, using the same filters as the normal list."""
    target = _target(module)
    _require(request.user, f"{module}:recycle")
    await target.service.preload_custom_query_access()
    query = target.service.build_query(
        search=search,
        include_deleted=True,
        soft_delete=True,
        sorts=sorts,
        criterions=[target.entity.expiry_at.is_not(None)],
    )
    total = await db.session.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(await db.session.scalars(query.offset((page - 1) * size).limit(size)))
    ids = [getattr(row, target.service.primary_key) for row in rows]
    actors = await _deleted_by(target.entity.__tablename__, ids)
    return response_base.success(
        data={
            "items": [
                _public(target, row, actors.get(getattr(row, "id", None)))
                for row in rows
            ],
            "total": total or 0,
            "page": page,
            "size": size,
        }
    )


@router.post(
    "/{module}/restore",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[RestoreResult],
)
async def restore_records(
    request: Request,
    module: str = Path(...),
    ids: list[int | str] = Body(..., embed=True),
):
    """Restore deleted rows; failures are reported per id."""
    target = _target(module)
    _require(request.user, f"{module}:restore")
    _batch(ids)
    result = await restore(target, ids)
    return response_base.success(data=result)


@router.post(
    "/{module}/purge",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[PurgeResult],
)
async def purge_records(
    request: Request,
    module: str = Path(...),
    ids: list[int | str] = Body(..., embed=True),
    confirm_count: int = Body(..., embed=True),
):
    """Hard-delete recycled rows after an explicit count confirmation."""
    target = _target(module)
    _require(request.user, f"{module}:purge")
    _batch(ids)
    if confirm_count != len(ids):
        raise errors.BadRequestError(msg="confirm_count must equal the number of ids")
    result = await purge(target, ids)
    return response_base.success(data=result)
