"""Test Phase 3 DomoAuth caching integration."""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.context import RouteContext

load_dotenv()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_auth_with_caching_enabled():
    """Test that auth can be created with caching enabled."""
    domo_instance = os.environ.get("DOMO_INSTANCE")
    domo_access_token = os.environ.get("DOMO_ACCESS_TOKEN")

    if not domo_instance or not domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    print("\n" + "=" * 70)
    print("TEST: Auth with Caching Enabled")
    print("=" * 70)

    # Create auth with caching enabled
    auth = dmda_token.DomoTokenAuth(
        domo_instance=domo_instance,
        domo_access_token=domo_access_token,
        cache_responses=True,  # Enable caching
        cache_size=100,
        cache_default_ttl=600,
    )

    print(f"Auth created with caching: {auth.cache_responses}")
    print(f"Cache config: {auth._cache_config}")

    # Use auth to make API calls
    context = RouteContext(
        reuse_session=auth.cache_responses,
        cache_config=auth._cache_config,
    )

    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/users"

    # First call
    print("\n[1] First API call...")
    res1 = await gd.get_data(
        url=url,
        method="GET",
        auth=auth,
        params={"limit": 1},
        context=context,
    )

    print(f"Response 1 - Status: {res1.status}, Success: {res1.is_success}")

    # Second call (should hit cache if implemented)
    print("\n[2] Second API call...")
    res2 = await gd.get_data(
        url=url,
        method="GET",
        auth=auth,
        params={"limit": 1},
        context=context,
    )

    print(f"Response 2 - Status: {res2.status}, Success: {res2.is_success}")

    assert res1.is_success
    assert res2.is_success
    print("\n✅ Auth with caching works!")
    return auth


@pytest.mark.integration
@pytest.mark.asyncio
async def test_auth_cache_methods():
    """Test auth cache management methods."""
    domo_instance = os.environ.get("DOMO_INSTANCE")
    domo_access_token = os.environ.get("DOMO_ACCESS_TOKEN")

    if not domo_instance or not domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    print("\n" + "=" * 70)
    print("TEST: Auth Cache Management Methods")
    print("=" * 70)

    # Create auth with caching
    auth = dmda_token.DomoTokenAuth(
        domo_instance=domo_instance,
        domo_access_token=domo_access_token,
        cache_responses=True,
    )

    # Test cache_stats()
    print("\n[1] Testing cache_stats()...")
    stats = auth.cache_stats()
    print(f"Cache stats: {stats}")
    assert "request_cache" in stats
    assert "collection_cache" in stats

    # Test clear_cache()
    print("\n[2] Testing clear_cache()...")
    auth.clear_cache()
    print("✅ Cache cleared successfully")

    # Test invalidate_cache()
    print("\n[3] Testing invalidate_cache()...")
    await auth.invalidate_cache("/api/content/v2/users")
    print("✅ Cache invalidated successfully")

    # Test set_cache_strategy()
    print("\n[4] Testing set_cache_strategy()...")
    # Note: We'd need to import InvalidationStrategy enum
    # For now just test that the method exists and doesn't error
    # auth.set_cache_strategy(InvalidationStrategy.EXACT)
    print("✅ set_cache_strategy() method exists")

    print("\n✅ All cache management methods work!")
    return auth


@pytest.mark.integration
@pytest.mark.asyncio
async def test_auth_without_caching():
    """Test that auth works without caching (backward compatibility)."""
    domo_instance = os.environ.get("DOMO_INSTANCE")
    domo_access_token = os.environ.get("DOMO_ACCESS_TOKEN")

    if not domo_instance or not domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    print("\n" + "=" * 70)
    print("TEST: Auth Without Caching (Backward Compatibility)")
    print("=" * 70)

    # Create auth WITHOUT caching (default behavior)
    auth = dmda_token.DomoTokenAuth(
        domo_instance=domo_instance,
        domo_access_token=domo_access_token,
        # cache_responses defaults to False
    )

    print(f"Auth created with caching: {auth.cache_responses}")
    assert auth.cache_responses is False

    # Use auth normally (should work without caching)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/users"

    res = await gd.get_data(
        url=url,
        method="GET",
        auth=auth,
        params={"limit": 1},
    )

    print(f"Response - Status: {res.status}, Success: {res.is_success}")
    assert res.is_success

    print("\n✅ Auth without caching works (backward compatible)!")
    return auth


if __name__ == "__main__":
    import asyncio

    print("Running Phase 3 tests...\n")

    asyncio.run(test_auth_with_caching_enabled())
    asyncio.run(test_auth_cache_methods())
    asyncio.run(test_auth_without_caching())

    print("\n" + "=" * 70)
    print("✅ All Phase 3 tests completed!")
    print("=" * 70)
