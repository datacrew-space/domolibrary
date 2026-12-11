r"""
Test file for DictDot utility class.
Tests dictionary to object conversion functionality.
"""

import os

import domolibrary.auth as dmda
import pytest
from domolibrary.utils.DictDot import DictDot, split_str_to_obj
from dotenv import load_dotenv

load_dotenv()

# Setup authentication for tests
token_auth = dmda.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test DictDot basic functionality."""
    foo = {
        "name": "my object",
        "description": "please convert me",
        "type": "a good old fashioned dictionary",
    }

    dd = DictDot(foo)

    assert dd.name == "my object"
    assert dd.description == "please convert me"
    assert dd.type == "a good old fashioned dictionary"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test split_str_to_obj function."""
    dd = split_str_to_obj(
        piped_str="test_instance|myemail|sample_password",
        key_ls=["domo_instance", "domo_username", "domo_password"],
    )

    assert dd.domo_instance == "test_instance"
    assert dd.domo_username == "myemail"
    assert dd.domo_password == "sample_password"
