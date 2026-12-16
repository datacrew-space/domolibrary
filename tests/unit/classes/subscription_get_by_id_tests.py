"""``DomoSubscription.get_by_id`` finds the subscription in the summaries list.

``GET /api/publish/v2/subscription/{id}`` answers 405 on live instances.
"""

from types import SimpleNamespace

import pytest

from domolibrary.classes.DomoEverywhere import core as everywhere
from domolibrary.routes.publish.exceptions import GET_Publish_Error


def _summaries(*rows):
    async def fake(**kwargs):
        return SimpleNamespace(response=list(rows), status=200, is_success=True)

    return fake


ROW = {
    "subscriptionId": "sub-2",
    "publicationId": "pub-2",
    "publisherDomain": "pub.domo.com",
    "subscriberDomain": "sub.domo.com",
}


async def test_get_by_id_reads_the_matching_summary(monkeypatch):
    monkeypatch.setattr(
        everywhere.publish_routes_subscriptions,
        "get_subscription_summaries",
        _summaries({**ROW, "subscriptionId": "sub-1"}, ROW),
    )

    sub = await everywhere.DomoSubscription.get_by_id(
        auth=SimpleNamespace(domo_instance="sub"), subscription_id="sub-2"
    )

    assert (sub.id, sub.publication_id, sub.publisher_domain) == (
        "sub-2",
        "pub-2",
        "pub.domo.com",
    )


async def test_get_by_id_raises_when_the_id_is_not_listed(monkeypatch):
    monkeypatch.setattr(
        everywhere.publish_routes_subscriptions,
        "get_subscription_summaries",
        _summaries(ROW),
    )

    with pytest.raises(GET_Publish_Error):
        await everywhere.DomoSubscription.get_by_id(
            auth=SimpleNamespace(domo_instance="sub"), subscription_id="nope"
        )
