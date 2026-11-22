"""Declarative widget config validation (P5-8); never raw SQL."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

OPS = {
    "eq": "$eq",
    "ne": "$ne",
    "gt": "$gt",
    "gte": "$gte",
    "lt": "$lt",
    "lte": "$lte",
    "in": "$in",
    "between": "$between",
    "cont": "$cont",
    "isnull": "$isnull",
    "notnull": "$notnull",
}
NUMERIC_TYPES = {"number"}
DATE_TYPES = {"date", "datetime"}
BUCKETS = {"day", "week", "month", "year"}


class FilterItem(BaseModel):
    field: str
    op: str
    value: object | None = None

    @model_validator(mode="after")
    def check_op(self) -> FilterItem:
        if self.op not in OPS:
            raise ValueError(f"unsupported operator {self.op!r}")
        return self


class Aggregate(BaseModel):
    fn: Literal["count", "sum", "avg", "min", "max"] = "count"
    field: str | None = None


class GroupBy(BaseModel):
    field: str
    bucket: Literal["day", "week", "month", "year"] | None = None


class WidgetConfig(BaseModel):
    module: str
    filter: list[FilterItem] = Field(default_factory=list)
    aggregate: Aggregate = Aggregate()
    group_by: GroupBy | None = None
    limit: int = Field(default=50, ge=1, le=50)
    sort: str | None = None
    fields: list[str] = Field(default_factory=list, max_length=8)


def schema_fields(module: str) -> dict[str, dict]:
    from app.modules.schema.api import get_module_ui_schema

    return {
        field["name"]: field for field in get_module_ui_schema(module, "list")["fields"]
    }


def validate_config(module: str, raw: dict, user) -> WidgetConfig:
    """Validate field/op/type against the module's UI schema."""
    from app.exception import errors

    config = WidgetConfig.model_validate(raw or {})
    if config.module != module:
        raise errors.BadRequestError(msg="module mismatch")
    fields = schema_fields(module)
    for item in config.filter:
        if item.field not in fields or item.field.startswith("custom_data."):
            raise errors.BadRequestError(msg=f"unknown field {item.field!r}")
    if config.aggregate.field:
        field = fields.get(config.aggregate.field)
        if field is None:
            raise errors.BadRequestError(msg="unknown aggregate field")
        if config.aggregate.fn in {"sum", "avg"} and field["type"] not in NUMERIC_TYPES:
            raise errors.BadRequestError(
                msg=f"{config.aggregate.fn} needs a numeric field"
            )
    if config.group_by:
        field = fields.get(config.group_by.field)
        if field is None:
            raise errors.BadRequestError(msg="unknown group field")
        if config.group_by.bucket and field["type"] not in DATE_TYPES:
            raise errors.BadRequestError(msg="date bucket needs a date field")
        if config.group_by.bucket and config.group_by.bucket not in BUCKETS:
            raise errors.BadRequestError(msg="invalid bucket")
    return config


__all__ = ["WidgetConfig", "validate_config"]
