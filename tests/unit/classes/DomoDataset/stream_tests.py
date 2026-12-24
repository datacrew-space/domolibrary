r"""
Test file for DomoStream class and DomoStreams manager.
Tests stream retrieval and manager operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataset.stream import DomoStream, DomoStreams
from domolibrary.client.context import RouteContext
from domolibrary.routes.dataset.stream import Stream_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_STREAM_ID = os.environ.get("STREAM_ID_1")


@pytest.mark.asyncio
async def test_stream_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of stream by ID."""
    if not TEST_STREAM_ID:
        pytest.skip("STREAM_ID_1 not set in environment")

    stream = await DomoStream.get_by_id(
        auth=token_auth,
        stream_id=int(TEST_STREAM_ID) if TEST_STREAM_ID.isdigit() else TEST_STREAM_ID,
    )

    assert stream is not None
    assert isinstance(stream, DomoStream)
    assert stream.id == (
        int(TEST_STREAM_ID) if TEST_STREAM_ID.isdigit() else TEST_STREAM_ID
    )


@pytest.mark.asyncio
async def test_stream_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_STREAM_ID:
        pytest.skip("STREAM_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    stream = await DomoStream.get_by_id(
        auth=token_auth,
        stream_id=int(TEST_STREAM_ID) if TEST_STREAM_ID.isdigit() else TEST_STREAM_ID,
        context=context,
    )

    assert stream is not None


@pytest.mark.asyncio
async def test_stream_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_STREAM_ID:
        pytest.skip("STREAM_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    stream1 = await DomoStream.get_by_id(
        auth=token_auth,
        stream_id=int(TEST_STREAM_ID) if TEST_STREAM_ID.isdigit() else TEST_STREAM_ID,
        context=context1,
    )

    stream2 = await DomoStream.get_by_id(
        auth=token_auth,
        stream_id=int(TEST_STREAM_ID) if TEST_STREAM_ID.isdigit() else TEST_STREAM_ID,
        context=context1,
    )

    assert stream1.id == stream2.id


@pytest.mark.asyncio
async def test_stream_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Stream_GET_Error):
        await DomoStream.get_by_id(
            auth=token_auth,
            stream_id=999999999,
        )


@pytest.mark.asyncio
async def test_streams_manager_get(token_auth=token_auth):
    """Test DomoStreams.get() retrieves list of streams."""
    streams_manager = DomoStreams(auth=token_auth)
    streams = await streams_manager.get(maximum=5)

    assert streams is not None
    assert isinstance(streams, list)
    assert len(streams) <= 5

    if len(streams) > 0:
        assert isinstance(streams[0], DomoStream)
