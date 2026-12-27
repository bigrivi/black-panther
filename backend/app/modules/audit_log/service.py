from app.common.service.base import ServiceBase

from .models import AuditLog


class AuditLogService(ServiceBase[AuditLog]):
    def __init__(self):
        super().__init__(AuditLog)
