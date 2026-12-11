r"""
Test file for DomoPublication class.
Tests publication retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoEverywhere.core import DomoPublication
from domolibrary.client.context import RouteContext
from domolibrary.routes.publish.exceptions import GET_Publish_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_PUBLICATION_ID = os.environ.get("PUBLICATION_ID_1")


@pytest.mark.asyncio
async def test_publication_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of publication by ID."""
    if not TEST_PUBLICATION_ID:
        pytest.skip("PUBLICATION_ID_1 not set in environment")

    publication = await DomoPublication.get_by_id(
        auth=token_auth,
        publication_id=TEST_PUBLICATION_ID,
    )

    assert publication is not None
    assert isinstance(publication, DomoPublication)
    assert publication.id == TEST_PUBLICATION_ID


@pytest.mark.asyncio
async def test_publication_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_PUBLICATION_ID:
        pytest.skip("PUBLICATION_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    publication = await DomoPublication.get_by_id(
        auth=token_auth,
        publication_id=TEST_PUBLICATION_ID,
        context=context,
    )

    assert publication is not None


@pytest.mark.asyncio
async def test_publication_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_PUBLICATION_ID:
        pytest.skip("PUBLICATION_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    publication1 = await DomoPublication.get_by_id(
        auth=token_auth,
        publication_id=TEST_PUBLICATION_ID,
        context=context1,
    )

    publication2 = await DomoPublication.get_by_id(
        auth=token_auth,
        publication_id=TEST_PUBLICATION_ID,
        context=context1,
    )

    assert publication1.id == publication2.id


@pytest.mark.asyncio
async def test_publication_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(GET_Publish_Error):
        await DomoPublication.get_by_id(
            auth=token_auth,
            publication_id="invalid-publication-id-12345",
        )
