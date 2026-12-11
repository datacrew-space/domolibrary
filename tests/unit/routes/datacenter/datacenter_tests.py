r"""
Test file for datacenter routes.
Tests datacenter search filter generation and utility functions.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import datacenter as datacenter_routes
from domolibrary.routes.datacenter import core as datacenter_routes_core

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test generating datacenter search filter."""
    filter_obj = datacenter_routes_core.generate_search_datacenter_filter(
        field=datacenter_routes_core.Datacenter_Filter_Field_Enum.CERTIFICATION,
        value=datacenter_routes_core.Datacenter_Filter_Field_Certification_Enum.CERTIFIED,
    )

    assert isinstance(filter_obj, dict)
    assert filter_obj["field"] == "certification.state"
    assert filter_obj["value"] == "CERTIFIED"
    assert filter_obj["filterType"] == "term"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test generating datacenter search term filter."""
    filter_obj = datacenter_routes_core.generate_search_datacenter_filter_search_term(
        "hello world*"
    )

    assert isinstance(filter_obj, dict)
    assert filter_obj["field"] == "name_sort"
    assert filter_obj["filterType"] == "wildcard"
    assert filter_obj["query"] == "hello world*"
