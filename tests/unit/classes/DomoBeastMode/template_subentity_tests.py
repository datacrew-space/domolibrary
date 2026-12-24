"""DomoBeastMode.Template is a Subentity: built from its parent, reaches Domo through it."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.entities import DomoSubEntity
from domolibrary.classes.DomoBeastMode.core import (
    DomoBeastMode,
    DomoBeastMode_TemplateManager,
)
from domolibrary.client.response import ResponseGetData


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="t"
    )


def _res(body: dict):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = True
    res.response = body
    res.status = 200
    return res


@pytest.mark.unit
def test_template_is_a_subentity_built_from_its_parent(mock_auth):
    bm = DomoBeastMode(auth=mock_auth, id="42", raw={}, name="Net")

    assert issubclass(DomoBeastMode_TemplateManager, DomoSubEntity)
    assert isinstance(bm.Template, DomoBeastMode_TemplateManager)
    assert bm.Template.parent is bm
    assert bm.Template.auth is mock_auth
    assert bm.Template.parent_id == "42"


@pytest.mark.unit
def test_from_parent_builds_an_unloaded_template(mock_auth):
    bm = DomoBeastMode(auth=mock_auth, id="42", raw={})

    sub = DomoBeastMode_TemplateManager.from_parent(bm)

    assert sub.parent is bm
    assert sub.template is None
    assert sub.referenced_columns == set()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_fetches_through_parent_with_mocked_route(mock_auth):
    bm = DomoBeastMode(auth=mock_auth, id="42", raw={})
    body = {
        "id": "42",
        "name": "Net",
        "expression": "SUM(`Sales`)",
        "locked": False,
        "nonAggregatedColumns": ["`Sales`"],
    }

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as get_data:
        get_data.return_value = _res(body)
        template = await bm.Template.get(include_hidden=True)

    assert get_data.call_args.kwargs["url"].split("?")[0].endswith("/template/42")
    assert template is bm.Template.template
    assert template.expression == "SUM(`Sales`)"
    assert bm.Template.referenced_columns == {"Sales"}
