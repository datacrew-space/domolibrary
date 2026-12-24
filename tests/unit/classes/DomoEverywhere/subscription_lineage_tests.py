"""Unit tests for federated subscription lineage (publisher entity lookup).

``DomoLineage_Subscription.get`` resolves the publisher-side entity for a
subscriber entity through ``DomoPublication.get_publisher_entity_for_subscriber``.
The publication lookup mock enforces the real method signature, so a call with
wrong kwargs raises. No network is touched.
"""

from __future__ import annotations

import types
from unittest.mock import AsyncMock, create_autospec

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoEverywhere.core import DomoPublication
from domolibrary.classes.DomoEverywhere.lineage import DomoLineage_Subscription
from domolibrary.classes.subentity.lineage.publish_models import PublisherMatch
from domolibrary.client.context import RouteContext

publisher_auth = dmda_token.DomoTokenAuth(
    domo_instance="publisher", domo_access_token="t"
)
subscriber_auth = dmda_token.DomoTokenAuth(
    domo_instance="subscriber", domo_access_token="t"
)


def _entity(entity_id: str, entity_type: str, upstream: list | None = None):
    entity = types.SimpleNamespace(id=entity_id, entity_type=entity_type)
    entity.Lineage = types.SimpleNamespace(
        get=AsyncMock(return_value=upstream or []), gaps=[]
    )
    return entity


def _publication(publisher_entity):
    publication = create_autospec(DomoPublication, instance=True)
    publication.id = "pub-1"
    publication.raw = {}
    publication.Lineage = types.SimpleNamespace(get=AsyncMock(return_value=[]), gaps=[])
    # create_autospec keeps the real signature on the method, so wrong kwargs raise.
    publication.get_publisher_entity_for_subscriber.return_value = publisher_entity
    publication.match_publisher.return_value = PublisherMatch(
        publisher_entity.id if publisher_entity else None, "name"
    )
    return publication


def _lineage(publication, subscriber_entity):
    parent = types.SimpleNamespace(
        raw={"_subscriber_entity": subscriber_entity},
        publisher_domain="publisher",
        subscriber_domain="subscriber",
        get_parent_publication=AsyncMock(return_value=publication),
    )
    return DomoLineage_Subscription(auth=subscriber_auth, parent=parent)


async def test_direct_federation_resolves_publisher_dataset():
    subscriber_entity = _entity("sub-ds", "DATA_SOURCE")
    publisher_entity = _entity("pub-ds", "DATA_SOURCE")
    publication = _publication(publisher_entity)
    lineage = _lineage(publication, subscriber_entity)

    result = await lineage.get(parent_auth=publisher_auth)

    assert publisher_entity in [link.entity for link in result]


async def test_indirect_federation_through_page_resolves_publisher_card():
    """A card federated only through a page resolves, with its upstream lineage."""
    subscriber_card = _entity("sub-card", "CARD")
    upstream = [types.SimpleNamespace(id="ds-1", type="DATA_SOURCE", entity=None)]
    publisher_card = _entity("pub-card", "CARD", upstream=upstream)
    publication = _publication(publisher_card)
    lineage = _lineage(publication, subscriber_card)

    result = await lineage.get(parent_auth=publisher_auth)

    card_links = [link for link in result if link.entity is publisher_card]
    assert card_links
    assert upstream[0] in result
    publisher_card.Lineage.get.assert_awaited_once()


async def test_failed_lookup_returns_publication_only():
    publication = _publication(None)
    lineage = _lineage(publication, _entity("sub-card", "CARD"))

    result = await lineage.get(parent_auth=publisher_auth)

    assert [link.type for link in result] == ["PUBLICATION"]


async def test_lookup_uses_publication_method_signature():
    subscriber_entity = _entity("sub-ds", "DATA_SOURCE")
    publication = _publication(_entity("pub-ds", "DATA_SOURCE"))
    lineage = _lineage(publication, subscriber_entity)
    context = RouteContext(session=None)

    await lineage.get(parent_auth=publisher_auth, context=context)

    publication.get_publisher_entity_for_subscriber.assert_awaited_once()
    call = publication.get_publisher_entity_for_subscriber.await_args
    assert call.kwargs["subscriber_entity"] is subscriber_entity
    assert call.kwargs["subscriber_domain"] == "subscriber"
    assert call.kwargs["match"].publisher_id == "pub-ds"
    assert call.kwargs["context"] is not None


async def test_no_subscriber_entity_skips_lookup():
    publication = _publication(None)
    lineage = _lineage(publication, None)

    await lineage.get(parent_auth=publisher_auth)

    publication.get_publisher_entity_for_subscriber.assert_not_awaited()
