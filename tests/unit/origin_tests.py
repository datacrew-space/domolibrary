"""Where an entity's content comes from (ADR 0002, decision 1)."""

import importlib
from types import SimpleNamespace

import pytest

from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoPage.core import DomoPage
from domolibrary.classes.subentity.lineage.publish_models import Origin

from .publish_lineage_tests import (
    CARD_CORE,
    DATASET_CORE,
    run_scenario,
)

PAGE_CORE = "domolibrary.classes.DomoPage.core"
AUTH = SimpleNamespace(domo_instance="subco")


def dataset(**payload):
    return DomoDataset.from_dict(auth=AUTH, obj={"id": "ds-1", **payload})


def card(**payload):
    return DomoCard.from_dict(auth=AUTH, obj={"id": "1", **payload})


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"transportType": "PUBLISH"}, Origin.PUBLISHED),
        ({"transportType": "publish"}, Origin.PUBLISHED),
        ({"transportType": "FEDERATED"}, Origin.FEDERATED),
        ({"transportType": "CONNECTOR"}, Origin.LOCAL),
        ({}, Origin.UNKNOWN),
        ({"type": "domo-federateddata"}, Origin.UNKNOWN),
        ({"displayType": "domo-federateddata"}, Origin.UNKNOWN),
    ],
)
def test_a_dataset_decides_from_its_transport_type(payload, expected):
    assert dataset(**payload).origin is expected


def test_cards_and_pages_are_unknown_until_matched():
    page = DomoPage(auth=AUTH, id=1, title="p", raw={}, is_locked=True)

    for entity in (card(), page):
        assert entity.origin is Origin.UNKNOWN
        entity.mark_published()
        assert entity.origin is Origin.PUBLISHED


def test_a_match_does_not_override_a_local_transport():
    local = dataset(transportType="CONNECTOR")
    local.mark_published()

    assert local.origin is Origin.LOCAL


@pytest.mark.parametrize(
    ("datasources", "expected"),
    [
        ([], False),
        ([{"dataSourceId": "a", "dataType": "api"}], False),
        ([{"dataSourceId": "a", "dataType": "domo-federateddata"}], True),
        ([{"dataSourceId": "a", "providerType": "domo-federateddata"}], True),
    ],
)
def test_a_card_reports_what_its_datasources_say(datasources, expected):
    assert card(datasources=datasources).reads_published_data is expected


def test_is_federated_is_gone():
    for entity in (card(), dataset()):
        assert not hasattr(entity, "is_federated")
        assert not hasattr(entity.Lineage, "is_federated")
        assert not hasattr(entity.Lineage, "check_is_federated")
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("domolibrary.utils.federation_utils")


def pubco_calls(result):
    return [path for instance, path in result["calls"] if instance == "pubco"]


def test_a_local_dataset_is_not_traced_and_is_complete():
    result = run_scenario("trace_dataset_local", DATASET_CORE)

    assert (result["origin"], result["gaps"], pubco_calls(result)) == ("local", [], [])


def test_a_federated_dataset_is_reported_as_not_traced():
    result = run_scenario("trace_dataset_federated", DATASET_CORE)

    assert result["origin"] == "federated"
    assert result["gaps"] == [["unsupported", "DATA_SOURCE", "sub-ds"]]
    assert pubco_calls(result) == []


def test_a_published_dataset_without_publisher_auth_says_so():
    result = run_scenario("trace_dataset_noauth", DATASET_CORE)

    assert result["gaps"] == [["no_publisher_auth", "DATA_SOURCE", "sub-ds"]]


@pytest.mark.parametrize(
    ("scenario", "entry_modules"),
    [
        ("trace_card_local", (CARD_CORE,)),
        ("trace_page_local", (PAGE_CORE, CARD_CORE)),
        ("trace_card_note", (CARD_CORE,)),
    ],
)
def test_local_content_gains_no_gaps_from_publisher_auth(scenario, entry_modules):
    result = run_scenario(scenario, *entry_modules)

    assert (result["origin"], result["gaps"]) == ("unknown", [])


def test_a_page_is_traced_to_its_publisher_page():
    result = run_scenario("trace_page_filled", PAGE_CORE, CARD_CORE)

    links = {x["key"]: x for x in result["links"]}
    assert result["origin"] == "published"
    assert "SUBSCRIPTION:sub-1" in links["PAGE:201"]["dependencies"]
    assert links["PAGE:901"]["instance"] == "pubco"
    assert result["gaps"] == []


def test_a_delivered_text_card_is_matched_by_title():
    result = run_scenario("trace_card_text", CARD_CORE)

    assert (result["origin"], result["gaps"]) == ("published", [])
    assert "CARD:912" in [x["key"] for x in result["links"]]


def test_a_locked_page_is_matched_by_title():
    result = run_scenario("trace_page", PAGE_CORE, CARD_CORE)

    assert result["origin"] == "published"
    assert "PAGE:901" in [x["key"] for x in result["links"]]


def test_a_locked_page_that_nothing_matches_says_so():
    result = run_scenario("trace_page_unsubscribed", PAGE_CORE, CARD_CORE)

    assert ["no_subscription", "PAGE", "201"] in result["gaps"]
