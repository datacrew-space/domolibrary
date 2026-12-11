r"""
Test file for DomoEntity legacy functionality.
Tests entity creation and basic functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_token_auth_creation():
    """Test that DomoTokenAuth can be created from environment variables."""
    parent_instance = os.environ.get("DOMO_PARENT_INSTANCE")
    parent_token = os.environ.get("DOMO_PARENT_ACCESS_TOKEN")
    child_instance = os.environ.get("DOMO_CHILD_INSTANCE")
    child_token = os.environ.get("DOMO_CHILD_ACCESS_TOKEN")

    if parent_instance and parent_token:
        parent_auth = dmda_token.DomoTokenAuth(
            domo_instance=parent_instance, domo_access_token=parent_token
        )
        assert parent_auth.domo_instance == parent_instance

    if child_instance and child_token:
        child_auth = dmda_token.DomoTokenAuth(
            domo_instance=child_instance, domo_access_token=child_token
        )
        assert child_auth.domo_instance == child_instance


@pytest.mark.unit
@pytest.mark.asyncio
async def test_domo_enum_functionality():
    """Test that DomoEnum can be used to create enum classes."""
    from enum import Enum

    from domolibrary.base.base import DomoEnumMixin

    # Use DomoEnumMixin with Enum (not DomoEnum directly)
    class TestEnum(DomoEnumMixin, Enum):
        default = "default"
        value1 = "value1"
        value2 = "value2"
        value3 = "value3"

    # Test enum value retrieval using get() method from DomoEnumMixin
    result = TestEnum.get("abc")
    # get() should return None or default for invalid values
    assert result is None or result == TestEnum.default  # Accept either behavior

    # Test valid enum values
    assert TestEnum.get("default") == TestEnum.default
    assert TestEnum.get("value1") == TestEnum.value1
