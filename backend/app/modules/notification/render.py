"""Safe template rendering and link validation (P5-6)."""

from __future__ import annotations

import re
from typing import Any

ALLOWED_VARIABLES = {
    "actor.name",
    "actor.id",
    "entity",
    "entity_id",
    "title",
    "link",
    "event_type",
    "status",
    "type",
    "error",
}

_VAR = re.compile(r"\{\{\s*(.*?)\s*\}\}")


def safe_link(link: str | None) -> str | None:
    """Only same-site absolute paths survive; ``//`` and schemes are dropped."""
    if not link or not isinstance(link, str):
        return None
    if not link.startswith("/") or link.startswith("//"):
        return None
    if "://" in link or "\\" in link:
        return None
    return link


def render(template: str, variables: dict[str, Any]) -> str:
    """Replace ``{{ name }}`` from an allowlist; unknown names become empty."""

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in ALLOWED_VARIABLES:
            return ""
        value = variables.get(name)
        return "" if value is None else str(value)

    return _VAR.sub(replace, template)


__all__ = ["ALLOWED_VARIABLES", "render", "safe_link"]
