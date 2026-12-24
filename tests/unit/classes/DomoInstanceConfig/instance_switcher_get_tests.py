"""Unit tests for InstanceSwitcher.get() (an Instance setting built from auth).

Kept apart from ``instance_switcher_tests.py``, which needs live credentials at import.
Routes are mocked at the route-function boundary.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.instance_switcher import (
    InstanceSwitcher,
    InstanceSwitcher_Mapping,
)
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.instance_config import instance_switcher as switcher_routes


def _ok(payload) -> ResponseGetData:
    return ResponseGetData(status=200, response=payload, is_success=True)


@pytest.fixture
def auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


async def test_get_fills_mappings_and_returns_self(auth):
    payload = [
        {"userAttribute": "region", "instance": "emea.domo.com"},
        {"userAttribute": "team", "instance": "sales.domo.com"},
    ]
    switcher = InstanceSwitcher(auth=auth)

    with patch.object(
        switcher_routes,
        "get_instance_switcher_mapping",
        AsyncMock(return_value=_ok(payload)),
    ):
        result = await switcher.get()

    assert result is switcher
    assert switcher.domo_instance_switcher_mapping == [
        InstanceSwitcher_Mapping(user_attribute="region", target_instance="emea"),
        InstanceSwitcher_Mapping(user_attribute="team", target_instance="sales"),
    ]


async def test_get_replaces_mappings_removed_since_the_last_get(auth):
    switcher = InstanceSwitcher(
        auth=auth,
        domo_instance_switcher_mapping=[
            InstanceSwitcher_Mapping(user_attribute="old", target_instance="gone")
        ],
    )

    with patch.object(
        switcher_routes,
        "get_instance_switcher_mapping",
        AsyncMock(
            return_value=_ok([{"userAttribute": "region", "instance": "emea.domo.com"}])
        ),
    ):
        await switcher.get()

    assert switcher.domo_instance_switcher_mapping == [
        InstanceSwitcher_Mapping(user_attribute="region", target_instance="emea")
    ]


async def test_get_lets_a_route_failure_bubble_up(auth):
    switcher = InstanceSwitcher(auth=auth)
    failing = ResponseGetData(status=500, response="boom", is_success=False)

    with (
        patch.object(
            switcher_routes,
            "get_instance_switcher_mapping",
            AsyncMock(
                side_effect=switcher_routes.InstanceSwitcher_GET_Error(res=failing)
            ),
        ),
        pytest.raises(switcher_routes.InstanceSwitcher_GET_Error),
    ):
        await switcher.get()
