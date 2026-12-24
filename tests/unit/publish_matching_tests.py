"""Matching a subscriber object to a publication's manifest (ADR 0002)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoEverywhere.core import (
    DomoPublication,
    DomoPublication_Content,
    DomoSubscription,
)
from domolibrary.classes.subentity.lineage import publish_matching
from domolibrary.classes.subentity.lineage.publish_models import (
    GapReason,
    ManifestItem,
    PublisherMatch,
    PublishManifest,
)

AUTH = DomoTokenAuth(domo_instance="pubco", domo_access_token="t")


def row(content_type, publisher_id, subscriber_id=""):
    return {
        "contentType": content_type,
        "publisherObjectId": publisher_id,
        "subscriberObjectId": subscriber_id,
    }


def manifest(*rows):
    return PublishManifest.from_rows("pub-1", "subco.domo.com", list(rows))


@pytest.fixture
def names(monkeypatch):
    """Publisher dataset names by ID; a missing ID is a refused request."""
    table: dict[str, str] = {}

    async def get_dataset_by_id(dataset_id, auth, **_kwargs):
        if dataset_id not in table:
            raise DomoError(message=f"refused {dataset_id}")
        return SimpleNamespace(response={"id": dataset_id, "name": table[dataset_id]})

    route = AsyncMock(side_effect=get_dataset_by_id)
    monkeypatch.setattr(publish_matching.dataset_routes, "get_dataset_by_id", route)
    return SimpleNamespace(table=table, route=route)


async def match(the_manifest, name="Sales", subscriber_id="sub-ds"):
    return await publish_matching.match_in_manifest(
        the_manifest,
        entity_type="DATA_SOURCE",
        subscriber_id=subscriber_id,
        subscriber_name=name,
        publisher_auth=AUTH,
    )


def test_a_manifest_normalises_types_and_empty_subscriber_ids():
    assert manifest(row("DATASET", "a"), row("CARD", "b", "c")).items == (
        ManifestItem("DATA_SOURCE", "a", None),
        ManifestItem("CARD", "b", "c"),
    )
    assert len(manifest(row("DATASET", "a")).of_type("DATA_SOURCE")) == 1


async def test_a_domo_id_wins_and_costs_no_name_request(names):
    found = await match(manifest(row("DATA_SOURCE", "a", "sub-ds")))

    assert found == PublisherMatch("a", "domo_id", ("a",))
    assert names.route.await_count == 0


async def test_one_name_matches(names):
    names.table.update(a="Sales", b="Stock")

    found = await match(manifest(row("DATA_SOURCE", "a"), row("DATA_SOURCE", "b")))

    assert found == PublisherMatch("a", "name", ("a",))


async def test_a_row_naming_another_object_or_type_is_not_a_candidate(names):
    names.table.update(a="Sales")

    found = await match(manifest(row("DATA_SOURCE", "a", "other"), row("CARD", "b")))

    assert (found.publisher_id, found.candidates) == (None, ())
    assert names.route.await_count == 0


async def test_several_names_are_no_match(names):
    names.table.update(a="Sales", b="Sales")

    found = await match(manifest(row("DATA_SOURCE", "a"), row("DATA_SOURCE", "b")))

    assert (found.publisher_id, found.candidates) == (None, ("a", "b"))
    gap = found.gap("DATA_SOURCE", "sub-ds", "pub-1")
    assert gap.reason is GapReason.AMBIGUOUS_MATCH


async def test_an_unread_name_leaves_the_match_unproven(names):
    names.table.update(a="Sales")

    found = await match(manifest(row("DATA_SOURCE", "a"), row("DATA_SOURCE", "b")))

    assert (found.publisher_id, found.unread) == (None, ("b",))
    gap = found.gap("DATA_SOURCE", "sub-ds", "pub-1")
    assert gap.reason is GapReason.REQUEST_REFUSED


async def test_content_details_join_a_dataset_to_its_data_source_row(monkeypatch):
    publication = DomoPublication.from_dict(
        auth=AUTH,
        obj={
            "id": "pub-1",
            "name": "p",
            "description": "",
            "created": None,
            "isV2": True,
            "content": {},
            "children": [
                {
                    "id": "c1",
                    "created": None,
                    "content": {"type": "DATASET", "domoObjectId": "a"},
                }
            ],
        },
    )
    rows = [{**row("DATA_SOURCE", "a", "s"), "subscriberDomain": "subco.domo.com"}]
    monkeypatch.setattr(
        publish_matching.publish_routes_content,
        "get_subscriber_content_details",
        AsyncMock(return_value=SimpleNamespace(response=rows, is_success=True)),
    )

    await publication.get_content_details(subscriber_domain="subco")

    assert publication.content[0].subscriber_content_id == "s"


def test_a_subscription_exposes_its_status_and_counts():
    subscription = DomoSubscription.from_dict(
        auth=AUTH,
        obj={
            "subscriptionId": "s1",
            "publicationId": "p1",
            "publisherDomain": "pubco.domo.com",
            "status": "COMPLETE",
            "cards": 2,
            "datasets": 1,
            "created": 1700000000000,
        },
    )

    assert subscription.status == "COMPLETE"
    assert subscription.content_counts == {"cards": 2, "datasets": 1}


def publication_content(**content):
    return DomoPublication_Content.from_dict(
        auth=AUTH,
        obj={
            "id": "c1",
            "created": None,
            "content": {
                "type": "DATASET",
                "domoObjectId": "a",
                "domain": "pubco.domo.com",
                **content,
            },
        },
    )


def test_content_is_sent_back_with_its_own_customer_id():
    body = publication_content(customerId="cust-1").to_api_json()

    assert (body["customerId"], body["domain"]) == ("cust-1", "pubco.domo.com")


def test_content_without_a_customer_id_leaves_the_key_out():
    assert "customerId" not in publication_content().to_api_json()
