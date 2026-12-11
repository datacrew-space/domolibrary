r"""
Test file for DomoDataflow class.
Tests dataflow retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataflow.core import DomoDataflow
from domolibrary.client.context import RouteContext
from domolibrary.routes.dataflow.exceptions import GET_Dataflow_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_DATAFLOW_ID = os.environ.get("DATAFLOW_ID_1")


@pytest.mark.asyncio
async def test_dataflow_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of dataflow by ID."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    assert dataflow is not None
    assert isinstance(dataflow, DomoDataflow)
    assert dataflow.id == TEST_DATAFLOW_ID


@pytest.mark.asyncio
async def test_dataflow_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
        context=context,
    )

    assert dataflow is not None


@pytest.mark.asyncio
async def test_dataflow_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    dataflow1 = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
        context=context1,
    )

    dataflow2 = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
        context=context1,
    )

    assert dataflow1.id == dataflow2.id


@pytest.mark.asyncio
async def test_dataflow_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(GET_Dataflow_Error):
        await DomoDataflow.get_by_id(
            auth=token_auth,
            dataflow_id="invalid-dataflow-id-12345",
        )
