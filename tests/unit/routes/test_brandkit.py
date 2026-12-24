r"""
Test file for Brand Kit routes.
Tests color palette creation, activation, retrieval, and deletion.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import brandkit as brandkit_routes

load_dotenv()


@pytest.fixture
def token_auth():
    """Build auth from environment for integration tests."""
    domo_instance = os.environ.get("DOMO_INSTANCE", "")
    domo_access_token = os.environ.get("DOMO_ACCESS_TOKEN", "")
    if not domo_instance or not domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    return dmda_token.DomoTokenAuth(
        domo_instance=domo_instance,
        domo_access_token=domo_access_token,
    )


# Sample palette configuration for testing
SAMPLE_PALETTE_CONFIG = {
    "settings": {
        "useOnlyDefinedColors": False,
        "useGradientsForMeasures": False,
        "useSameColorForSameDimension": False,
    },
    "colorRanges": [
        {"minValue": -100, "maxValue": -1, "color": "#FF0000"},
        {"minValue": 0, "maxValue": 100, "color": "#00FF00"},
    ],
    "colorRules": {
        "useRangeColors": False,
        "useNamedColors": True,
    },
    "selector": {
        "type": "default",
        "useCustomOrder": False,
    },
    "gradients": {
        "positive": ["#FFFFFF", "#00FF00"],
        "negative": ["#FFFFFF", "#FF0000"],
    },
    "lineColors": [
        "#003087",
        "#E20010",
        "#30D5C8",
        "#FFB400",
        "#8E2698",
        "#006837",
        "#FF6A00",
        "#0077C8",
    ],
    "popColors": [
        "#FFB400",
        "#E20010",
    ],
    "nameColorMap": {
        "Revenue": "#003087",
        "Cost": "#E20010",
        "Profit": "#006837",
    },
}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_auth_creation():
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )
    assert auth.domo_instance is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_list_color_palettes(token_auth):
    """Test listing all color palettes."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await brandkit_routes.list_color_palettes(auth=token_auth)
    assert res.is_success
    assert isinstance(res.response, (list, dict))


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_color_palette(token_auth):
    """Test creating a new color palette."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await brandkit_routes.create_color_palette(
        auth=token_auth,
        name="Test Palette - Auto Generated",
        palette_config=SAMPLE_PALETTE_CONFIG,
    )
    assert res.is_success
    assert "id" in res.response
    return res.response["id"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_and_activate_palette(token_auth):
    """Test creating a palette and setting it as active."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Create palette
    create_res = await brandkit_routes.create_color_palette(
        auth=token_auth,
        name="Test Active Palette",
        palette_config=SAMPLE_PALETTE_CONFIG,
    )
    assert create_res.is_success
    palette_id = create_res.response["id"]

    # Set as active
    activate_res = await brandkit_routes.set_active_color_palette(
        auth=token_auth, palette_id=palette_id
    )
    assert activate_res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_color_palette_by_id(token_auth):
    """Test retrieving a color palette by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First create a palette to retrieve
    create_res = await brandkit_routes.create_color_palette(
        auth=token_auth,
        name="Test Get Palette",
        palette_config=SAMPLE_PALETTE_CONFIG,
    )
    if not create_res.is_success:
        pytest.skip("Could not create palette for retrieval test")

    palette_id = create_res.response["id"]

    # Now retrieve it
    get_res = await brandkit_routes.get_color_palette_by_id(
        auth=token_auth, palette_id=palette_id
    )
    assert get_res.is_success
    assert get_res.response["id"] == palette_id


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_color_palette(token_auth):
    """Test deleting a color palette."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First create a palette to delete
    create_res = await brandkit_routes.create_color_palette(
        auth=token_auth,
        name="Test Delete Palette",
        palette_config=SAMPLE_PALETTE_CONFIG,
    )
    if not create_res.is_success:
        pytest.skip("Could not create palette for deletion test")

    palette_id = create_res.response["id"]

    # Now delete it
    delete_res = await brandkit_routes.delete_color_palette(
        auth=token_auth, palette_id=palette_id
    )
    assert delete_res.is_success


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_palette_missing_keys():
    """Test that creating a palette with missing required keys raises ValueError."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )

    # Create incomplete palette config
    incomplete_config = {
        "settings": {},
        "colorRanges": [],
        # Missing required keys
    }

    with pytest.raises(ValueError) as exc_info:
        await brandkit_routes.create_color_palette(
            auth=auth,
            name="Invalid Palette",
            palette_config=incomplete_config,
        )

    assert "missing required keys" in str(exc_info.value)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_return_raw_flag(token_auth):
    """Test that return_raw=True returns ResponseGetData object."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await brandkit_routes.list_color_palettes(auth=token_auth, return_raw=True)

    # Should return ResponseGetData, not raise exception
    assert hasattr(res, "is_success")
    assert hasattr(res, "response")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_palette_lifecycle(token_auth=token_auth):
    """Test complete palette lifecycle: create -> get -> activate -> delete."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Step 1: Create
    create_res = await brandkit_routes.create_color_palette(
        auth=token_auth,
        name="Test Lifecycle Palette",
        palette_config=SAMPLE_PALETTE_CONFIG,
    )
    assert create_res.is_success
    palette_id = create_res.response["id"]

    # Step 2: Get
    get_res = await brandkit_routes.get_color_palette_by_id(
        auth=token_auth, palette_id=palette_id
    )
    assert get_res.is_success
    assert get_res.response["name"] == "Test Lifecycle Palette"

    # Step 3: Activate
    activate_res = await brandkit_routes.set_active_color_palette(
        auth=token_auth, palette_id=palette_id
    )
    assert activate_res.is_success

    # Step 4: Delete
    delete_res = await brandkit_routes.delete_color_palette(
        auth=token_auth, palette_id=palette_id
    )
    assert delete_res.is_success
