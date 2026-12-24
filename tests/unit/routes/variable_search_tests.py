"""Unit tests for variable support on the Functions (BeastMode) routes.

Variables share Domo's Functions API with beast modes. These tests cover:
- generate_beastmode_body: honors name, and the is_not_variable toggle
  (notvariable / variable / neither)
- search_variables: delegates to functions/search with the `variable` filter
- DomoVariable.from_dict: maps the function-template fields
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoVariable.core import DomoVariable, DomoVariables
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import beastmode as beastmode_routes


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


def make_success_response(response_data=None):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = True
    res.response = response_data if response_data is not None else []
    return res


@pytest.mark.unit
def test_generate_body_defaults_exclude_variables():
    """Default body excludes variables (beast modes only) and honors an empty name."""
    body = beastmode_routes.generate_beastmode_body()
    assert body["filters"] == [{"field": "notvariable"}]
    assert body["name"] == ""


@pytest.mark.unit
def test_generate_body_variable_filter():
    """is_not_variable=False selects variables via the `variable` filter."""
    body = beastmode_routes.generate_beastmode_body(is_not_variable=False)
    assert {"field": "variable"} in body["filters"]
    assert {"field": "notvariable"} not in body["filters"]


@pytest.mark.unit
def test_generate_body_no_variable_filter_when_none():
    """is_not_variable=None emits neither variable filter (returns both)."""
    body = beastmode_routes.generate_beastmode_body(is_not_variable=None)
    assert {"field": "variable"} not in body["filters"]
    assert {"field": "notvariable"} not in body["filters"]


@pytest.mark.unit
def test_generate_body_honors_name_and_extra_filters():
    """name is passed through and caller filters are preserved."""
    extra = {"field": "dataset", "idList": ["abc"]}
    body = beastmode_routes.generate_beastmode_body(
        name="Choose metric", filters=[extra]
    )
    assert body["name"] == "Choose metric"
    assert extra in body["filters"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_search_variables_uses_variable_filter(mock_auth):
    """search_variables posts functions/search with the `variable` filter."""
    with patch(
        "domolibrary.routes.beastmode.gd.looper", new_callable=AsyncMock
    ) as mock_looper:
        mock_looper.return_value = make_success_response([{"id": "100", "name": "V"}])
        await beastmode_routes.search_variables(auth=mock_auth)

    body = mock_looper.call_args.kwargs["body"]
    assert {"field": "variable"} in body["filters"]
    assert {"field": "notvariable"} not in body["filters"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_domo_variables_search_returns_typed_objects(mock_auth):
    """DomoVariables.search maps results to DomoVariable instances."""
    payload = [
        {"id": "100", "name": "Choose metric", "dataType": "STRING", "global": True},
        {
            "id": "134",
            "name": "Advertising % off",
            "dataType": "DOUBLE",
            "global": False,
        },
    ]
    with patch(
        "domolibrary.routes.beastmode.search_variables", new_callable=AsyncMock
    ) as mock_search:
        mock_search.return_value = make_success_response(payload)
        result = await DomoVariables(auth=mock_auth).search()

    assert [type(v) for v in result] == [DomoVariable, DomoVariable]
    assert result[0].id == "100"
    assert result[0].name == "Choose metric"
    assert result[0].data_type == "STRING"
    assert result[0].is_global is True
    assert result[1].data_type == "DOUBLE"


@pytest.mark.unit
def test_domo_variable_from_dict_maps_fields(mock_auth):
    obj = {
        "id": "70",
        "name": "End Date 2",
        "dataType": "DATE",
        "global": True,
        "locked": False,
        "legacyId": "leg-70",
    }
    v = DomoVariable.from_dict(auth=mock_auth, obj=obj)
    assert v.id == "70"
    assert v.name == "End Date 2"
    assert v.data_type == "DATE"
    assert v.is_global is True
    assert v.legacy_id == "leg-70"
