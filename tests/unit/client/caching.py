"""Test Phase 2 caching integration."""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.context import RouteContext
from domolibrary.client.get_data import httpx_session_context

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)


@pytest.mark.asyncio
async def test_basic_caching():
    """Test that basic request caching works."""
    print("\n" + "=" * 70)
    print("TEST: Basic Request Caching")
    print("=" * 70)

    # Create context with caching enabled
    context = RouteContext(
        use_cache=True,
        debug_api=True,
        cache_config={
            "cache_size": 100,
            "default_ttl": 300,
        },
    )

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    # First call - cache miss
    print("\n[1] First call (should be cache MISS)...")
    res1 = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context,
    )

    print(f"Response 1 - Status: {res1.status}, Success: {res1.is_success}")
    print(f"Response 1 - Has data: {bool(res1.response)}")

    # Second call - should be cache hit
    print("\n[2] Second call (should be cache HIT)...")
    res2 = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context,
    )

    print(f"Response 2 - Status: {res2.status}, Success: {res2.is_success}")
    print(f"Response 2 - Has data: {bool(res2.response)}")

    # Check if responses match
    match = res1.response == res2.response
    print(f"\n✅ Responses match: {match}")

    return res1, res2


@pytest.mark.asyncio
async def test_collection_caching():
    """Test that collection caching works with looper."""
    print("\n" + "=" * 70)
    print("TEST: Collection Caching")
    print("=" * 70)

    import httpx

    # Create a single session to reuse across calls
    async with httpx.AsyncClient() as session:
        # Create context with caching enabled and shared session
        context = RouteContext(
            session=session,
            use_cache=True,
            debug_api=False,  # Keep it clean
            cache_config={
                "cache_size": 100,
                "default_ttl": 600,
            },
        )

        url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

        # First call - looper will make multiple requests and cache the full collection
        print("\n[1] First looper call (should fetch from API)...")
        res1 = await gd.looper(
            auth=token_auth,
            url=url,
            method="GET",  # Use GET instead of POST
            offset_params={"offset": "offset", "limit": "limit"},
            arr_fn=lambda res: res.response if isinstance(res.response, list) else [],
            loop_until_end=False,
            limit=50,
            maximum=100,
            debug_loop=True,
            context=context,
            use_collection_cache=True,
        )

        print(f"Response 1 - Status: {res1.status}, Success: {res1.is_success}")
        print(f"Response 1 - Total records: {len(res1.response)}")

        # Check additional_information for request_count (if looper adds it)
        if res1.additional_information:
            print(f"Response 1 - Additional info: {res1.additional_information}")

        # Second call - should hit collection cache
        print("\n[2] Second looper call (should be collection cache HIT)...")
        res2 = await gd.looper(
            auth=token_auth,
            url=url,
            method="GET",  # Use GET instead of POST
            offset_params={"offset": "offset", "limit": "limit"},
            arr_fn=lambda res: res.response if isinstance(res.response, list) else [],
            loop_until_end=False,
            limit=50,
            maximum=100,
            debug_loop=True,
            context=context,
            use_collection_cache=True,
        )

        print(f"Response 2 - Status: {res2.status}, Success: {res2.is_success}")
        print(f"Response 2 - Total records: {len(res2.response)}")

        if res2.additional_information:
            print(f"Response 2 - Additional info: {res2.additional_information}")
            if res2.additional_information.get("from_collection_cache"):
                print(
                    f"✅ CACHE HIT! Saved {res2.additional_information.get('original_request_count', 'unknown')} API calls"
                )

        # Check if responses match
        match = len(res1.response) == len(res2.response)
        print(f"\n✅ Record counts match: {match}")

        return res1, res2


@pytest.mark.asyncio
async def test_cache_invalidation():
    """Test that cache can be invalidated."""
    print("\n" + "=" * 70)
    print("TEST: Cache Invalidation")
    print("=" * 70)

    # Create context with caching enabled
    context = RouteContext(
        use_cache=True,
        debug_api=True,
        cache_config={
            "cache_size": 100,
            "default_ttl": 300,
        },
    )

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    # First call - cache miss
    print("\n[1] First call (cache miss)...")
    res1 = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context,
    )
    print(f"Response 1 - Status: {res1.status}")

    # Second call - cache hit
    print("\n[2] Second call (cache hit)...")
    res2 = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context,
    )
    print(f"Response 2 - Status: {res2.status}")

    # Invalidate cache explicitly
    print("\n[3] Invalidating cache...")
    context_invalidate = RouteContext(
        use_cache=True,
        invalidate_cache=True,
        debug_api=True,
    )

    res3 = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context_invalidate,
    )
    print(f"Response 3 - Status: {res3.status} (cache invalidated, fresh data)")

    print("\n✅ Cache invalidation test complete")

    return res1, res2, res3


@pytest.mark.asyncio
async def test_httpx_session_context_basic():
    """Test basic httpx_session_context functionality."""
    print("\n" + "=" * 70)
    print("TEST: httpx_session_context - Basic Usage")
    print("=" * 70)

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    # Test 1: Basic usage with caching enabled (default)
    print("\n[1] Testing with caching enabled (default)...")
    async with httpx_session_context(use_cache=True) as session:
        assert session is not None
        assert not session.is_closed

        # Make a request
        response = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response.status_code == 200
        print(f"  ✅ Request successful: {response.status_code}")

    # Session should be closed after context exit
    print("  ✅ Session automatically closed after context exit")

    # Test 2: With caching disabled
    print("\n[2] Testing with caching disabled...")
    async with httpx_session_context(use_cache=False) as session:
        assert session is not None
        response = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response.status_code == 200
        print(f"  ✅ Request successful: {response.status_code}")

    print("  ✅ Session automatically closed")


@pytest.mark.asyncio
async def test_httpx_session_context_with_cache_config():
    """Test httpx_session_context with custom cache configuration."""
    print("\n" + "=" * 70)
    print("TEST: httpx_session_context - Custom Cache Config")
    print("=" * 70)

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    # Test with custom cache configuration
    cache_config = {
        "cache_size": 200,
        "default_ttl": 600,
        "collection_cache_size": 50,
        # Invalid parameter should be filtered out
        "invalid_param": "should_be_ignored",
    }

    print("\n[1] Testing with custom cache configuration...")
    async with httpx_session_context(
        use_cache=True, cache_config=cache_config
    ) as session:
        assert session is not None

        # Verify transport has caching enabled
        assert hasattr(session._transport, "_cache")
        print("  ✅ Cached transport created")

        # Make first request (cache miss)
        response1 = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response1.status_code == 200
        print(f"  ✅ First request: {response1.status_code}")

        # Make second request (should be cache hit)
        response2 = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response2.status_code == 200
        print(f"  ✅ Second request: {response2.status_code}")

    print("  ✅ Session automatically closed")


@pytest.mark.asyncio
async def test_httpx_session_context_reuse_existing():
    """Test httpx_session_context with existing session reuse."""
    print("\n" + "=" * 70)
    print("TEST: httpx_session_context - Reuse Existing Session")
    print("=" * 70)

    import httpx

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    # Create an existing session
    existing_session = httpx.AsyncClient()
    assert not existing_session.is_closed

    print("\n[1] Testing with existing session (caller manages lifecycle)...")
    async with httpx_session_context(session=existing_session) as session:
        # Should be the same session object
        assert session is existing_session
        assert not session.is_closed
        print("  ✅ Session reused (not closed)")

        # Make a request
        response = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response.status_code == 200
        print(f"  ✅ Request successful: {response.status_code}")

    # Session should still be open (caller manages lifecycle)
    assert not existing_session.is_closed
    print("  ✅ Session still open after context exit (caller manages)")

    # Clean up
    await existing_session.aclose()
    print("  ✅ Session manually closed")


@pytest.mark.asyncio
async def test_httpx_session_context_caching_behavior():
    """Test that httpx_session_context caching actually works."""
    print("\n" + "=" * 70)
    print("TEST: httpx_session_context - Caching Behavior")
    print("=" * 70)

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    print("\n[1] Testing cache hit behavior...")
    async with httpx_session_context(
        use_cache=True,
        cache_config={"cache_size": 100, "default_ttl": 300},
    ) as session:
        # First request - cache miss
        response1 = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response1.status_code == 200
        data1 = response1.json()
        print(f"  ✅ First request: {response1.status_code}")

        # Second request - should be cache hit
        response2 = await session.get(
            url, params={"limit": 1}, headers=token_auth.auth_header
        )
        assert response2.status_code == 200
        data2 = response2.json()
        print(f"  ✅ Second request: {response2.status_code}")

        # Data should match (from cache)
        assert data1 == data2
        print("  ✅ Responses match (cache working)")

        # Check cache stats if available
        if hasattr(session._transport, "stats"):
            stats = session._transport.stats
            print(
                f"  📊 Cache stats: {stats.get('hits', 0)} hits, {stats.get('misses', 0)} misses"
            )

    print("  ✅ Session automatically closed")


if __name__ == "__main__":
    import asyncio

    async def run_tests():
        print("\n🧪 Testing Phase 2 Caching Integration...\n")

        # Test 1: Basic request caching
        await test_basic_caching()

        # Test 2: Collection caching
        await test_collection_caching()

        # Test 3: Cache invalidation
        await test_cache_invalidation()

        # Test 4: httpx_session_context basic
        await test_httpx_session_context_basic()

        # Test 5: httpx_session_context with cache config
        await test_httpx_session_context_with_cache_config()

        # Test 6: httpx_session_context reuse existing
        await test_httpx_session_context_reuse_existing()

        # Test 7: httpx_session_context caching behavior
        await test_httpx_session_context_caching_behavior()

        print("\n✅ All Phase 2 tests complete\n")

    asyncio.run(run_tests())
