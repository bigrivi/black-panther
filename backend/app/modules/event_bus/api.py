"""Outbox administration (P5-1): list and retry, never create or delete."""

from better_crud import crud
from fastapi import APIRouter, Depends, Path

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission

from .models import EventOutboxPublic
from .service import EventOutboxService

router = APIRouter()


@crud(
    router,
    feature="event",
    routes={"only": ["get_many"]},
    serialize={"base": EventOutboxPublic},
    query={"sort": [{"field": "created_at", "sort": "DESC"}]},
)
class EventOutboxController:
    service: EventOutboxService = Depends(EventOutboxService)


@router.post(
    "/{event_id}/retry",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("event:retry")),
        DependsRBAC,
    ],
    response_model=ResponseModel[EventOutboxPublic],
)
async def retry_event(event_id: int = Path(..., title="Outbox event id")):
    """Queue a failed event again; successful events are rejected."""
    event = await EventOutboxService().retry(event_id)
    return response_base.success(data=event)
