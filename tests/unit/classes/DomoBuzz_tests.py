"""Unit tests for DomoBuzz entity classes.

Tests:
- DomoBuzzChannel.from_dict: tolerant of a partial payload
- DomoBuzzChannels.get_my_channels: turns the id-keyed channels/me map into
  a list of DomoBuzzChannelMeta — a 2-channel payload yields 2 entities
- DomoBuzzChannels.get: turns the "channels" list into DomoBuzzChannel entities
- DomoBuzzChannel.get_by_id / create / delete / get_messages / post_message
  delegate to the route layer
- DomoBuzzChannels.authenticate_socket: parses JSON {"auth": ...} response
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoBuzz import (
    DomoBuzzChannel,
    DomoBuzzChannelMeta,
    DomoBuzzChannels,
    DomoBuzzMessage,
    DomoBuzzSocketConfig,
)
from domolibrary.client.response import ResponseGetData


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


def make_success_response(response_data=None):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = True
    res.response = response_data if response_data is not None else {}
    return res


# ---------------------------------------------------------------------------
# DomoBuzzChannel.from_dict — tolerant of a partial payload
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_channel_from_dict_partial_payload_does_not_raise(mock_auth):
    """A channel dict missing optional keys must still construct via from_dict()."""
    channel = DomoBuzzChannel.from_dict(auth=mock_auth, obj={"id": "chan-1"})

    assert channel.id == "chan-1"
    assert channel.title is None
    assert channel.description is None
    assert channel.channel_type is None
    assert channel.raw == {"id": "chan-1"}


@pytest.mark.unit
def test_channel_from_dict_falls_back_to_channel_id_field(mock_auth):
    """from_dict falls back to the ``channelId`` field when ``id`` is absent."""
    channel = DomoBuzzChannel.from_dict(
        auth=mock_auth, obj={"channelId": "legacy-chan-id"}
    )
    assert channel.id == "legacy-chan-id"


@pytest.mark.unit
def test_channel_from_dict_full_payload(mock_auth):
    """from_dict maps the full camelCase channel payload onto snake_case fields."""
    channel = DomoBuzzChannel.from_dict(
        auth=mock_auth,
        obj={
            "id": "chan-1",
            "channelId": "chan-1",
            "title": "General",
            "description": "General discussion",
            "channelType": "TOPIC",
            "locked": False,
            "createdById": "user-1",
            "permissionCount": 5,
            "pinnedCount": 2,
            "replyCount": 10,
        },
    )
    assert channel.title == "General"
    assert channel.description == "General discussion"
    assert channel.channel_type == "TOPIC"
    assert channel.created_by_id == "user-1"
    assert channel.permission_count == 5
    assert channel.pinned_count == 2
    assert channel.reply_count == 10


# ---------------------------------------------------------------------------
# DomoBuzzChannelMeta.from_dict — tolerant partial + missing id-in-obj shape
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_channel_meta_from_dict_partial_payload_does_not_raise():
    """ChannelMeta has no ``id`` of its own — it's the channels/me map key."""
    meta = DomoBuzzChannelMeta.from_dict(channel_id="chan-9", obj={})
    assert meta.id == "chan-9"
    assert meta.channel_type is None
    assert meta.mentioned is None


# ---------------------------------------------------------------------------
# DomoBuzzMessage.from_dict — tolerant of a partial payload
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_message_from_dict_partial_payload_does_not_raise():
    msg = DomoBuzzMessage.from_dict(channel_id="chan-1", obj={"id": "msg-1"})
    assert msg.id == "msg-1"
    assert msg.channel_id == "chan-1"
    assert msg.content is None


@pytest.mark.unit
def test_message_from_dict_unwraps_nested_content_object():
    """Live-verified: the wire ``content`` field is {"text": ..., "tags": [...]},
    not a plain string. from_dict() must unwrap it to the text.
    """
    msg = DomoBuzzMessage.from_dict(
        channel_id="chan-1",
        obj={
            "id": "msg-1",
            "content": {"text": "hello world", "tags": []},
        },
    )
    assert msg.content == "hello world"


@pytest.mark.unit
def test_message_from_dict_tolerates_plain_string_content():
    """Defensive: also accept a plain string content, if ever sent that way."""
    msg = DomoBuzzMessage.from_dict(
        channel_id="chan-1", obj={"id": "msg-1", "content": "hello world"}
    )
    assert msg.content == "hello world"


@pytest.mark.unit
def test_message_from_dict_system_message_content_does_not_produce_none():
    """Live system-message shape (fallback/systemTextKey/...), no usable
    ``text`` -- must not silently produce ``content=None``.

    Real shape confirmed via
    a captured endpoint list's
    POST /buzz/v1/system-messages/{channel}/integration/{integrationInstanceId}
    sample -- ``text`` is present in the schema but frequently null; the
    human-readable string lives on ``fallback``.
    """
    msg = DomoBuzzMessage.from_dict(
        channel_id="chan-1",
        obj={
            "id": "msg-sys-1",
            "content": {
                "fallback": "A new member joined the channel.",
                "image": None,
                "imagePosition": "left",
                "systemTextKey": "channel.member.joined",
                "systemTextKeys": [],
                "systemTextParams": {},
                "systemTitleKey": None,
                "systemTitleParams": {},
                "tags": [],
                "text": None,
            },
        },
    )
    assert msg.content is not None
    assert msg.content == "A new member joined the channel."


@pytest.mark.unit
def test_message_from_dict_unrecognized_dict_content_preserves_payload():
    """A dict-shaped content with neither ``text`` nor ``fallback`` (and none
    of the known system-message fields) must be preserved, not dropped to
    ``None``.
    """
    obj = {"id": "msg-2", "content": {"weird": "shape", "noText": True}}
    msg = DomoBuzzMessage.from_dict(channel_id="chan-1", obj=obj)
    assert msg.content is not None
    assert msg.content == {"weird": "shape", "noText": True}


# ---------------------------------------------------------------------------
# DomoBuzzSocketConfig.from_dict
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_socket_config_from_dict():
    sock = DomoBuzzSocketConfig.from_dict(
        {
            "applicationKey": "example-application-key",
            "host": "ws.pusherapp.com",
            "port": "80",
            "sslPort": "443",
            "channel": "private-user-channel",
            "buzzChannel": "private-company-channel",
        }
    )
    assert sock.application_key == "example-application-key"
    assert sock.host == "ws.pusherapp.com"
    assert sock.channel == "private-user-channel"
    assert sock.buzz_channel == "private-company-channel"


# ---------------------------------------------------------------------------
# DomoBuzzChannels.get_my_channels — id-keyed map -> N entities (named assertion)
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_my_channels_two_channel_map_yields_two_entities(mock_auth):
    """A 2-channel channels/me payload must yield 2 DomoBuzzChannelMeta entities.

    Proves the manager reads every key of the id-keyed map, not just the
    first one.
    """
    success_res = make_success_response(
        {
            "me": {
                "channel-aaa": {"channelType": "TOPIC", "mentioned": False},
                "channel-bbb": {"channelType": "DIRECT_CHAT", "mentioned": True},
            },
            "nextOffset": 0,
        }
    )

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        manager = DomoBuzzChannels(auth=mock_auth)
        result = await manager.get_my_channels()

    assert isinstance(result, list)
    assert len(result) == 2
    assert all(isinstance(m, DomoBuzzChannelMeta) for m in result)
    ids = {m.id for m in result}
    assert ids == {"channel-aaa", "channel-bbb"}
    by_id = {m.id: m for m in result}
    assert by_id["channel-aaa"].channel_type == "TOPIC"
    assert by_id["channel-bbb"].mentioned is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_my_channels_paginates_across_nonzero_next_offset(mock_auth):
    """The manager must not silently truncate a >1-page channels/me response.

    Named assertion: a channels/me response with a non-zero nextOffset and
    more than one page yields every entity across both pages, not just the
    first page's.
    """
    page1 = make_success_response(
        {"me": {"channel-aaa": {"channelType": "TOPIC"}}, "nextOffset": 5}
    )
    page1.status = 200
    page2 = make_success_response(
        {"me": {"channel-bbb": {"channelType": "DIRECT_CHAT"}}, "nextOffset": 0}
    )
    page2.status = 200

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.side_effect = [page1, page2]

        manager = DomoBuzzChannels(auth=mock_auth)
        result = await manager.get_my_channels()

    assert mock_get_data.call_count == 2
    ids = {m.id for m in result}
    assert ids == {"channel-aaa", "channel-bbb"}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_paginates_across_nonzero_next_offset(mock_auth):
    """``DomoBuzzChannels.get()`` (the ``channels`` endpoint) paginates the
    same way ``get_my_channels()`` does -- both endpoints, not just one.
    """
    page1 = make_success_response(
        {
            "channels": [{"id": "chan-1", "title": "Topic A"}],
            "me": {},
            "nextOffset": 3,
        }
    )
    page1.status = 200
    page2 = make_success_response(
        {
            "channels": [{"id": "chan-2", "title": "Topic B"}],
            "me": {},
            "nextOffset": 0,
        }
    )
    page2.status = 200

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.side_effect = [page1, page2]

        manager = DomoBuzzChannels(auth=mock_auth)
        result = await manager.get()

    assert mock_get_data.call_count == 2
    ids = {c.id for c in result}
    assert ids == {"chan-1", "chan-2"}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_my_channels_empty_map_yields_empty_list(mock_auth):
    success_res = make_success_response({"me": {}, "nextOffset": 0})

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        manager = DomoBuzzChannels(auth=mock_auth)
        result = await manager.get_my_channels()

    assert result == []


# ---------------------------------------------------------------------------
# DomoBuzzChannels.get — "channels" list -> DomoBuzzChannel entities
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_returns_list_of_domo_buzz_channels(mock_auth):
    success_res = make_success_response(
        {
            "channels": [
                {"id": "chan-1", "title": "Topic A"},
                {"id": "chan-2", "title": "Topic B"},
            ],
            "me": {},
            "nextOffset": 0,
        }
    )

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        manager = DomoBuzzChannels(auth=mock_auth)
        result = await manager.get()

    assert len(result) == 2
    assert all(isinstance(c, DomoBuzzChannel) for c in result)
    assert result[0].id == "chan-1"
    assert result[1].title == "Topic B"


# ---------------------------------------------------------------------------
# DomoBuzzChannel.create / delete — topic lifecycle wiring
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_channel_create_returns_domo_buzz_channel_from_nested_payload(mock_auth):
    """create() must unwrap the {"channel": {...}} envelope from POST /buzz/v1/topics."""
    success_res = make_success_response(
        {"channel": {"id": "topic-1", "title": "Throwaway Topic"}}
    )

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        channel = await DomoBuzzChannel.create(auth=mock_auth, title="Throwaway Topic")

    assert isinstance(channel, DomoBuzzChannel)
    assert channel.id == "topic-1"
    assert channel.title == "Throwaway Topic"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_channel_delete_calls_delete_route_with_own_id(mock_auth):
    success_res = make_success_response()

    channel = DomoBuzzChannel(auth=mock_auth, id="topic-1", raw={})

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        result = await channel.delete()

    assert result is True
    call_kwargs = mock_get_data.call_args.kwargs
    assert call_kwargs["method"] == "DELETE"
    assert call_kwargs["url"].endswith("/buzz/v1/channels/topic-1")


# ---------------------------------------------------------------------------
# DomoBuzzChannel.get_messages / post_message
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_channel_get_messages_returns_domo_buzz_messages(mock_auth):
    success_res = make_success_response(
        {
            "me": {},
            "messages": [
                {"id": "msg-1", "content": {"text": "hello", "tags": []}},
                {"id": "msg-2", "content": {"text": "world", "tags": []}},
            ],
        }
    )

    channel = DomoBuzzChannel(auth=mock_auth, id="chan-1", raw={})

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        messages = await channel.get_messages(paging_mode="BEFORE", paging_limit=10)

    assert len(messages) == 2
    assert all(isinstance(m, DomoBuzzMessage) for m in messages)
    assert messages[0].content == "hello"
    assert messages[0].channel_id == "chan-1"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_channel_post_message_returns_domo_buzz_message(mock_auth):
    success_res = make_success_response(
        {
            "me": {},
            "message": {"id": "msg-99", "content": {"text": "posted!", "tags": []}},
        }
    )

    channel = DomoBuzzChannel(auth=mock_auth, id="chan-1", raw={})

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        message = await channel.post_message(content="posted!")

    assert isinstance(message, DomoBuzzMessage)
    assert message.id == "msg-99"
    assert message.content == "posted!"


# ---------------------------------------------------------------------------
# DomoBuzzChannels.authenticate_socket — parses JSON {"auth": ...}
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_authenticate_socket_returns_parsed_auth_string(mock_auth):
    """The manager must hand back the parsed ``auth`` string from the real
    JSON {"auth": ...} response, not treat it as a bare string."""
    success_res = make_success_response({"auth": "signature-value=="})

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        manager = DomoBuzzChannels(auth=mock_auth)
        signature = await manager.authenticate_socket(
            socket_id="123.456", channel_name="private-channel-1"
        )

    assert isinstance(signature, str)
    assert signature == "signature-value=="
    body = mock_get_data.call_args.kwargs["body"]
    assert "socket_id=123.456" in body
    assert "channel_name=private-channel-1" in body


# ---------------------------------------------------------------------------
# DomoBuzzChannels.get_socket_config
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_socket_config_returns_domo_buzz_socket_config(mock_auth):
    success_res = make_success_response(
        {
            "applicationKey": "abc123",
            "host": "ws.pusherapp.com",
            "port": "80",
            "sslPort": "443",
            "channel": "private-X",
            "buzzChannel": "private-Y",
        }
    )

    with patch(
        "domolibrary.routes.buzz.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        manager = DomoBuzzChannels(auth=mock_auth)
        config = await manager.get_socket_config()

    assert isinstance(config, DomoBuzzSocketConfig)
    assert config.application_key == "abc123"
    assert config.channel == "private-X"
