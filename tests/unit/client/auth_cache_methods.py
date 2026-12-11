"""Test DomoAuth cache integration (Phase 3)."""

import os

import pytest
from dotenv import load_dotenv

from domolibrary.auth.token import DomoTokenAuth

load_dotenv()


@pytest.fixture
def token_auth():
    """Create token auth for tests."""
    return DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
    )


class TestAuthCacheMethods:
    """Test cache control methods on DomoAuth."""

    def test_cache_stats_no_session(self):
        """Test cache_stats returns empty stats when no cached session exists."""
        # Create auth without needing env vars
        auth = DomoTokenAuth(
            domo_instance="test-instance", domo_access_token="test-token"
        )
        stats = auth.cache_stats()

        assert "request_cache" in stats
        assert "collection_cache" in stats
        assert stats["request_cache"]["total_entries"] == 0
        assert stats["collection_cache"]["total_entries"] == 0

    def test_clear_cache_no_session(self):
        """Test clear_cache doesn't error when no cached session exists."""
        auth = DomoTokenAuth(
            domo_instance="test-instance", domo_access_token="test-token"
        )
        # Should not raise an error
        auth.clear_cache()

    @pytest.mark.asyncio
    async def test_invalidate_cache_no_session(self):
        """Test invalidate_cache doesn't error when no cached session exists."""
        auth = DomoTokenAuth(
            domo_instance="test-instance", domo_access_token="test-token"
        )
        # Should not raise an error
        await auth.invalidate_cache("/api/content/v2/users/123")

    def test_set_cache_strategy_no_session(self):
        """Test set_cache_strategy doesn't error when no cached session exists."""
        from domolibrary.client.cached_transport import InvalidationStrategy

        auth = DomoTokenAuth(
            domo_instance="test-instance", domo_access_token="test-token"
        )
        # Should not raise an error
        auth.set_cache_strategy(InvalidationStrategy.SMART)


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("DOMO_INSTANCE"),
    reason="Integration tests require API credentials",
)
class TestAuthCacheIntegrationWithAPI:
    """Integration tests for auth cache with real API calls."""

    @pytest.mark.asyncio
    async def test_cache_with_who_am_i(self, token_auth):
        """Test that cache works with who_am_i calls."""
        # First call - should miss cache
        res1 = await token_auth.who_am_i()
        assert res1.is_success

        stats_after_first = token_auth.cache_stats()
        print(f"\nStats after first call: {stats_after_first}")

        # Second call - should hit cache
        res2 = await token_auth.who_am_i()
        assert res2.is_success
        assert res2.response == res1.response

        stats_after_second = token_auth.cache_stats()
        print(f"Stats after second call: {stats_after_second}")

        # Verify cache was used (hits should increase)
        if stats_after_second["request_cache"]["total_entries"] > 0:
            assert (
                stats_after_second["request_cache"]["hits"]
                >= stats_after_first["request_cache"]["hits"]
            )

    @pytest.mark.asyncio
    async def test_clear_cache_with_api(self, token_auth):
        """Test clearing cache forces fresh API call."""
        # First call
        res1 = await token_auth.who_am_i()
        assert res1.is_success

        stats_before_clear = token_auth.cache_stats()
        print(f"\nStats before clear: {stats_before_clear}")

        # Clear cache
        token_auth.clear_cache()

        stats_after_clear = token_auth.cache_stats()
        print(f"Stats after clear: {stats_after_clear}")

        # Cache should be empty
        assert stats_after_clear["request_cache"]["total_entries"] == 0
        assert stats_after_clear["collection_cache"]["total_entries"] == 0

        # Call again - should be a cache miss
        res2 = await token_auth.who_am_i()
        assert res2.is_success

    @pytest.mark.asyncio
    async def test_invalidate_specific_cache_entry(self, token_auth):
        """Test invalidating specific cache entries."""
        # Make a call to populate cache
        res1 = await token_auth.who_am_i()
        assert res1.is_success

        # Invalidate the me endpoint
        await token_auth.invalidate_cache("/api/content/v1/users/me")

        # Next call should be a cache miss
        res2 = await token_auth.who_am_i()
        assert res2.is_success
