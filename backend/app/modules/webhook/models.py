"""Outgoing webhooks (P4-12).

Subscriptions and delivery attempts are infrastructure, not business data, so
neither table participates in the audit trail (which would otherwise emit a
webhook event for every delivery row and loop forever).
"""

from datetime import datetime
from typing import ClassVar

from sqlmodel import BIGINT, Column, Field, SQLModel

from app.common.model import BaseMixin
from app.common.model.types import JSON_TYPE


class WebhookBase(SQLModel):
    url: str
    secret: str
    events: list[str] = Field(default_factory=list, sa_column=Column(JSON_TYPE))


class Webhook(WebhookBase, BaseMixin, table=True):
    __tablename__ = "webhook"
    __audit_exclude__: ClassVar[bool] = True


class WebhookDeliveryBase(SQLModel):
    webhook_id: int = Field(sa_type=BIGINT, foreign_key="webhook.id", index=True)
    event: str = Field(index=True)
    status_code: int | None = None
    attempt: int = 1
    error: str | None = None
    created_at: datetime = Field(default_factory=datetime.now, index=True)


class WebhookDelivery(WebhookDeliveryBase, table=True):
    __tablename__ = "webhook_delivery"
    __audit_exclude__: ClassVar[bool] = True

    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)
