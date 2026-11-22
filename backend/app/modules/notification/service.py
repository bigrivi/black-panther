from app.common.service.base import ServiceBase

from .models import NotificationRule, NotificationTemplate


class NotificationRuleService(ServiceBase[NotificationRule]):
    def __init__(self) -> None:
        super().__init__(NotificationRule)


class NotificationTemplateService(ServiceBase[NotificationTemplate]):
    def __init__(self) -> None:
        super().__init__(NotificationTemplate)


__all__ = ["NotificationRuleService", "NotificationTemplateService"]
