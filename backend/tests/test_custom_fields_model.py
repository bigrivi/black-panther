"""CF-1: the custom field registry and its partial update DTO."""

import pytest

pytestmark = pytest.mark.unit


def test_toy_is_registered_as_a_custom_field_entity():
    import main  # noqa: F401  registers the modules
    from app.common.model.custom_fields import custom_field_entities
    from app.modules.toy.models import Toy

    assert custom_field_entities() == {"toy": Toy}


def test_duplicate_entity_id_is_rejected(monkeypatch):
    from app.common.model import custom_fields

    monkeypatch.setattr(custom_fields, "_ENTITIES", {})

    class First(custom_fields.CustomFieldsMixin):
        __custom_fields_entity__ = "duplicate-check"

    with pytest.raises(ValueError, match="duplicate-check"):

        class Second(custom_fields.CustomFieldsMixin):
            __custom_fields_entity__ = "duplicate-check"

    assert First.__custom_fields_entity__ == "duplicate-check"


def test_update_dto_keeps_factory_fields_optional():
    from app.modules.custom_field.models import CustomFieldDefUpdate

    update = CustomFieldDefUpdate(type="text")

    assert update.model_dump(exclude_unset=True) == {"type": "text"}
    assert update.label is None
