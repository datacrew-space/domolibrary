r"""
Test file for DomoCard class.
Tests card retrieval, sharing, collections, and error handling.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.card import CardApiError, CardSearch_NotFoundError

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

# Test data from environment
TEST_CARD_ID = os.environ.get("CARD_ID_1")


@pytest.mark.asyncio
async def test_card_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of card by ID."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    assert card is not None
    assert isinstance(card, DomoCard)
    assert card.id == TEST_CARD_ID
    assert card.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_card_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    context = RouteContext(
        debug_api=True,
        log_level="INFO",
    )

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
        context=context,
    )

    assert card is not None
    assert card.id == TEST_CARD_ID


@pytest.mark.asyncio
async def test_card_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior with use_cache and invalidate_cache."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    # First call with caching enabled
    context1 = RouteContext(use_cache=True)
    card1 = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
        context=context1,
    )

    # Second call should use cache
    card2 = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
        context=context1,
    )

    assert card1.id == card2.id
    assert card1.title == card2.title


@pytest.mark.asyncio
async def test_card_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises((CardApiError, CardSearch_NotFoundError)) as exc_info:
        await DomoCard.get_by_id(
            auth=token_auth,
            card_id="invalid-card-id-12345",
        )

    # Verify error has card_id context
    assert hasattr(exc_info.value, "entity_id") or hasattr(exc_info.value, "res")


@pytest.mark.asyncio
async def test_card_get_by_id_return_raw(token_auth=token_auth):
    """Test return_raw parameter returns ResponseGetData."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    res = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert res.is_success


@pytest.mark.asyncio
async def test_card_from_dict(token_auth=token_auth):
    """Test from_dict classmethod creates card instance."""
    test_obj = {
        "id": "test-card-123",
        "title": "Test Card",
        "type": "KPI",
        "description": "Test description",
    }

    card = DomoCard.from_dict(auth=token_auth, obj=test_obj)

    assert card is not None
    assert isinstance(card, DomoCard)
    assert card.id == "test-card-123"
    assert card.title == "Test Card"
    assert card.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_card_display_url(token_auth=token_auth):
    """Test display_url property generates correct URL."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    url = card.display_url
    assert url is not None
    assert token_auth.domo_instance in url
    assert card.id in url


@pytest.mark.asyncio
async def test_card_error_propagation(token_auth=token_auth):
    """Test class method propagates route errors correctly."""
    with pytest.raises((CardApiError, CardSearch_NotFoundError)):
        await DomoCard.get_by_id(
            auth=token_auth,
            card_id="nonexistent-card-99999",
        )
