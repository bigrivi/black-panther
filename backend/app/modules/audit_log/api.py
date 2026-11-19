from better_crud import crud
from fastapi import APIRouter, Depends

from .models import AuditLogPublic
from .service import AuditLogService

router = APIRouter()


@crud(
    router,
    feature="audit_log",
    routes={
        # Append-only: rows are written by the collector, never by a client.
        "only": ["get_many"],
    },
    serialize={"base": AuditLogPublic},
    query={"sort": [{"field": "created_at", "sort": "DESC"}]},
)
class AuditLogController:
    service: AuditLogService = Depends(AuditLogService)
