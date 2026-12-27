"""Which CRUD features have a recycle bin (P5-4)."""

from __future__ import annotations

from dataclasses import dataclass

from better_crud import get_crud_routes
from pydantic import BaseModel

from app.common.service.base import ServiceBase
from app.config.settings import settings

RECYCLE_ACTIONS = ("recycle", "restore", "purge")


@dataclass(frozen=True)
class RecycleTarget:
    feature: str
    entity: type
    service: ServiceBase
    public: type[BaseModel] | None


def _service_of(controller: type) -> ServiceBase | None:
    dependency = getattr(controller, "service", None)
    service_cls = getattr(dependency, "dependency", None)
    if service_cls is None:
        return None
    return service_cls()


def recycle_targets() -> dict[str, RecycleTarget]:
    """Every soft-deletable CRUD feature that did not opt out."""
    excluded = set(settings.RECYCLE_BIN_EXCLUDE)
    targets: dict[str, RecycleTarget] = {}
    for _router, controller, options in get_crud_routes():
        feature = options.feature
        if not feature or feature in excluded or feature in targets:
            continue
        service = _service_of(controller)
        if service is None:
            continue
        entity = service.entity
        if not hasattr(entity, "expiry_at"):
            continue
        if getattr(entity, "__recycle_exclude__", False):
            continue
        serialize = options.serialize
        public = (
            (serialize.get_many or serialize.base) if serialize is not None else None
        )
        targets[feature] = RecycleTarget(
            feature=feature,
            entity=entity,
            service=service,
            public=public,
        )
    return targets


__all__ = ["RECYCLE_ACTIONS", "RecycleTarget", "recycle_targets"]
