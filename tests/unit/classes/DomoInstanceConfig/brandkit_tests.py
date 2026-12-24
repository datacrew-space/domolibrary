"""Unit tests for DomoBrandKit.get() (an Instance setting built from auth).

Routes are mocked at the route-function boundary.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.brandkit import ColorPalette, DomoBrandKit
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import brandkit as brandkit_routes


def _palette_payload(palette_id: str, name: str) -> dict:
    return {
        "id": palette_id,
        "name": name,
        "colorRanges": [
            {"name": "Blues", "values": ["#E7F3FB", "#0B5394"], "keyColors": []}
        ],
    }


@pytest.fixture
def auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


async def test_get_fills_palettes_keyed_by_id_and_returns_self(auth):
    payload = [_palette_payload("pal-1", "Brand"), _palette_payload("pal-2", "Alt")]
    brand_kit = DomoBrandKit(auth=auth)

    with patch.object(
        brandkit_routes,
        "list_color_palettes",
        AsyncMock(
            return_value=ResponseGetData(status=200, response=payload, is_success=True)
        ),
    ):
        result = await brand_kit.get()

    assert result is brand_kit
    assert list(brand_kit.palettes) == ["pal-1", "pal-2"]
    palette = brand_kit.palettes["pal-1"]
    assert isinstance(palette, ColorPalette)
    assert palette.name == "Brand"
    assert palette.palette_id == "pal-1"
    assert palette.color_ranges[0].values == ["#E7F3FB", "#0B5394"]


async def test_get_drops_palettes_deleted_since_the_last_get(auth):
    brand_kit = DomoBrandKit(auth=auth)
    brand_kit.palettes["stale"] = ColorPalette(name="Stale", palette_id="stale")

    with patch.object(
        brandkit_routes,
        "list_color_palettes",
        AsyncMock(
            return_value=ResponseGetData(
                status=200,
                response=[_palette_payload("pal-1", "Brand")],
                is_success=True,
            )
        ),
    ):
        await brand_kit.get()

    assert list(brand_kit.palettes) == ["pal-1"]


async def test_get_lets_a_route_failure_bubble_up(auth):
    brand_kit = DomoBrandKit(auth=auth)
    failing = ResponseGetData(status=500, response="boom", is_success=False)

    with (
        patch.object(
            brandkit_routes,
            "list_color_palettes",
            AsyncMock(side_effect=brandkit_routes.BrandKit_GET_Error(res=failing)),
        ),
        pytest.raises(brandkit_routes.BrandKit_GET_Error),
    ):
        await brand_kit.get()


async def test_get_pages_through_every_palette(auth):
    page_size = 2
    pages = {
        0: [_palette_payload("pal-1", "A"), _palette_payload("pal-2", "B")],
        2: [_palette_payload("pal-3", "C")],
    }

    async def fake_list(auth, limit, offset, **kwargs):
        return ResponseGetData(status=200, response=pages[offset], is_success=True)

    brand_kit = DomoBrandKit(auth=auth)

    with patch.object(brandkit_routes, "list_color_palettes", fake_list):
        await brand_kit.get(page_size=page_size)

    assert list(brand_kit.palettes) == ["pal-1", "pal-2", "pal-3"]


async def test_get_rejects_a_non_list_response_with_a_named_error(auth):
    brand_kit = DomoBrandKit(auth=auth)

    with (
        patch.object(
            brandkit_routes,
            "list_color_palettes",
            AsyncMock(
                return_value=ResponseGetData(
                    status=200, response={"unexpected": []}, is_success=True
                )
            ),
        ),
        pytest.raises(brandkit_routes.BrandKit_GET_Error),
    ):
        await brand_kit.get()
