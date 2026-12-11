"""
Consolidated Client Tests

Tests for domolibrary.client functionality including:
- Authentication
- HTTP caching
- get_data() function
- ResponseGetData class
- Error handling
"""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import TransportError
from domolibrary.client import get_data as gd
from domolibrary.client.context import RouteContext
from domolibrary.client.get_data import (
    GetDataError,
    _response_may_contain_domo_html_block_page,
    get_data_stream,
    looper,
)
from domolibrary.client.response import RequestMetadata, ResponseGetData
from domolibrary.routes import user as user_routes
from domolibrary.routes.user import core as user_routes_core

load_dotenv()


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def token_auth():
    """Create token auth for tests."""
    return dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
    )


# ============================================================================
# Authentication Tests
# ============================================================================


@pytest.mark.integration
class TestAuthentication:
    """Tests for authentication functionality."""

    @pytest.mark.asyncio
    async def test_who_am_i(self, token_auth):
        """Test DomoAuth who_am_i method."""
        res = await token_auth.who_am_i()
        assert res.is_success
        assert res.response is not None


# ============================================================================
# HTTP Caching Tests
# ============================================================================


@pytest.mark.integration
class TestCaching:
    """Tests for HTTP caching functionality."""

    @pytest.mark.asyncio
    async def test_basic_caching(self, token_auth):
        """Test that basic request caching works."""
        # Clear cache first
        token_auth.clear_cache()

        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        # First call - cache miss
        res1 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res1.is_success

        # Get stats after first call
        stats = token_auth.cache_stats()
        first_request_misses = stats["request_cache"]["misses"]

        # Second call - cache hit
        res2 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res2.is_success

        # Verify cache was used
        stats = token_auth.cache_stats()
        assert stats["request_cache"]["hits"] > 0
        assert stats["request_cache"]["misses"] == first_request_misses  # No new misses

    @pytest.mark.asyncio
    async def test_cache_invalidation(self, token_auth):
        """Test that cache invalidation works."""
        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        # Clear cache
        token_auth.clear_cache()

        # First call - cache miss
        res1 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res1.is_success

        # Invalidate cache for this user
        await token_auth.invalidate_cache(f"/v1/users/{user_id}")

        # Next call should be cache miss
        initial_misses = token_auth.cache_stats()["request_cache"]["misses"]
        res2 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res2.is_success

        # Verify cache miss occurred
        stats = token_auth.cache_stats()
        assert stats["request_cache"]["misses"] > initial_misses

    @pytest.mark.asyncio
    async def test_cache_statistics(self, token_auth):
        """Test cache statistics tracking."""
        token_auth.clear_cache()

        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        # Make some requests
        for _ in range(5):
            await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)

        # Get stats
        stats = token_auth.cache_stats()

        # Verify stats structure
        assert "request_cache" in stats
        assert "total_entries" in stats["request_cache"]
        assert "hits" in stats["request_cache"]
        assert "misses" in stats["request_cache"]
        assert "hit_rate" in stats["request_cache"]

        # Verify reasonable values
        assert stats["request_cache"]["hits"] > 0
        assert stats["request_cache"]["hit_rate"] >= 0.0
        assert stats["request_cache"]["hit_rate"] <= 1.0

    @pytest.mark.asyncio
    async def test_clear_cache(self, token_auth):
        """Test clearing cache."""
        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        # Make a request to populate cache
        await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)

        # Clear cache
        token_auth.clear_cache()

        # Verify cache is empty
        stats = token_auth.cache_stats()
        assert stats["request_cache"]["total_entries"] == 0

    @pytest.mark.asyncio
    async def test_pattern_invalidation(self, token_auth):
        """Test pattern-based cache invalidation."""
        user_id_1 = os.environ.get("USER_ID_1")
        user_id_2 = os.environ.get("USER_ID_2", user_id_1)

        if not user_id_1:
            pytest.skip("USER_ID_1 not set")

        token_auth.clear_cache()

        # Load two users
        await user_routes_core.get_by_id(auth=token_auth, user_id=user_id_1)
        await user_routes_core.get_by_id(auth=token_auth, user_id=user_id_2)

        # Clear all user cache
        await token_auth.invalidate_cache("/v1/users/")

        # Both should be cache misses now
        initial_misses = token_auth.cache_stats()["request_cache"]["misses"]
        await user_routes_core.get_by_id(auth=token_auth, user_id=user_id_1)
        await user_routes_core.get_by_id(auth=token_auth, user_id=user_id_2)

        stats = token_auth.cache_stats()
        assert stats["request_cache"]["misses"] == initial_misses + 2


# ============================================================================
# get_data() Tests
# ============================================================================


@pytest.mark.unit
def test_dom_blocked_heuristic_skips_json_with_block_substring_in_payload():
    """Jupyter JSON can embed source that mentions the Domo block-page marker."""
    req = httpx.Request("GET", "https://jupyter.example/api/contents/x.py")
    body = '{"content": "if \\"<title>Domo - Blocked</title>\\" in response.text:\\n    raise\\n"}'
    res = httpx.Response(
        200,
        request=req,
        content=body.encode(),
        headers={"content-type": "application/json"},
    )
    assert _response_may_contain_domo_html_block_page(res) is False


@pytest.mark.unit
def test_dom_blocked_heuristic_skips_json_object_without_json_content_type():
    req = httpx.Request("GET", "https://example.com")
    res = httpx.Response(200, request=req, content=b'{"type":"file"}')
    assert _response_may_contain_domo_html_block_page(res) is False


@pytest.mark.unit
def test_dom_blocked_heuristic_runs_for_html():
    req = httpx.Request("GET", "https://example.com")
    body = "<html><head><title>Domo - Blocked</title></head></html>"
    res = httpx.Response(
        200,
        request=req,
        content=body.encode(),
        headers={"content-type": "text/html; charset=utf-8"},
    )
    assert _response_may_contain_domo_html_block_page(res) is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_data_domo_vpn_block_raises_get_data_error_with_response() -> None:
    html = (
        "<html><head><title>Domo - Blocked</title></head>"
        "<body><p>203.0.113.1</p></body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text=html,
            headers={"Content-Type": "text/html; charset=utf-8"},
        )

    transport = httpx.MockTransport(handler)
    auth = MagicMock()
    auth.auth_header = {}
    auth.domo_instance = "test"

    async with httpx.AsyncClient(transport=transport) as client:
        with patch("domolibrary.client.get_data.logger") as log_mock:
            log_mock.error = AsyncMock()
            with pytest.raises(GetDataError) as ctx:
                await gd.get_data(
                    url="https://example.com/api/x",
                    method="GET",
                    auth=auth,
                    session=client,
                )
            assert ctx.value.response is not None
            assert ctx.value.response.is_success is False
            assert ctx.value.response.additional_information.get("domo_block") == "vpn"
            log_mock.error.assert_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_data_domo_vpn_return_on_domo_block_returns_response() -> None:
    html = "<html><head><title>Domo - Blocked</title></head><body></body></html>"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html, headers={"Content-Type": "text/html"})

    transport = httpx.MockTransport(handler)
    auth = MagicMock()
    auth.auth_header = {}
    auth.domo_instance = "test"

    async with httpx.AsyncClient(transport=transport) as client:
        with patch("domolibrary.client.get_data.logger") as log_mock:
            log_mock.error = AsyncMock()
            res = await gd.get_data(
                url="https://example.com/api/x",
                method="GET",
                auth=auth,
                session=client,
                return_on_domo_block=True,
            )
            assert res.is_success is False
            assert res.additional_information.get("domo_block") == "vpn"
            log_mock.error.assert_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_data_transport_error_logged_and_reraised() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    transport = httpx.MockTransport(handler)
    auth = MagicMock()
    auth.auth_header = {}
    auth.domo_instance = "test"

    async with httpx.AsyncClient(transport=transport) as client:
        with patch("domolibrary.client.get_data.logger") as log_mock:
            log_mock.error = AsyncMock()
            with pytest.raises(TransportError) as excinfo:
                await gd.get_data(
                    url="https://example.com/api/x",
                    method="GET",
                    auth=auth,
                    session=client,
                )
            # The original transport error is preserved as the cause; it must not
            # be re-wrapped in another TransportError or set as its own cause
            # (regression guard against `raise e from e` double-wrapping).
            assert isinstance(excinfo.value.__cause__, httpx.ConnectError)
            assert excinfo.value.__cause__ is not excinfo.value
            log_mock.error.assert_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_data_stream_transport_error_logged_and_reraised() -> None:
    class _StreamCM:
        async def __aenter__(self):
            raise httpx.ConnectError("nope", request=None)

        async def __aexit__(self, *args):
            return None

    mock_session = MagicMock(spec=httpx.AsyncClient)
    mock_session.stream = MagicMock(return_value=_StreamCM())
    mock_session.aclose = AsyncMock()

    auth = MagicMock()
    auth.token = "t"
    auth.auth_header = {}
    auth.domo_instance = "test"
    auth.get_auth_token = AsyncMock()

    with patch("domolibrary.client.get_data.logger") as log_mock:
        log_mock.error = AsyncMock()
        with pytest.raises(TransportError) as excinfo:
            await get_data_stream(
                url="https://example.com/s",
                auth=auth,
                session=mock_session,
            )
        # Regression guard against `raise e from e` double-wrapping: the httpx
        # error stays the cause and the TransportError is not its own cause.
        assert isinstance(excinfo.value.__cause__, httpx.ConnectError)
        assert excinfo.value.__cause__ is not excinfo.value
        log_mock.error.assert_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_data_stream_non_200_domo_vpn_raises() -> None:
    html = "<html><head><title>Domo - Blocked</title></head></html>"

    class _FakeRes:
        status_code = 403
        headers = httpx.Headers({"content-type": "text/html"})
        text = html
        elapsed = None

    class _StreamCM:
        async def __aenter__(self):
            return _FakeRes()

        async def __aexit__(self, *args):
            return None

    mock_session = MagicMock(spec=httpx.AsyncClient)
    mock_session.stream = MagicMock(return_value=_StreamCM())
    mock_session.aclose = AsyncMock()

    auth = MagicMock()
    auth.token = "t"
    auth.auth_header = {}
    auth.domo_instance = "test"
    auth.get_auth_token = AsyncMock()

    with patch("domolibrary.client.get_data.logger") as log_mock:
        log_mock.error = AsyncMock()
        with pytest.raises(GetDataError):
            await get_data_stream(
                url="https://example.com/s",
                auth=auth,
                session=mock_session,
            )
        log_mock.error.assert_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_looper_forwards_return_on_domo_block_to_get_data() -> None:
    auth = MagicMock()
    auth.domo_instance = "inst"
    auth.auth_header = {}
    auth.token = "t"
    auth.get_auth_token = AsyncMock()

    ok = ResponseGetData(
        status=200,
        response={"rows": []},
        is_success=True,
        request_metadata=RequestMetadata(
            url="https://example.com/paginated", headers={}, params={}
        ),
    )

    with patch(
        "domolibrary.client.get_data.get_data",
        new_callable=AsyncMock,
        return_value=ok,
    ) as mock_get_data:
        await looper(
            auth=auth,
            url="https://example.com/paginated",
            offset_params={"offset": "offset", "limit": "limit"},
            arr_fn=lambda r: [],
            limit=10,
            maximum=10,
            return_on_domo_block=True,
            use_collection_cache=False,
        )
        assert mock_get_data.await_args is not None
        assert mock_get_data.await_args.kwargs.get("return_on_domo_block") is True


@pytest.mark.integration
class TestGetData:
    """Tests for get_data() function."""

    @pytest.mark.asyncio
    async def test_basic_get_request(self, token_auth):
        """Test basic GET request."""
        url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

        res = await gd.get_data(
            url=url,
            method="GET",
            auth=token_auth,
            params={"limit": 1},
        )

        assert res.is_success
        assert res.status == 200
        assert res.response is not None

    @pytest.mark.asyncio
    async def test_debug_api_flag(self, token_auth):
        """Test debug_api flag functionality."""
        url = f"https://{token_auth.domo_instance}.domo.com/api/content/v2/users"

        context = RouteContext(debug_api=True)

        res = await gd.get_data(
            url=url,
            method="GET",
            auth=token_auth,
            params={"limit": 1},
            context=context,
        )

        assert res.is_success
        # Debug logging should have occurred (check logs if needed)


# ============================================================================
# ResponseGetData Tests
# ============================================================================


@pytest.mark.integration
class TestResponseGetData:
    """Tests for ResponseGetData class."""

    @pytest.mark.asyncio
    async def test_response_properties(self, token_auth):
        """Test ResponseGetData properties."""
        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        res = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)

        # Verify standard properties
        assert hasattr(res, "status")
        assert hasattr(res, "is_success")
        assert hasattr(res, "response")

        # Verify new caching properties
        assert hasattr(res, "headers")
        assert hasattr(res, "url")
        assert hasattr(res, "method")


# ============================================================================
# Integration Tests
# ============================================================================


@pytest.mark.integration
class TestCachingIntegration:
    """Integration tests requiring real API calls."""

    @pytest.mark.asyncio
    async def test_workflow_with_updates(self, token_auth):
        """Test cache invalidation in update workflow."""
        user_id = os.environ.get("USER_ID_1")
        if not user_id:
            pytest.skip("USER_ID_1 not set")

        token_auth.clear_cache()

        # Get user (cache miss)
        res1 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res1.is_success

        # Simulate update (invalidates cache)
        await token_auth.invalidate_cache(f"/v1/users/{user_id}")

        # Get user again (cache miss)
        initial_misses = token_auth.cache_stats()["request_cache"]["misses"]
        res2 = await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)
        assert res2.is_success

        # Verify cache miss occurred
        stats = token_auth.cache_stats()
        assert stats["request_cache"]["misses"] > initial_misses

    @pytest.mark.asyncio
    async def test_batch_operations(self, token_auth):
        """Test caching with batch operations."""
        user_ids = [
            os.environ.get("USER_ID_1"),
            os.environ.get("USER_ID_2", os.environ.get("USER_ID_1")),
        ]

        if not user_ids[0]:
            pytest.skip("USER_ID_1 not set")

        token_auth.clear_cache()

        # First pass - cache misses
        for user_id in user_ids:
            await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)

        first_pass_misses = token_auth.cache_stats()["request_cache"]["misses"]

        # Second pass - cache hits
        for user_id in user_ids:
            await user_routes_core.get_by_id(auth=token_auth, user_id=user_id)

        stats = token_auth.cache_stats()

        # Verify no new misses (all hits)
        assert stats["request_cache"]["misses"] == first_pass_misses
        assert stats["request_cache"]["hits"] >= len(user_ids)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
