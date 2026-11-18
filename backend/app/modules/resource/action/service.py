from app.common.security.user_cache import clear_cache_for_actions
from app.common.service.base import ServiceBase

from .models import Action


class ActionService(ServiceBase[Action]):
    def __init__(self):
        super().__init__(Action)

    async def on_after_update(
        self, entity: Action, model, background_tasks=None
    ) -> None:
        await clear_cache_for_actions([entity.id])

    async def on_after_delete(
        self, entities: list[Action], background_tasks=None
    ) -> None:
        await clear_cache_for_actions([entity.id for entity in entities or []])


action_service = ActionService()
