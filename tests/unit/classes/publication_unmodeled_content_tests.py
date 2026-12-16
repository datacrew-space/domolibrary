"""A publication may hold content types the library does not model.

``ORG_TEMPLATE`` is observed on a live publisher.
"""

from types import SimpleNamespace

import pytest

from domolibrary.classes.DomoEverywhere import core as everywhere

CHILD = {
    "id": "content-1",
    "created": None,
    "isV2": True,
    "useDirectContent": False,
    "content": {"type": "ORG_TEMPLATE", "domoObjectId": "7", "domain": ""},
}


def _content():
    return everywhere.DomoPublication_Content.from_dict(
        auth=SimpleNamespace(domo_instance="pub"), obj=CHILD
    )


def test_an_unmodeled_content_type_is_kept_without_an_entity_class():
    content = _content()

    assert (content.entity_type, content.entity_id, content.entity) == (
        "ORG_TEMPLATE",
        "7",
        None,
    )


async def test_get_entity_of_an_unmodeled_type_raises_a_named_error():
    with pytest.raises(everywhere.DomoPublication_UnexpectedContentType):
        await _content().get_entity()


@pytest.mark.parametrize(
    "entity_type, extra", [("DATASET", {"is_get_account": False}), ("PAGE", {})]
)
async def test_only_a_dataset_is_loaded_without_its_connector_account(
    entity_type, extra
):
    asked: dict = {}

    async def get_entity_by_id(**kwargs):
        asked.update(kwargs)

    content = _content()
    content.entity_type = entity_type
    content.entity = SimpleNamespace(get_entity_by_id=get_entity_by_id)

    await content.get_entity()

    asked.pop("context")
    assert asked == {"auth": content.auth, "entity_id": "7", **extra}
