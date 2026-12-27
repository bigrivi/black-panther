from app.common.service.base import ServiceBase

from .models import Enum


class EnumService(ServiceBase[Enum]):
    def __init__(self):
        super().__init__(Enum)


enum_service = EnumService()
