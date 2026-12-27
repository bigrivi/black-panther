from fastapi import BackgroundTasks, Request

from app.common.service.base import ServiceBase

from .models import CustomFieldDef, CustomFieldDefCreate, CustomFieldDefUpdate
from .registry import bump_version, custom_field_registry
from .schema import CustomFieldError, CustomFieldValidationError, validate_definition
from .validation import has_custom_data


class CustomFieldDefService(ServiceBase[CustomFieldDef]):
    """CRUD for definitions; validates them and publishes a new version."""

    def __init__(self) -> None:
        super().__init__(CustomFieldDef)

    @staticmethod
    def _raised(error: CustomFieldError) -> None:
        raise CustomFieldValidationError([error])

    async def on_before_create(
        self,
        model: CustomFieldDefCreate,
        background_tasks: BackgroundTasks | None = None,
    ) -> None:
        await super().on_before_create(model, background_tasks=background_tasks)
        defs = await custom_field_registry.get_defs(model.entity)
        try:
            validate_definition(model, defs=defs)
        except CustomFieldError as error:
            self._raised(error)

    async def on_before_update(
        self,
        entity: CustomFieldDef,
        model: CustomFieldDefUpdate,
        background_tasks: BackgroundTasks | None = None,
    ) -> None:
        await super().on_before_update(entity, model, background_tasks=background_tasks)
        defs = await custom_field_registry.get_defs(entity.entity)
        payload = model.model_dump(exclude_unset=True)
        has_data = (
            "type" in payload
            and payload["type"] != entity.type
            and await has_custom_data(entity.entity, entity.key)
        )
        try:
            validate_definition(model, existing=entity, has_data=has_data, defs=defs)
        except CustomFieldError as error:
            self._raised(error)

    async def crud_create_one(
        self,
        request: Request,
        model: CustomFieldDefCreate,
        background_tasks: BackgroundTasks | None = None,
    ) -> CustomFieldDef:
        # The parent method is wrapped by ``inject_db_session``; leave
        # ``db_session`` out so the wrapper resolves it for both layers.
        entity = await super().crud_create_one(
            request, model, background_tasks=background_tasks
        )
        await bump_version(entity.entity)
        return entity

    async def crud_update_one(
        self,
        request: Request,
        id: int | str,
        model: CustomFieldDefUpdate,
        background_tasks: BackgroundTasks | None = None,
    ) -> CustomFieldDef:
        entity = await super().crud_update_one(
            request, id, model, background_tasks=background_tasks
        )
        await bump_version(entity.entity)
        return entity
