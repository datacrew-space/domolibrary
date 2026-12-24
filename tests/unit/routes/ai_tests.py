r"""
Test file for AI routes.
Tests LLM text generation, summarization, and dataset AI readiness functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import ai as ai_routes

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
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test LLM text generation."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await ai_routes.llm_generate_text(
        text_input="why is the sky blue", auth=token_auth
    )
    assert res.is_success
    assert "output" in res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test LLM text summarization."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await ai_routes.llm_summarize_text(
        "it is 50 degrees in seoul.  we decided to run for the hills.  curiously the windchill is relatively low",
        auth=token_auth,
    )
    assert res.is_success
    assert "output" in res.response or "ouptput" in res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test getting dataset AI readiness."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataset_id = os.environ.get("DATASET_ID_1", "0a73bb9a-efc9-4101-9c09-93b0bc99475c")

    res = await ai_routes.get_dataset_ai_readiness(
        auth=token_auth,
        dataset_id=dataset_id,
        debug_api=False,
    )

    assert res.is_success
    assert isinstance(res.response, list)
    if len(res.response) > 0:
        assert "dataDictionary" in res.response[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test updating dataset AI readiness."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataset_id = os.environ.get("DATASET_ID_1", "0a73bb9a-efc9-4101-9c09-93b0bc99475c")

    # First get the current readiness
    res = await ai_routes.get_dataset_ai_readiness(
        auth=token_auth,
        dataset_id=dataset_id,
        debug_api=False,
    )

    if not res.is_success or not res.response:
        pytest.skip(f"Could not retrieve AI readiness for dataset {dataset_id}")

    data_dictionary = res.response[0].get("dataDictionary")
    if not data_dictionary:
        pytest.skip("No dataDictionary found in response")

    # Update the readiness
    update_res = await ai_routes.update_dataset_ai_readiness(
        auth=token_auth,
        dataset_id=dataset_id,
        body=data_dictionary,
        debug_api=False,
    )

    assert update_res.is_success
