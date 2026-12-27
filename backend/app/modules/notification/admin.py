"""Admin CRUD for notification templates and rules (P5-6)."""

from better_crud import crud
from fastapi import APIRouter, Depends

from app.common.model.helper import partial_model

from .models import (
    NotificationRuleBase,
    NotificationTemplateBase,
)
from .service import NotificationRuleService, NotificationTemplateService

rule_router = APIRouter()
template_router = APIRouter()


class RuleCreate(NotificationRuleBase):
    pass


@partial_model
class RuleUpdate(NotificationRuleBase):
    pass


class RulePublic(NotificationRuleBase):
    id: int


class TemplateCreate(NotificationTemplateBase):
    pass


@partial_model
class TemplateUpdate(NotificationTemplateBase):
    pass


class TemplatePublic(NotificationTemplateBase):
    id: int


@crud(
    rule_router,
    feature="notification_rule",
    dto={"create": RuleCreate, "update": RuleUpdate},
    serialize={"base": RulePublic},
    # No BaseMixin timestamps on this table; the global updated_at default
    # sort would be rejected as an invalid field.
    query={"sort": [{"field": "id", "sort": "DESC"}]},
)
class NotificationRuleController:
    service: NotificationRuleService = Depends(NotificationRuleService)


@crud(
    template_router,
    feature="notification_template",
    dto={"create": TemplateCreate, "update": TemplateUpdate},
    serialize={"base": TemplatePublic},
    query={"sort": [{"field": "id", "sort": "DESC"}]},
)
class NotificationTemplateController:
    service: NotificationTemplateService = Depends(NotificationTemplateService)


__all__ = ["rule_router", "template_router"]
