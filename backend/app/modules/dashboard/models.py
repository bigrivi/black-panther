"""Dashboards and widgets (P5-8)."""

from sqlalchemy import UniqueConstraint
from sqlmodel import BIGINT, Column, Field, SQLModel

from app.common.model import BaseMixin
from app.common.model.types import JSON_TYPE


class DashboardBase(SQLModel):
    name: str = Field(max_length=100)
    owner_id: int | None = Field(default=None, sa_type=BIGINT, index=True)
    is_default: bool = Field(default=False)
    layout: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))


class Dashboard(DashboardBase, BaseMixin, table=True):
    __tablename__ = "dashboard"


class DashboardWidgetBase(SQLModel):
    dashboard_id: int = Field(sa_type=BIGINT, foreign_key="dashboard.id", index=True)
    type: str = Field(max_length=20)
    title: str = Field(default="", max_length=200)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    order: int = Field(default=0)
    size: str = Field(default="M", max_length=1)


class DashboardWidget(DashboardWidgetBase, table=True):
    __tablename__ = "dashboard_widget"
    id: int | None = Field(default=None, sa_type=BIGINT, primary_key=True)
    __table_args__ = (
        UniqueConstraint("dashboard_id", "order", name="uq_dashboard_widget_order"),
    )


class DashboardPublic(DashboardBase):
    id: int


class WidgetPublic(DashboardWidgetBase):
    id: int
