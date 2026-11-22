from app.common.security.user_cache import clear_cache_for_resources
from app.common.service.base import ServiceBase
from app.utils.common import find

from .models import Resource, ResourceCreate, ResourceUpdate


class ResourceService(ServiceBase[Resource]):
    def __init__(self):
        super().__init__(Resource)

    async def on_before_create(self, model: ResourceCreate, **kwarg) -> dict:
        extra = await super().on_before_create(model, **kwarg)
        actions = []
        for action in model.actions:
            actions.append({"name": action})
        return {**(extra or {}), "actions": actions}

    async def on_before_update(
        self, entity: Resource, model: ResourceUpdate, **kwarg
    ) -> dict:
        extra = await super().on_before_update(entity, model, **kwarg)
        actions = []
        for action in model.actions:
            exist = find(entity.actions, lambda x: x.name == action)
            if exist:
                actions.append({"id": exist.id})
            else:
                actions.append({"name": action})
        return {**(extra or {}), "actions": actions}

    async def on_after_update(
        self, entity: Resource, model: ResourceUpdate, background_tasks=None
    ) -> None:
        # Renaming the key changes every permission string built from it.
        await clear_cache_for_resources([entity.id])

    async def on_after_delete(
        self, entities: list[Resource], background_tasks=None
    ) -> None:
        await clear_cache_for_resources([entity.id for entity in entities or []])


resource_service = ResourceService()
