"""Unit tests for PublishResolver.

Tests subscription discovery and entity resolution across all content types.

Note: PublishResolver now returns raw dicts instead of DomoSubscription instances.
The hydration to DomoSubscription happens in FederationContext.check_if_published().
"""

import types
from unittest.mock import MagicMock

import pytest

from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver
from domolibrary.routes.publish import content as publish_routes_content
from domolibrary.routes.publish import subscriptions as publish_routes_subscriptions


def _fake_response(**kwargs):
    """Create a fake response object."""
    defaults = {"is_success": True, "status": 200, "response": {}}
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


@pytest.fixture
def mock_subscriber_auth():
    """Create a mock subscriber auth object."""
    auth = types.SimpleNamespace()
    auth.domo_instance = "subscriber.domo.com"
    return auth


@pytest.fixture
def mock_publisher_auth():
    """Create a mock publisher auth object."""
    auth = types.SimpleNamespace()
    auth.domo_instance = "publisher.domo.com"
    return auth


@pytest.fixture
def mock_auth_retrieval_fn(mock_publisher_auth):
    """Create a mock auth retrieval function."""
    return MagicMock(return_value=mock_publisher_auth)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_subscription_for_entity_card(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test subscription discovery for CARD content type."""
    from domolibrary.routes import publish as publish_routes

    # Mock subscription summaries response
    summaries_response = [
        {
            "subscriptionId": "sub-123",
            "publicationId": "pub-456",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    # Mock subscriber content details response
    content_details_response = [
        {
            "contentType": "CARD",
            "publisherObjectId": "pub-card-789",
            "subscriberObjectId": "sub-card-123",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    subscription_data = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="sub-card-123"
    )

    # PublishResolver now returns raw dict, not DomoSubscription
    assert subscription_data is not None
    assert isinstance(subscription_data, dict)
    assert subscription_data.get("subscriptionId") == "sub-123"
    mock_auth_retrieval_fn.assert_called_once_with("publisher.domo.com")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_subscription_for_entity_data_source(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test subscription discovery for DATA_SOURCE content type."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-456",
            "publicationId": "pub-789",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    content_details_response = [
        {
            "contentType": "DATA_SOURCE",
            "publisherObjectId": "pub-dataset-111",
            "subscriberObjectId": "sub-dataset-222",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    subscription_data = await resolver.get_subscription_for_entity(
        entity_type="DATA_SOURCE", subscriber_entity_id="sub-dataset-222"
    )

    assert subscription_data is not None
    assert isinstance(subscription_data, dict)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_subscription_for_entity_page(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test subscription discovery for PAGE content type."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-789",
            "publicationId": "pub-111",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    content_details_response = [
        {
            "contentType": "PAGE",
            "publisherObjectId": "pub-page-333",
            "subscriberObjectId": "sub-page-444",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    subscription_data = await resolver.get_subscription_for_entity(
        entity_type="PAGE", subscriber_entity_id="sub-page-444"
    )

    assert subscription_data is not None
    assert isinstance(subscription_data, dict)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_subscription_for_entity_data_app(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test subscription discovery for DATA_APP content type."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-app",
            "publicationId": "pub-app",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    content_details_response = [
        {
            "contentType": "DATA_APP",
            "publisherObjectId": "pub-app-555",
            "subscriberObjectId": "sub-app-666",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    subscription_data = await resolver.get_subscription_for_entity(
        entity_type="DATA_APP", subscriber_entity_id="sub-app-666"
    )

    assert subscription_data is not None
    assert isinstance(subscription_data, dict)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_subscription_discovery_multiple_subscriptions(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test subscription discovery with multiple subscriptions."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-1",
            "publicationId": "pub-1",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher1.domo.com",
        },
        {
            "subscriptionId": "sub-2",
            "publicationId": "pub-2",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher2.domo.com",
        },
    ]

    # First subscription doesn't have the entity, second one does
    content_details_calls = [
        _fake_response(response=[]),  # First subscription - no match
        _fake_response(
            response=[
                {
                    "contentType": "CARD",
                    "publisherObjectId": "pub-card-1",
                    "subscriberObjectId": "sub-card-123",
                }
            ]
        ),  # Second subscription - match
    ]

    call_count = 0

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        nonlocal call_count
        result = content_details_calls[call_count]
        call_count += 1
        return result

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    # Mock auth retrieval to return different auths for different domains
    def mock_auth_fn(domain):
        auth = types.SimpleNamespace()
        auth.domo_instance = domain
        return auth

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_fn,
    )

    subscription = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="sub-card-123"
    )

    assert subscription is not None
    assert call_count == 2, "Should check both subscriptions"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_id_mapping_string_conversion(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test that ID mapping works with string conversion (numeric IDs)."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-num",
            "publicationId": "pub-num",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    # Test with numeric ID in response (should be converted to string for comparison)
    content_details_response = [
        {
            "contentType": "CARD",
            "publisherObjectId": "pub-card-999",
            "subscriberObjectId": 12345,  # Numeric ID
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    # Pass string ID - should match numeric ID in response
    subscription = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="12345"
    )

    assert subscription is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_error_no_subscriptions_found(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test error when entity is not found in any subscription."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-1",
            "publicationId": "pub-1",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    # Content details don't contain the requested entity
    content_details_response = [
        {
            "contentType": "CARD",
            "publisherObjectId": "pub-card-other",
            "subscriberObjectId": "sub-card-other",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    with pytest.raises(ValueError) as exc_info:
        await resolver.get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="sub-card-123"
        )

    assert "not part of any subscription" in str(exc_info.value)
    assert "CARD" in str(exc_info.value)
    assert "sub-card-123" in str(exc_info.value)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_error_failed_subscription_summaries(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test error when subscription summaries request fails."""
    from domolibrary.routes import publish as publish_routes

    async def fake_get_summaries(*_, **__):
        return _fake_response(is_success=False, response=None)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    with pytest.raises(ValueError) as exc_info:
        await resolver.get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="sub-card-123"
        )

    assert "Failed to retrieve subscriptions" in str(exc_info.value)
    assert "subscriber.domo.com" in str(exc_info.value)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_error_missing_parent_auth_retrieval_fn(mock_subscriber_auth):
    """Test error when parent_auth_retrieval_fn is not provided."""
    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=None,
    )

    with pytest.raises(ValueError) as exc_info:
        await resolver.get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="sub-card-123"
        )

    assert "parent_auth_retrieval_fn is required" in str(exc_info.value)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_max_subscriptions_to_check_limit(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test max_subscriptions_to_check limit."""
    from domolibrary.routes import publish as publish_routes

    # Create 5 subscriptions
    summaries_response = [
        {
            "subscriptionId": f"sub-{i}",
            "publicationId": f"pub-{i}",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
        for i in range(5)
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=[])

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
        max_subscriptions_to_check=2,
    )

    with pytest.raises(ValueError) as exc_info:
        await resolver.get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="sub-card-123"
        )

    assert "after checking 2 subscriptions" in str(exc_info.value)
    assert "max_subscriptions_to_check" in str(exc_info.value)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_async_auth_retrieval_fn(
    monkeypatch, mock_subscriber_auth, mock_publisher_auth
):
    """Test that async auth retrieval function works."""
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-async",
            "publicationId": "pub-async",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        }
    ]

    content_details_response = [
        {
            "contentType": "CARD",
            "publisherObjectId": "pub-card-async",
            "subscriberObjectId": "sub-card-async",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    # Create async auth retrieval function
    async def async_auth_fn(domain):
        return mock_publisher_auth

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=async_auth_fn,
    )

    subscription = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="sub-card-async"
    )

    assert subscription is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_skips_incomplete_subscription_summaries(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test that subscriptions with missing fields are skipped."""
    from domolibrary.routes import publish as publish_routes

    # One complete subscription, one incomplete
    summaries_response = [
        {
            "subscriptionId": "sub-incomplete",
            # Missing publicationId, subscriberDomain, publisherDomain
        },
        {
            "subscriptionId": "sub-complete",
            "publicationId": "pub-complete",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        },
    ]

    content_details_response = [
        {
            "contentType": "CARD",
            "publisherObjectId": "pub-card-complete",
            "subscriberObjectId": "sub-card-complete",
        }
    ]

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        return _fake_response(response=content_details_response)

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
    )

    subscription = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="sub-card-complete"
    )

    assert subscription is not None
    # Should only call get_subscriber_content_details once (for complete subscription)
    # The incomplete one should be skipped


@pytest.mark.unit
@pytest.mark.asyncio
async def test_handles_exception_during_subscription_check(
    monkeypatch, mock_subscriber_auth, mock_auth_retrieval_fn
):
    """Test that DomoErrors during subscription checking are handled gracefully."""
    from domolibrary.base.exceptions import RouteError
    from domolibrary.routes import publish as publish_routes

    summaries_response = [
        {
            "subscriptionId": "sub-error",
            "publicationId": "pub-error",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        },
        {
            "subscriptionId": "sub-success",
            "publicationId": "pub-success",
            "subscriberDomain": "subscriber.domo.com",
            "publisherDomain": "publisher.domo.com",
        },
    ]

    call_count = 0

    async def fake_get_summaries(*_, **__):
        return _fake_response(response=summaries_response)

    async def fake_get_content_details(*_, **__):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # Raise DomoError which will be caught by PublishResolver
            raise RouteError(domo_instance="publisher.domo.com", message="Auth error")
        return _fake_response(
            response=[
                {
                    "contentType": "CARD",
                    "publisherObjectId": "pub-card-success",
                    "subscriberObjectId": "sub-card-success",
                }
            ]
        )

    monkeypatch.setattr(
        publish_routes_subscriptions, "get_subscription_summaries", fake_get_summaries
    )
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        fake_get_content_details,
    )

    resolver = PublishResolver(
        subscriber_auth=mock_subscriber_auth,
        parent_auth_retrieval_fn=mock_auth_retrieval_fn,
        debug_api=False,  # Don't print debug messages
    )

    subscription = await resolver.get_subscription_for_entity(
        entity_type="CARD", subscriber_entity_id="sub-card-success"
    )

    assert subscription is not None
    assert call_count == 2, "Should try both subscriptions despite first error"
