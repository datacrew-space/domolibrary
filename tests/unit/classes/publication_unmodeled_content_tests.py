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
