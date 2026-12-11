r"""
Test file for DomoRepository (Sandbox) class.
Tests repository/sandbox retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoSandbox.core import DomoRepository
from domolibrary.client.context import RouteContext
from domolibrary.routes.sandbox import Sandbox_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_REPOSITORY_ID = os.environ.get("REPOSITORY_ID_1")


@pytest.mark.asyncio
async def test_repository_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of repository by ID."""
    if not TEST_REPOSITORY_ID:
        pytest.skip("REPOSITORY_ID_1 not set in environment")

    repository = await DomoRepository.get_by_id(
        auth=token_auth,
        repository_id=TEST_REPOSITORY_ID,
    )

    assert repository is not None
    assert isinstance(repository, DomoRepository)
    assert repository.id == TEST_REPOSITORY_ID


@pytest.mark.asyncio
async def test_repository_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_REPOSITORY_ID:
        pytest.skip("REPOSITORY_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    repository = await DomoRepository.get_by_id(
        auth=token_auth,
        repository_id=TEST_REPOSITORY_ID,
        context=context,
    )

    assert repository is not None


@pytest.mark.asyncio
async def test_repository_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_REPOSITORY_ID:
        pytest.skip("REPOSITORY_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    repository1 = await DomoRepository.get_by_id(
        auth=token_auth,
        repository_id=TEST_REPOSITORY_ID,
        context=context1,
    )

    repository2 = await DomoRepository.get_by_id(
        auth=token_auth,
        repository_id=TEST_REPOSITORY_ID,
        context=context1,
    )

    assert repository1.id == repository2.id


@pytest.mark.asyncio
async def test_repository_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Sandbox_GET_Error):
        await DomoRepository.get_by_id(
            auth=token_auth,
            repository_id="invalid-repository-id-12345",
        )
