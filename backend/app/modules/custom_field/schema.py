"""Definition and value rules for runtime custom fields (CF-2).

Every piece of user input is checked here: field keys, labels, per-type configs,
options, defaults, guardrail counts and the value formats from the design doc.
Nothing in this module assembles SQL; callers persist the returned plain dict.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.exception.errors import BaseExceptionMixin

FieldType = Literal[
    "text",
    "textarea",
    "number",
    "switch",
    "select",
    "multiSelect",
    "date",
    "datetime",
    "upload",
    "richtext",
    "cascader",
    "slider",
    "rate",
    "color",
    "time",
    "daterange",
    "reference",
    "referenceArray",
]

FIELD_TYPES: tuple[str, ...] = (
    "text",
    "textarea",
    "number",
    "switch",
    "select",
    "multiSelect",
    "date",
    "datetime",
    "upload",
    "richtext",
    "cascader",
    "slider",
    "rate",
    "color",
    "time",
    "daterange",
    "reference",
    "referenceArray",
)
SELECT_TYPES = frozenset({"select", "multiSelect"})
TEXT_LIKE_TYPES = frozenset({"text", "textarea", "richtext"})

FIELD_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
OPTION_VALUE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TEXT_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

RESERVED_KEYS = frozenset(
    {"id", "custom_data", "constructor", "prototype", "__proto__"}
)

DEFAULT_LOCALE = "en"
SUPPORTED_LOCALES = frozenset({"zh", "en"})

MAX_FIELDS = 50
MAX_FILTER_OR_SORT_FIELDS = 10
MAX_OPTIONS = 200
MAX_LABEL_LENGTH = 100
MAX_TEXT_LENGTH = 20000

UNKNOWN_KEY = "custom_field.unknown_key"
ARCHIVED = "custom_field.archived"
FORBIDDEN = "custom_field.forbidden"
INVALID_TYPE = "custom_field.invalid_type"
REQUIRED = "custom_field.required"
OUT_OF_RANGE = "custom_field.out_of_range"
INVALID_OPTION = "custom_field.invalid_option"
TOO_LARGE = "custom_field.too_large"
SCHEMA_CHANGED = "custom_field.schema_changed"


class CustomFieldError(Exception):
    """One rejected key or definition, carrying a stable error code."""

    def __init__(self, code: str, field: str | None, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.field = field
        self.message = message

    def as_dict(self) -> dict[str, Any]:
        """Render the pydantic-style error entry the API returns."""
        loc = ["custom_data", self.field] if self.field else ["custom_data"]
        return {
            "type": self.code,
            "loc": loc,
            "msg": self.message,
            "field": self.field,
            "code": self.code,
        }


class CustomFieldValidationError(BaseExceptionMixin):
    """422 carrying every field error for ``custom_data``."""

    code = 422

    def __init__(self, errors: list[CustomFieldError]) -> None:
        super().__init__(
            msg=f"Invalid request parameters: {errors[0].message}",
            data={"errors": [error.as_dict() for error in errors]},
        )
        self.errors = errors


class TextConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_length: int | None = Field(default=None, ge=1, le=MAX_TEXT_LENGTH)
    format: Literal["email", "url", "phone"] | None = None


class TextareaConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_length: int | None = Field(default=None, ge=1, le=MAX_TEXT_LENGTH)


class NumberConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min: float | None = None
    max: float | None = None
    precision: int | None = Field(default=None, ge=0, le=10)

    @model_validator(mode="after")
    def _check_bounds(self) -> NumberConfig:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must not exceed max")
        return self


class DateConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min: date | None = None
    max: date | None = None


class DatetimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min: datetime | None = None
    max: datetime | None = None


class RichtextConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_length: int | None = Field(default=None, ge=1, le=MAX_TEXT_LENGTH)


class RateConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max: int = Field(default=5, ge=1, le=10)


class ReferenceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: str = Field(min_length=1)


class CascaderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: str | None = None


class EmptyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


CONFIG_MODELS: dict[str, type[BaseModel]] = {
    "text": TextConfig,
    "textarea": TextareaConfig,
    "number": NumberConfig,
    "switch": EmptyConfig,
    "select": EmptyConfig,
    "multiSelect": EmptyConfig,
    "date": DateConfig,
    "datetime": DatetimeConfig,
    "upload": EmptyConfig,
    "richtext": RichtextConfig,
    "cascader": CascaderConfig,
    "slider": NumberConfig,
    "rate": RateConfig,
    "color": EmptyConfig,
    "time": EmptyConfig,
    "daterange": EmptyConfig,
    "reference": ReferenceConfig,
    "referenceArray": ReferenceConfig,
}


@dataclass(frozen=True)
class FieldLike:
    """The attributes a value check reads, shared by models and payloads."""

    key: str
    type: str
    config: dict[str, Any]
    options: list[dict[str, Any]] | None


def _fail(code: str, field: str | None, message: str) -> CustomFieldError:
    raise CustomFieldError(code, field, message)


def _message_of(exc: ValidationError) -> str:
    error = exc.errors()[0]
    location = ".".join(str(part) for part in error["loc"])
    return f"{location}: {error['msg']}" if location else str(error["msg"])


def validate_key(key: Any) -> str:
    """Check a field key against the slug grammar and the reserved names."""
    if not isinstance(key, str) or not FIELD_KEY_RE.match(key):
        _fail(
            INVALID_TYPE,
            "key",
            "key must match ^[a-z][a-z0-9_]{1,39}$",
        )
    if key in RESERVED_KEYS:
        _fail(INVALID_TYPE, "key", f"key {key!r} is reserved")
    return key


def validate_label(label: Any) -> dict[str, str]:
    """Check a multilingual label: known locales, ``en`` present, <= 100 chars."""
    if not isinstance(label, dict) or not label:
        _fail(INVALID_TYPE, "label", "label must be a non-empty object")
    unknown = set(label) - SUPPORTED_LOCALES
    if unknown:
        _fail(INVALID_TYPE, "label", f"unsupported locales: {sorted(unknown)}")
    if DEFAULT_LOCALE not in label:
        _fail(INVALID_TYPE, "label", "label must include the default locale 'en'")
    for locale, text in label.items():
        if not isinstance(text, str) or not text.strip():
            _fail(INVALID_TYPE, "label", f"label[{locale}] must be a non-empty string")
        if len(text) > MAX_LABEL_LENGTH:
            _fail(
                OUT_OF_RANGE,
                "label",
                f"label[{locale}] exceeds {MAX_LABEL_LENGTH} characters",
            )
    return dict(label)


def parse_config(field_type: str, raw: Any) -> dict[str, Any]:
    """Validate ``config`` against the model for ``field_type``; no free regex."""
    model = CONFIG_MODELS[field_type]
    try:
        parsed = model.model_validate(raw or {})
    except ValidationError as exc:
        _fail(INVALID_TYPE, "config", _message_of(exc))
    return parsed.model_dump(mode="json", exclude_none=True)


def validate_options(options: Any) -> list[dict[str, Any]]:
    """Validate the option list: slug values, unique, at most 200 entries."""
    if not isinstance(options, list):
        _fail(INVALID_TYPE, "options", "options must be a list")
    if len(options) > MAX_OPTIONS:
        _fail(OUT_OF_RANGE, "options", f"at most {MAX_OPTIONS} options are allowed")
    seen: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for option in options:
        if not isinstance(option, dict) or set(option) - {"value", "label", "archived"}:
            _fail(INVALID_TYPE, "options", "each option takes value, label, archived")
        value = option.get("value")
        if not isinstance(value, str) or not OPTION_VALUE_RE.match(value):
            _fail(
                INVALID_TYPE,
                "options",
                "option values must match ^[a-z0-9][a-z0-9_-]{0,39}$",
            )
        if value in seen:
            _fail(INVALID_TYPE, "options", f"duplicate option value {value!r}")
        seen.add(value)
        archived = option.get("archived", False)
        if not isinstance(archived, bool):
            _fail(INVALID_TYPE, "options", "option archived must be a boolean")
        normalized.append(
            {
                "value": value,
                "label": validate_option_label(option.get("label")),
                "archived": archived,
            }
        )
    return normalized


def validate_option_label(label: Any) -> dict[str, str]:
    """Option labels follow the field label rules without requiring ``en``."""
    if not isinstance(label, dict) or not label:
        _fail(INVALID_TYPE, "options", "option labels must be a non-empty object")
    unknown = set(label) - SUPPORTED_LOCALES
    if unknown:
        _fail(INVALID_TYPE, "options", f"unsupported locales: {sorted(unknown)}")
    for locale, text in label.items():
        if not isinstance(text, str) or not text.strip():
            _fail(INVALID_TYPE, "options", f"option label[{locale}] must be a string")
        if len(text) > MAX_LABEL_LENGTH:
            _fail(OUT_OF_RANGE, "options", f"option label exceeds {MAX_LABEL_LENGTH}")
    return dict(label)


def _check_text(value: Any, defn: FieldLike) -> str:
    if not isinstance(value, str):
        _fail(INVALID_TYPE, defn.key, "value must be a string")
    pattern = TEXT_CONTROL_CHARS_RE if defn.type == "text" else CONTROL_CHARS_RE
    if pattern.search(value):
        _fail(INVALID_TYPE, defn.key, "value contains control characters")
    max_length = defn.config.get("max_length")
    if max_length is not None and len(value) > max_length:
        _fail(
            OUT_OF_RANGE,
            defn.key,
            f"value exceeds {max_length} characters",
        )
    fmt = defn.config.get("format")
    if fmt == "email" and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value):
        _fail(INVALID_TYPE, defn.key, "value is not a valid email")
    if fmt == "url":
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            _fail(INVALID_TYPE, defn.key, "value is not a valid http(s) url")
    if fmt == "phone" and not re.match(r"^\+?[0-9][0-9 ()\-]{5,19}$", value):
        _fail(INVALID_TYPE, defn.key, "value is not a valid phone number")
    return value


def _check_number(value: Any, defn: FieldLike) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(INVALID_TYPE, defn.key, "value must be a JSON number")
    if not math.isfinite(value):
        _fail(INVALID_TYPE, defn.key, "value must be finite")
    lower = defn.config.get("min")
    upper = defn.config.get("max")
    if lower is not None and value < lower:
        _fail(OUT_OF_RANGE, defn.key, f"value must be >= {lower}")
    if upper is not None and value > upper:
        _fail(OUT_OF_RANGE, defn.key, f"value must be <= {upper}")
    precision = defn.config.get("precision")
    if precision is not None and round(value, precision) != value:
        _fail(OUT_OF_RANGE, defn.key, f"value allows at most {precision} decimals")
    return value


def _option_map(defn: FieldLike) -> dict[str, dict[str, Any]]:
    return {option["value"]: option for option in defn.options or []}


def _check_option(value: Any, defn: FieldLike, existing: Any) -> str:
    if not isinstance(value, str):
        _fail(INVALID_TYPE, defn.key, "value must be an option value")
    option = _option_map(defn).get(value)
    if option is None:
        _fail(INVALID_OPTION, defn.key, f"unknown option {value!r}")
    if option.get("archived") and value != existing:
        _fail(INVALID_OPTION, defn.key, f"option {value!r} is archived")
    return value


def _check_multi_select(value: Any, defn: FieldLike, existing: Any) -> list[str]:
    if not isinstance(value, list):
        _fail(INVALID_TYPE, defn.key, "value must be a list of option values")
    kept = existing if isinstance(existing, list) else []
    normalized: list[str] = []
    for item in value:
        checked = _check_option(item, defn, item if item in kept else None)
        if checked not in normalized:
            normalized.append(checked)
    return normalized


def _as_date(raw: Any) -> date:
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        _fail(INVALID_TYPE, "", "invalid date bound in config")


def _as_datetime(raw: Any) -> datetime:
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        _fail(INVALID_TYPE, "", "invalid datetime bound in config")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _check_date(value: Any, defn: FieldLike) -> str:
    if not isinstance(value, str):
        _fail(INVALID_TYPE, defn.key, "value must be a YYYY-MM-DD string")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        _fail(INVALID_TYPE, defn.key, "value must be a valid YYYY-MM-DD date")
    if parsed.isoformat() != value:
        _fail(INVALID_TYPE, defn.key, "value must be a YYYY-MM-DD string")
    lower = defn.config.get("min")
    upper = defn.config.get("max")
    if lower is not None and parsed < _as_date(lower):
        _fail(OUT_OF_RANGE, defn.key, f"value must be on or after {lower}")
    if upper is not None and parsed > _as_date(upper):
        _fail(OUT_OF_RANGE, defn.key, f"value must be on or before {upper}")
    return value


def _check_datetime(value: Any, defn: FieldLike) -> str:
    if not isinstance(value, str) or "T" not in value:
        _fail(INVALID_TYPE, defn.key, "value must be an ISO datetime string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _fail(INVALID_TYPE, defn.key, "value must be a valid ISO datetime")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone(timezone.utc).replace(microsecond=0)
    lower = defn.config.get("min")
    upper = defn.config.get("max")
    if lower is not None and parsed < _as_datetime(lower).astimezone(timezone.utc):
        _fail(OUT_OF_RANGE, defn.key, f"value must be on or after {lower}")
    if upper is not None and parsed > _as_datetime(upper).astimezone(timezone.utc):
        _fail(OUT_OF_RANGE, defn.key, f"value must be on or before {upper}")
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def _check_rate(value: Any, defn: FieldLike) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(INVALID_TYPE, defn.key, "value must be an integer rating")
    upper = defn.config.get("max") or 5
    if value < 0 or value > upper:
        _fail(OUT_OF_RANGE, defn.key, f"value must be between 0 and {upper}")
    return value


_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _check_time(value: Any, defn: FieldLike) -> str:
    if not isinstance(value, str) or not _TIME_RE.match(value):
        _fail(INVALID_TYPE, defn.key, "value must be an HH:MM string")
    return value


def _check_daterange(value: Any, defn: FieldLike) -> list[str]:
    if not isinstance(value, list) or len(value) != 2:
        _fail(INVALID_TYPE, defn.key, "value must be a [start, end] pair")
    probe = FieldLike(key=defn.key, type="date", config={}, options=None)
    start = _check_date(value[0], probe)
    end = _check_date(value[1], probe)
    if start > end:
        _fail(OUT_OF_RANGE, defn.key, "range start must not be after its end")
    return [start, end]


def _check_color(value: Any, defn: FieldLike) -> str:
    if not isinstance(value, str) or not _COLOR_RE.match(value):
        _fail(INVALID_TYPE, defn.key, "value must be a #rrggbb color")
    return value.lower()


def _check_upload(value: Any, defn: FieldLike) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        _fail(INVALID_TYPE, defn.key, "value must be an attachment id")
    return value


def _check_cascader(value: Any, defn: FieldLike) -> list[int]:
    if (
        not isinstance(value, list)
        or not value
        or len(value) > 10
        or any(
            isinstance(item, bool) or not isinstance(item, int) or item <= 0
            for item in value
        )
    ):
        _fail(INVALID_TYPE, defn.key, "value must be a path of ids")
    return value


def _check_reference(value: Any, defn: FieldLike) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        _fail(INVALID_TYPE, defn.key, "value must be a referenced record id")
    return value


def _check_reference_array(value: Any, defn: FieldLike) -> list[int]:
    if (
        not isinstance(value, list)
        or len(value) > MAX_OPTIONS
        or any(
            isinstance(item, bool) or not isinstance(item, int) or item <= 0
            for item in value
        )
    ):
        _fail(INVALID_TYPE, defn.key, "value must be a list of referenced ids")
    return value


def _check_reference_target(reference: Any) -> None:
    """The configured target must be a known entity/module."""
    from app.common.model.custom_fields import custom_field_entities

    if not isinstance(reference, str) or not reference:
        _fail(INVALID_TYPE, "config", "reference is required")
    if reference in custom_field_entities():
        return
    from app.modules.schema.api import get_crud_options_index

    index = get_crud_options_index()
    if not index:
        # Standalone/unit contexts may not have imported the app yet.
        import main  # noqa: F401 - registers every router

        get_crud_options_index.cache_clear()
        index = get_crud_options_index()
    if reference not in index:
        _fail(
            INVALID_TYPE,
            "config",
            f"unknown reference target {reference!r}",
        )


def validate_value(defn: FieldLike, value: Any, *, existing: Any = None) -> Any:
    """Validate one value and return its stored form.

    ``existing`` is the value already stored for this key; it only matters for
    select fields, where an archived option may be kept but not newly written.
    """
    if defn.type in TEXT_LIKE_TYPES:
        return _check_text(value, defn)
    if defn.type in ("number", "slider"):
        return _check_number(value, defn)
    if defn.type == "rate":
        return _check_rate(value, defn)
    if defn.type == "time":
        return _check_time(value, defn)
    if defn.type == "daterange":
        return _check_daterange(value, defn)
    if defn.type == "color":
        return _check_color(value, defn)
    if defn.type == "upload":
        return _check_upload(value, defn)
    if defn.type == "cascader":
        return _check_cascader(value, defn)
    if defn.type == "reference":
        return _check_reference(value, defn)
    if defn.type == "referenceArray":
        return _check_reference_array(value, defn)
    if defn.type == "switch":
        if type(value) is not bool:
            _fail(INVALID_TYPE, defn.key, "value must be a boolean")
        return value
    if defn.type == "select":
        return _check_option(value, defn, existing)
    if defn.type == "multiSelect":
        return _check_multi_select(value, defn, existing)
    if defn.type == "date":
        return _check_date(value, defn)
    return _check_datetime(value, defn)


def _as_field_like(data: dict[str, Any], key: str) -> FieldLike:
    return FieldLike(
        key=key,
        type=data["type"],
        config=data.get("config") or {},
        options=data.get("options"),
    )


def _check_type_change(
    existing: dict[str, Any], data: dict[str, Any], *, has_data: bool
) -> None:
    old, new = existing.get("type"), data.get("type")
    if old == new or (old, new) in {
        ("text", "textarea"),
        ("text", "richtext"),
        ("textarea", "richtext"),
    }:
        return
    if has_data:
        _fail(
            SCHEMA_CHANGED,
            "type",
            "the field already has data; create a new field and migrate",
        )


def _check_number_widening(existing: dict[str, Any], data: dict[str, Any]) -> None:
    """Reject a bound or precision that no longer fits stored values."""
    old, new = existing.get("config") or {}, data.get("config") or {}
    for name in ("min", "max"):
        before, after = old.get(name), new.get(name)
        if before is None:
            continue
        if after is None:
            continue
        narrows = after > before if name == "min" else after < before
        if narrows:
            _fail(
                OUT_OF_RANGE,
                "config",
                f"{name} may only widen once the field has data",
            )
    old_precision = old.get("precision")
    new_precision = new.get("precision")
    if old_precision is not None and (
        new_precision is None or new_precision < old_precision
    ):
        _fail(
            OUT_OF_RANGE,
            "config",
            "precision may only widen once the field has data",
        )


def _check_option_evolution(existing: dict[str, Any], data: dict[str, Any]) -> None:
    if existing.get("type") not in SELECT_TYPES:
        return
    kept = {option["value"] for option in data.get("options") or []}
    for option in existing.get("options") or []:
        if option["value"] not in kept:
            _fail(
                INVALID_OPTION,
                "options",
                f"option {option['value']!r} cannot be removed; archive it instead",
            )


def _check_guardrails(
    data: dict[str, Any],
    defs: list[Any],
    existing: dict[str, Any] | None,
) -> None:
    active = [
        definition
        for definition in defs
        if definition.key != (existing or {}).get("key")
    ]
    if len(active) + 1 > MAX_FIELDS:
        _fail(OUT_OF_RANGE, None, f"at most {MAX_FIELDS} fields per entity")
    signalled = sum(
        1 for definition in active if definition.filterable or definition.sortable
    )
    if data.get("filterable") or data.get("sortable"):
        signalled += 1
    if signalled > MAX_FILTER_OR_SORT_FIELDS:
        _fail(
            OUT_OF_RANGE,
            None,
            f"at most {MAX_FILTER_OR_SORT_FIELDS} fields may be filterable or sortable",
        )


def _dump(target: Any) -> dict[str, Any]:
    if target is None:
        return {}
    if hasattr(target, "model_dump"):
        return target.model_dump()
    return dict(target)


def validate_definition(
    payload: Any,
    *,
    existing: Any = None,
    has_data: bool = False,
    defs: list[Any] = (),
) -> dict[str, Any]:
    """Validate a create/update definition and return the normalized payload.

    ``defs`` are the entity's other definitions (active ones); they only feed
    the per-entity guardrails. Updates merge ``existing`` so a partial payload
    is checked against the stored definition.
    """
    old = _dump(existing)
    if existing is None:
        supplied = payload.model_dump()
    else:
        supplied = payload.model_dump(exclude_unset=True)
    data = {**old, **supplied}

    validate_key(data.get("key"))
    data["label"] = validate_label(data.get("label"))
    field_type = data.get("type")
    if field_type not in FIELD_TYPES:
        _fail(INVALID_TYPE, "type", f"unsupported type {field_type!r}")

    if field_type in SELECT_TYPES:
        data["options"] = validate_options(data.get("options") or [])
    elif data.get("options"):
        _fail(INVALID_TYPE, "options", "only select types take options")

    data["config"] = parse_config(field_type, data.get("config"))

    if field_type in ("reference", "referenceArray", "cascader"):
        _check_reference_target(data["config"].get("reference"))

    default = data.get("default_value")
    if default is not None:
        validate_value(_as_field_like(data, "default_value"), default)

    if existing is not None:
        _check_type_change(old, data, has_data=has_data)
        if has_data and data.get("type") == "number":
            _check_number_widening(old, data)
        _check_option_evolution(old, data)

    _check_guardrails(data, list(defs), old or None)

    for field in ("label", "config", "options"):
        if field in data:
            supplied[field] = data[field]
    if existing is None:
        supplied.setdefault("options", data.get("options"))
        supplied.setdefault("config", data.get("config"))
    return supplied
