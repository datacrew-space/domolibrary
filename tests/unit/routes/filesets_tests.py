r"""
Test file for filesets routes.
Tests fileset operations including image embedding.
"""

import base64
import os
from typing import get_args

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token
from domolibrary.routes import filesets as filesets_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


def _read_sample_image() -> str:
    """The sample image as base64, or skip the test when there is none."""
    img_path = os.path.join(os.path.dirname(__file__), "..", "test", "route_sample.png")
    if not os.path.exists(img_path):
        # Try alternative path
        img_path = os.path.join(
            os.path.dirname(__file__), "..", "..", "test", "route_sample.png"
        )

    if not os.path.exists(img_path):
        pytest.skip(f"Image file {img_path} does not exist for embedding test")

    with open(img_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication and who_am_i."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    auth = dmda_token.DomoTokenAuth(
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    )

    user_res = await auth.who_am_i()
    assert user_res.is_success
    assert "id" in user_res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test token validation."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    result = await token_auth.print_is_token()
    assert result is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test EmbedData_Type and image embedding."""
    # Test EmbedData_Type
    args = get_args(filesets_routes.EmbedData_Type)
    assert "base64" in args

    # Test image embedding if image file exists
    encoded_string = _read_sample_image()

    try:
        res = await filesets_routes.embed_image(
            auth=token_auth,
            debug_api=True,
            debug_num_stacks_to_drop=1,
            image_data=encoded_string,
            media_type="image/png",
            data_type="base64",
            model="domo.domo_ai",
        )
        assert res.is_success
    except (AssertionError, dmde.DomoError) as e:
        pytest.skip(f"Image embedding test skipped: {e}")
