"""A lineage lists what it skipped (ADR 0002, decision 4)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.subentity.lineage import base as lineage_base
from domolibrary.classes.subentity.lineage.publish_models import GapReason, LineageGap
from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver
from domolibrary.routes.publish import content as publish_content
from domolibrary.routes.publish import subscriptions as publish_subscriptions

from .publish_lineage_tests import DATASET_CORE, run_scenario

AUTH = SimpleNamespace(domo_instance="subco")


def dataset():
    return DomoDataset.from_dict(auth=AUTH, obj={"id": "ds-1", "name": "Sales"})


def lineage_response(*ids):
    nodes = {
        f"DATA_SOURCE:{i}": {
            "type": "DATA_SOURCE",
            "id": i,
            "parents": [],
            "children": [],
        }
        for i in ids
    }
    return AsyncMock(return_value=SimpleNamespace(response=nodes))


@pytest.fixture
def upstream_that_cannot_load(monkeypatch):
    monkeypatch.setattr(
        lineage_base.datacenter_routes_core,
        "get_lineage_upstream",
        lineage_response("up-1"),
    )
    link_class = lineage_base._get_lineage_link_class("DATA_SOURCE")
    monkeypatch.setattr(
        link_class, "get_entity", AsyncMock(side_effect=DomoError("no"))
    )


async def test_an_entity_that_cannot_be_loaded_is_a_gap(upstream_that_cannot_load):
    lineage = dataset().Lineage
    assert lineage.is_complete

    await lineage.get()

    assert [(g.reason, g.entity_type, g.entity_id) for g in lineage.gaps] == [
        (GapReason.ENTITY_NOT_LOADED, "DATA_SOURCE", "up-1")
    ]
    assert not lineage.is_complete
    assert lineage.to_dict(return_snake_case=True)["is_complete"] is False
    assert lineage.to_dict(return_snake_case=True)["gaps"][0]["reason"] == (
        "entity_not_loaded"
    )


async def test_gaps_are_logged_as_a_warning(upstream_that_cannot_load, monkeypatch):
    warning = AsyncMock()
    monkeypatch.setattr(lineage_base.logger, "warning", warning)

    await dataset().Lineage.get()

    assert any("entity_not_loaded" in call.args[0] for call in warning.await_args_list)


async def test_gaps_reset_on_each_trace_and_survive_the_cache(
    upstream_that_cannot_load,
):
    lineage = dataset().Lineage
    lineage.gaps.append(LineageGap(GapReason.NO_MATCH, "CARD", "old", "earlier"))

    await lineage.get()
    first = list(lineage.gaps)
    lineage.gaps.clear()
    await lineage.get()

    assert lineage.gaps == first
    assert [g.entity_id for g in first] == ["up-1"]


def one_summary(monkeypatch):
    row = {
        "subscriptionId": "s",
        "publicationId": "p",
        "subscriberDomain": "subco.domo.com",
        "publisherDomain": "pubco.domo.com",
    }
    monkeypatch.setattr(
        publish_subscriptions,
        "get_subscription_summaries",
        AsyncMock(return_value=SimpleNamespace(is_success=True, response=[row])),
    )


@pytest.mark.parametrize(
    ("auth_fn", "content_error", "reason"),
    [
        (lambda domain: None, None, GapReason.NO_PUBLISHER_AUTH),
        (lambda domain: "auth", DomoError("refused"), GapReason.REQUEST_REFUSED),
    ],
    ids=["no auth", "refused"],
)
async def test_resolver_reports_the_subscriptions_it_could_not_read(
    monkeypatch, auth_fn, content_error, reason
):
    one_summary(monkeypatch)
    monkeypatch.setattr(
        publish_content,
        "get_subscriber_content_details",
        AsyncMock(side_effect=content_error),
    )
    resolver = PublishResolver(subscriber_auth=AUTH, parent_auth_retrieval_fn=auth_fn)

    with pytest.raises(ValueError, match="not part of any"):
        await resolver.get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="1"
        )

    assert [(g.reason, g.entity_id) for g in resolver.gaps] == [(reason, "1")]


def test_a_traced_dataset_without_a_subscription_says_so():
    result = run_scenario("dataset_unsubscribed", DATASET_CORE)

    expected = [["no_subscription", "DATA_SOURCE", "sub-ds"]]
    assert result["gaps"] == expected
    assert result["cached_gaps"] == expected


def test_a_complete_trace_has_no_gaps():
    result = run_scenario("dataset_trace_filled", DATASET_CORE)

    assert result["gaps"] == []
