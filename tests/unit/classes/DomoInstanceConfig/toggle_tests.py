"""Unit tests for DomoToggle.get() (an Instance setting built from auth).

Routes are mocked at the route-function boundary.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.toggle import (
    DomoToggle,
    Toggle_InstantiationError,
)
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import sandbox as sandbox_routes
from domolibrary.routes.instance_config import toggle as toggle_routes


def _enabled(is_enabled: bool) -> ResponseGetData:
    return ResponseGetData(
        status=200, response={"is_enabled": is_enabled}, is_success=True
    )


@pytest.fixture
def auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


def _patch_routes(**states: bool):
    """Patch every toggle read route; ``states`` maps route name to its enabled flag."""
    return (
        patch.object(
            toggle_routes,
            "get_is_invite_social_users_enabled",
            AsyncMock(return_value=_enabled(states["social"])),
        ),
        patch.object(
            toggle_routes,
            "get_is_user_invite_notifications_enabled",
            AsyncMock(return_value=_enabled(states["notifications"])),
        ),
        patch.object(
            toggle_routes,
            "get_is_weekly_digest_enabled",
            AsyncMock(return_value=_enabled(states["digest"])),
        ),
        patch.object(
            toggle_routes,
            "get_is_left_nav_enabled",
            AsyncMock(return_value=_enabled(states["left_nav"])),
        ),
        patch.object(
            sandbox_routes,
            "get_is_allow_same_instance_promotion_enabled",
            AsyncMock(return_value=_enabled(states["sandbox"])),
        ),
    )


async def test_get_fills_every_toggle_and_returns_self(auth):
    toggle = DomoToggle(auth=auth, customer_id="cust-1")
    patches = _patch_routes(
        social=True, notifications=False, digest=True, left_nav=False, sandbox=True
    )

    with patches[0], patches[1], patches[2], patches[3], patches[4]:
        result = await toggle.get()

    assert result is toggle
    assert toggle.is_invite_social_users_enabled is True
    assert toggle.is_user_invite_notifications_enabled is False
    assert toggle.is_weekly_digest_enabled is True
    assert toggle.is_left_nav_enabled is False
    assert toggle.is_sandbox_same_instance_promotion_enabled is True


async def test_get_overwrites_previously_loaded_state(auth):
    toggle = DomoToggle(
        auth=auth,
        customer_id="cust-1",
        is_weekly_digest_enabled=True,
        is_left_nav_enabled=True,
    )
    patches = _patch_routes(
        social=False, notifications=False, digest=False, left_nav=False, sandbox=False
    )

    with patches[0], patches[1], patches[2], patches[3], patches[4]:
        await toggle.get()

    assert toggle.is_weekly_digest_enabled is False
    assert toggle.is_left_nav_enabled is False


async def test_get_lets_a_route_failure_bubble_up(auth):
    toggle = DomoToggle(auth=auth, customer_id="cust-1")
    failing = ResponseGetData(status=500, response="boom", is_success=False)
    patches = _patch_routes(
        social=True, notifications=True, digest=True, left_nav=True, sandbox=True
    )

    with (
        patches[0],
        patches[1],
        patches[3],
        patches[4],
        patch.object(
            toggle_routes,
            "get_is_weekly_digest_enabled",
            AsyncMock(side_effect=toggle_routes.Config_GET_Error(res=failing)),
        ),
        pytest.raises(toggle_routes.Config_GET_Error),
    ):
        await toggle.get()


async def test_get_with_token_auth_and_no_customer_id_raises_named_error(auth):
    toggle = DomoToggle(auth=auth)

    with pytest.raises(Toggle_InstantiationError):
        await toggle.get()
