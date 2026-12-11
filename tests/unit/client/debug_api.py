"""Test get_data with debug_api parameter."""

import os

from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)


async def test_debug_api_direct_param():
    """Test that debug_api=True works when passed directly."""
    print("\n" + "=" * 60)
    print("TEST: debug_api=True as direct parameter")
    print("=" * 60)

    # Use correct endpoint
    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    res = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        debug_api=True,  # Should trigger debug output
    )

    print(f"Response status: {res.status}")
    print(f"Response success: {res.is_success}")
    print(f"Response has data: {bool(res.response)}")
    if res.is_success and isinstance(res.response, list):
        print(f"Number of users: {len(res.response)}")

    return res


async def test_debug_api_via_context():
    """Test that debug_api=True works via RouteContext."""
    print("\n" + "=" * 60)
    print("TEST: debug_api=True via RouteContext")
    print("=" * 60)

    from domolibrary.client.context import RouteContext

    context = RouteContext(debug_api=True)

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    res = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        context=context,  # Should trigger debug output
    )

    print(f"Response status: {res.status}")
    print(f"Response success: {res.is_success}")
    print(f"Response has data: {bool(res.response)}")
    if res.is_success and isinstance(res.response, list):
        print(f"Number of users: {len(res.response)}")

    return res


async def test_debug_api_false_explicitly():
    """Test that debug_api=False works (no debug output)."""
    print("\n" + "=" * 60)
    print("TEST: debug_api=False (should be silent)")
    print("=" * 60)

    url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

    res = await gd.get_data(
        url=url,
        method="GET",
        auth=token_auth,
        params={"limit": 1},
        debug_api=False,  # Should NOT trigger debug output
    )

    print(f"Response status: {res.status}")
    print(f"Response success: {res.is_success}")
    print("(No debug output expected)")
    if res.is_success and isinstance(res.response, list):
        print(f"Number of users: {len(res.response)}")

    return res


if __name__ == "__main__":
    import asyncio

    async def run_tests():
        print("\n🧪 Testing debug_api parameter handling...\n")

        # Test 1: Direct parameter
        await test_debug_api_direct_param()

        # Test 2: Via context
        await test_debug_api_via_context()

        # Test 3: Explicitly False
        await test_debug_api_false_explicitly()

        print("\n✅ All tests complete\n")

    asyncio.run(run_tests())
