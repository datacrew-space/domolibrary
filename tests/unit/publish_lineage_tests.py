"""Characterize Domo Publish lineage as it behaves today, offline.

Each case runs ``publish_lineage_child.py`` in a fresh interpreter that imports
only the entry modules listed, because which modules get imported changes the
outcome. A fake publisher (``pubco``) and subscriber (``subco``) answer at the
HTTP transport; a request carrying the other instance's token is rejected, so
every call listed against an instance used that instance's auth.

The payloads are written from what the code reads, not recorded from Domo.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CHILD = Path(__file__).with_name("publish_lineage_child.py")
SRC = Path(__file__).resolve().parents[2] / "src"

DATASET_CORE = "domolibrary.classes.DomoDataset.core"
CARD_CORE = "domolibrary.classes.DomoCard.core"
EVERYWHERE_CORE = "domolibrary.classes.DomoEverywhere.core"

DATASET = "DomoDataset.core.DomoDataset"
CARD = "DomoCard.core.DomoCard"
PAGE = "DomoPage.core.DomoPage"
PUBLICATION = "DomoEverywhere.core.DomoPublication"
SUBSCRIPTION = "DomoEverywhere.core.DomoSubscription"

LINK_CLASSES = {
    "DATA_SOURCE": "DomoLineageLink_Dataset",
    "CARD": "DomoLineageLink_Card",
    "PAGE": "DomoLineageLink_Page",
    "PUBLICATION": "DomoLineageLink_Publication",
    "SUBSCRIPTION": "DomoLineageLink_Subscription",
}

SUMMARIES = "/api/publish/v2/subscription/summaries"
ONE_SUBSCRIPTION = "/api/publish/v2/subscription/sub-1"
ONE_PUBLICATION = "/api/publish/v2/publication/pub-1"
ASSOCIATIONS = "/api/publish/v2/associations/pub-1/subscribers/subco.domo.com"
CARDS = "/api/content/v1/cards"


def dataset_path(dataset_id):
    return f"/api/data/v3/datasources/{dataset_id}"


def lineage_path(entity):
    return f"/api/data/v1/lineage/{entity}"


def page_path(page_id):
    return f"/api/content/v3/stacks/{page_id}/cards"


# What reading the publisher card on the published page costs.
PUBLISHER_CARD_CALLS = {
    CARDS,
    page_path("901"),
    lineage_path("CARD/911"),
    dataset_path("pub-ds"),
}
SUBSCRIBER_CARD_CALLS = {CARDS, page_path("201")}

# The known defects, matched exactly so a different error fails instead of xfailing:
# (exception, message, file and function that raised it).
UNREGISTERED_SUBSCRIPTION = (
    KeyError,
    "'SUBSCRIPTION'",
    "DomoEverywhere/lineage.py:entity_from_dict",
)
NO_CARD_IMMEDIATE_LINEAGE = (
    AttributeError,
    "'DomoLineage_Card' object has no attribute '_get_immediate_lineage'",
    "DomoEverywhere/lineage.py:_get_content_item_lineage",
)


def run_scenario(scenario: str, *entry_modules: str, known_error=None) -> dict:
    """Run one scenario in a child, re-raising only the ``known_error`` it names."""
    env = {**os.environ, "PYTHONPATH": str(SRC), "PYTHONUTF8": "1"}
    process = subprocess.run(
        [sys.executable, str(CHILD), scenario, *entry_modules],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
        timeout=120,
    )

    if process.returncode != 0:
        for line in process.stderr.splitlines():
            if known_error and line.startswith("ERROR:"):
                error = json.loads(line.removeprefix("ERROR:"))
                exception, message, raised_in = known_error
                seen = (error["type"], error["message"], error["raised_in"])
                expected = (exception.__name__, message, raised_in)
                if seen == expected and not error["unfaked"]:
                    raise exception(message)
        pytest.fail(process.stderr)

    line = next(x for x in process.stdout.splitlines() if x.startswith("RESULT:"))
    result = json.loads(line.removeprefix("RESULT:"))
    # pytest.fail, not assert: a harness fault must not satisfy an AssertionError xfail.
    if result["unfaked"]:
        pytest.fail(f"unfaked requests: {result['unfaked']}")
    if not Path(result["library"]).is_relative_to(SRC):
        pytest.fail(f"tested the wrong domolibrary: {result['library']}")
    return result


def link(key: str, entity: str, instance: str, dependencies=(), dependents=()):
    return {
        "key": key,
        "link": LINK_CLASSES[key.split(":")[0]],
        "entity": entity,
        "instance": instance,
        "dependencies": list(dependencies),
        "dependents": list(dependents),
    }


def assert_calls(result: dict, *, subco: set = frozenset(), pubco: set = frozenset()):
    called = {
        instance: {path for who, path in result["calls"] if who == instance}
        for instance in ("subco", "pubco")
    }
    assert called == {"subco": set(subco), "pubco": set(pubco)}


def assert_retrieved_publisher_domain(result: dict):
    assert set(result["retrieved_domains"]) == {"pubco.domo.com"}


def test_federated_dataset_traces_to_publisher_dataset():
    result = run_scenario("dataset_trace", DATASET_CORE)

    assert result["published"] is True
    assert result["is_federated"] == [True, True]
    assert result["links"] == [
        link(
            "DATA_SOURCE:sub-ds",
            DATASET,
            "subco",
            ["SUBSCRIPTION:sub-1", "DATA_SOURCE:pub-ds"],
        ),
        link(
            "SUBSCRIPTION:sub-1",
            SUBSCRIPTION,
            "subco",
            ["PUBLICATION:pub-1"],
            ["DATA_SOURCE:sub-ds"],
        ),
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
            "pubco",
            ["DATA_SOURCE:pub-ds"],
            ["SUBSCRIPTION:sub-1"],
        ),
        link(
            "DATA_SOURCE:pub-ds",
            DATASET,
            "pubco",
            ["DATA_SOURCE:pub-src"],
            ["PUBLICATION:pub-1", "DATA_SOURCE:sub-ds"],
        ),
        link(
            "DATA_SOURCE:pub-src",
            DATASET,
            "pubco",
            dependents=["DATA_SOURCE:pub-ds"],
        ),
    ]
    assert_calls(
        result,
        subco={dataset_path("sub-ds"), lineage_path("DATA_SOURCE/sub-ds"), SUMMARIES},
        pubco={
            ASSOCIATIONS,
            ONE_PUBLICATION,
            dataset_path("pub-ds"),
            dataset_path("pub-src"),
            lineage_path("DATA_SOURCE/pub-ds"),
        },
    )
    assert_retrieved_publisher_domain(result)


def test_non_federated_dataset_is_not_traced_to_the_publisher():
    result = run_scenario("dataset_not_federated", DATASET_CORE)

    # An explicit publish check still finds the subscription; get() ignores it.
    assert result["published"] is True
    assert result["is_federated"] == [False, False]
    assert result["links"] == [link("DATA_SOURCE:sub-ds", DATASET, "subco")]
    assert_calls(
        result,
        subco={dataset_path("sub-ds"), lineage_path("DATA_SOURCE/sub-ds"), SUMMARIES},
        pubco={ASSOCIATIONS},
    )


CARD_THROUGH_PAGE = [
    link("CARD:111", CARD, "subco", ["SUBSCRIPTION:sub-1"]),
    link(
        "SUBSCRIPTION:sub-1",
        SUBSCRIPTION,
        "subco",
        ["PUBLICATION:pub-1"],
        ["CARD:111"],
    ),
    link(
        "PUBLICATION:pub-1",
        PUBLICATION,
        "pubco",
        ["PAGE:901"],
        ["SUBSCRIPTION:sub-1"],
    ),
    link("PAGE:901", PAGE, "pubco", ["CARD:911"], ["PUBLICATION:pub-1"]),
    link(
        "CARD:911",
        CARD,
        "pubco",
        ["DATA_SOURCE:pub-ds"],
        ["PAGE:901", "CARD:111"],
    ),
    link("DATA_SOURCE:pub-ds", DATASET, "pubco", dependents=["CARD:911"]),
]


@pytest.mark.xfail(
    strict=True,
    raises=KeyError,
    reason=(
        "Loading the card's page imports DomoPage.lineage, which registers the "
        "SUBSCRIPTION link class without DomoEverywhere.core, so the entity "
        "registry has no 'SUBSCRIPTION'."
    ),
)
def test_card_published_through_a_page_importing_only_the_card():
    result = run_scenario(
        "card_listed", CARD_CORE, known_error=UNREGISTERED_SUBSCRIPTION
    )

    assert result["links"] == CARD_THROUGH_PAGE


def test_card_published_through_a_page():
    result = run_scenario("card_listed", CARD_CORE, EVERYWHERE_CORE)

    assert result["published"] is True
    assert result["links"] == CARD_THROUGH_PAGE
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS | {lineage_path("CARD/111"), SUMMARIES},
        pubco=PUBLISHER_CARD_CALLS | {ASSOCIATIONS, ONE_PUBLICATION},
    )
    assert_retrieved_publisher_domain(result)


def test_card_missing_from_the_associations_is_reported_unpublished():
    # Only the page is listed. Discovery matches on the card's own id, so the
    # indirect (through-the-page) resolution is never reached.
    result = run_scenario("card_unlisted", CARD_CORE, EVERYWHERE_CORE)

    assert result["published"] is False
    assert result["links"] == [link("CARD:111", CARD, "subco")]
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS | {lineage_path("CARD/111"), SUMMARIES},
        pubco={ASSOCIATIONS},
    )


def test_publication_lineage_over_a_page_and_a_dataset():
    result = run_scenario("publication_page_dataset", EVERYWHERE_CORE)

    # The publication API's content type is DATASET, not DATA_SOURCE.
    assert result["content"] == [["PAGE", PAGE], ["DATASET", DATASET]]
    # The page contributes its whole graph; the dataset only its upstream.
    assert result["links"] == [
        link("PAGE:901", PAGE, "pubco", ["CARD:911"]),
        link("CARD:911", CARD, "pubco", ["DATA_SOURCE:pub-ds"]),
        link("DATA_SOURCE:pub-ds", DATASET, "pubco", dependents=["CARD:911"]),
        link(
            "DATA_SOURCE:pub-src",
            DATASET,
            "pubco",
            dependents=["DATA_SOURCE:pub-ds"],
        ),
    ]
    assert_calls(
        result,
        pubco=PUBLISHER_CARD_CALLS
        | {
            ONE_PUBLICATION,
            dataset_path("pub-src"),
            lineage_path("DATA_SOURCE/pub-ds"),
        },
    )


@pytest.mark.xfail(
    strict=True,
    raises=AttributeError,
    reason=(
        "DomoLineage_Publication calls _get_immediate_lineage on each content "
        "item, and DomoLineage_Card does not define it."
    ),
)
def test_publication_lineage_over_a_page_a_card_and_a_dataset():
    result = run_scenario(
        "publication_mixed", EVERYWHERE_CORE, known_error=NO_CARD_IMMEDIATE_LINEAGE
    )

    assert "DATA_SOURCE:pub-ds" in [x["key"] for x in result["links"]]


def test_subscription_lineage_for_a_subscriber_dataset():
    result = run_scenario("subscription_dataset", EVERYWHERE_CORE, DATASET_CORE)

    # Pins today's DEFECTIVE output: pub-ds appears twice, and the first of the
    # two (built from the publisher entity's whole lineage) depends on itself.
    assert result["links"] == [
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
            "pubco",
            ["DATA_SOURCE:pub-ds", "DATA_SOURCE:pub-src"],
        ),
        link(
            "DATA_SOURCE:pub-ds",
            DATASET,
            "pubco",
            ["DATA_SOURCE:pub-ds", "DATA_SOURCE:pub-src"],
        ),
        link("DATA_SOURCE:pub-ds", DATASET, "pubco", ["DATA_SOURCE:pub-src"]),
        link(
            "DATA_SOURCE:pub-src",
            DATASET,
            "pubco",
            dependents=["DATA_SOURCE:pub-ds"],
        ),
    ]
    assert_calls(
        result,
        subco={dataset_path("sub-ds"), ONE_SUBSCRIPTION},
        pubco={
            ASSOCIATIONS,
            ONE_PUBLICATION,
            dataset_path("pub-ds"),
            dataset_path("pub-src"),
            lineage_path("DATA_SOURCE/pub-ds"),
        },
    )
    assert_retrieved_publisher_domain(result)


def test_subscription_lineage_for_a_card_on_a_published_page():
    result = run_scenario("subscription_card", EVERYWHERE_CORE, CARD_CORE)

    # Pins today's DEFECTIVE output: CARD:911 appears twice and the first of the
    # two depends on itself.
    # The card is matched by title on the published page. The publication depends
    # on that card, then on the page content's own graph (page, card, dataset);
    # PAGE:901 is a dependency only and is not in the returned list.
    assert result["links"] == [
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
            "pubco",
            ["CARD:911", "PAGE:901", "CARD:911", "DATA_SOURCE:pub-ds"],
        ),
        link("CARD:911", CARD, "pubco", ["CARD:911", "DATA_SOURCE:pub-ds"]),
        link("CARD:911", CARD, "pubco", ["DATA_SOURCE:pub-ds"]),
        link("DATA_SOURCE:pub-ds", DATASET, "pubco", dependents=["CARD:911"]),
    ]
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS | {ONE_SUBSCRIPTION},
        pubco=PUBLISHER_CARD_CALLS | {ASSOCIATIONS, ONE_PUBLICATION},
    )
    assert_retrieved_publisher_domain(result)


def test_downstream_of_a_published_dataset_with_parent_auth():
    result = run_scenario("downstream", DATASET_CORE)

    # Pins today's DEFECTIVE output: the association row found for this dataset is
    # added as a subscriber-side dependent of itself, so sub-ds depends on sub-ds.
    assert result["links"] == [
        link(
            "DATA_SOURCE:sub-ds",
            DATASET,
            "subco",
            ["SUBSCRIPTION:sub-1", "DATA_SOURCE:sub-ds"],
            ["CARD:111", "DATA_SOURCE:sub-ds"],
        ),
        link("CARD:111", CARD, "subco", ["DATA_SOURCE:sub-ds"]),
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
            "pubco",
            dependents=["SUBSCRIPTION:sub-1"],
        ),
        link(
            "SUBSCRIPTION:sub-1",
            SUBSCRIPTION,
            "subco",
            ["PUBLICATION:pub-1"],
            ["DATA_SOURCE:sub-ds"],
        ),
    ]
    assert result["immediate_dependents"] == ["CARD:111", "DATA_SOURCE:sub-ds"]
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS
        | {dataset_path("sub-ds"), lineage_path("DATA_SOURCE/sub-ds"), SUMMARIES},
        pubco={ASSOCIATIONS, ONE_PUBLICATION},
    )


@pytest.mark.parametrize(
    ("scenario", "entry_modules"),
    [
        pytest.param(
            "subscription_dataset",
            (EVERYWHERE_CORE, DATASET_CORE),
            id="subscription_dataset",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="pub-ds is listed twice and one copy depends on itself.",
            ),
        ),
        pytest.param(
            "subscription_card",
            (EVERYWHERE_CORE, CARD_CORE),
            id="subscription_card",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="CARD:911 is listed twice and one copy depends on itself.",
            ),
        ),
        pytest.param(
            "downstream",
            (DATASET_CORE,),
            id="downstream",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="sub-ds is its own dependency and dependent.",
            ),
        ),
    ],
)
def test_graph_has_unique_nodes_and_no_self_edges(scenario, entry_modules):
    links = run_scenario(scenario, *entry_modules)["links"]

    keys = [x["key"] for x in links]
    self_edges = [
        x["key"] for x in links if x["key"] in x["dependencies"] + x["dependents"]
    ]
    assert (len(keys), self_edges) == (len(set(keys)), [])
