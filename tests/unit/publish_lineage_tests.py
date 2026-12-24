"""Characterize Domo Publish lineage as it behaves today, offline.

Each case runs ``publish_lineage_child.py`` in a fresh interpreter that imports
only the entry modules listed, because which modules get imported changes the
outcome. A fake publisher (``pubco``) and subscriber (``subco``) answer at the
HTTP transport; a request carrying the other instance's token is rejected, so
every call listed against an instance used that instance's auth.

The payloads follow the behaviour recorded in ADR 0002 (observed, unverified
elsewhere) and what the code reads; none is recorded from Domo. Scenarios ending
``_filled`` fill ``subscriberObjectId`` in the association rows; the others leave
it empty. A test marked ``xfail`` states what is wanted and not yet done.
"""

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

CHILD = Path(__file__).with_name("publish_lineage_child.py")
SRC = Path(__file__).resolve().parents[2] / "src"

DATASET_CORE = "domolibrary.classes.DomoDataset.core"
CARD_CORE = "domolibrary.classes.DomoCard.core"
APP_CORE = "domolibrary.classes.DomoAppStudio.core"
PAGE_CORE = "domolibrary.classes.DomoPage.core"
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


def run_scenario(scenario: str, *entry_modules: str) -> dict:
    """Run one scenario in a fresh interpreter."""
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
    result = run_scenario("dataset_trace_filled", DATASET_CORE)

    assert result["published"] is True
    assert result["origin"] == "published"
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
    result = run_scenario("dataset_not_federated_filled", DATASET_CORE)

    # An explicit publish check still finds the subscription; get() ignores it.
    assert result["published"] is True
    assert result["origin"] == "local"
    assert result["links"] == [link("DATA_SOURCE:sub-ds", DATASET, "subco")]
    assert_calls(
        result,
        subco={dataset_path("sub-ds"), lineage_path("DATA_SOURCE/sub-ds"), SUMMARIES},
        pubco={ASSOCIATIONS},
    )


CARD_THROUGH_PAGE = [
    link("CARD:111", CARD, "subco", ["SUBSCRIPTION:sub-1", "CARD:911"]),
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


def test_card_published_through_a_page_importing_only_the_card():
    result = run_scenario("card_listed_filled", CARD_CORE)

    assert result["links"] == CARD_THROUGH_PAGE


def test_card_published_through_a_page():
    result = run_scenario("card_listed_filled", CARD_CORE, EVERYWHERE_CORE)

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
    result = run_scenario("card_unlisted_filled", CARD_CORE, EVERYWHERE_CORE)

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
    # The page contributes its whole graph, the dataset itself and its upstream.
    assert result["links"] == [
        link("PAGE:901", PAGE, "pubco", ["CARD:911"]),
        link("CARD:911", CARD, "pubco", ["DATA_SOURCE:pub-ds"]),
        link(
            "DATA_SOURCE:pub-ds",
            DATASET,
            "pubco",
            ["DATA_SOURCE:pub-src"],
            dependents=["CARD:911"],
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
        pubco=PUBLISHER_CARD_CALLS
        | {
            ONE_PUBLICATION,
            dataset_path("pub-src"),
            lineage_path("DATA_SOURCE/pub-ds"),
        },
    )


def test_publication_lineage_over_a_page_a_card_and_a_dataset():
    result = run_scenario("publication_mixed", EVERYWHERE_CORE)

    assert "DATA_SOURCE:pub-ds" in [x["key"] for x in result["links"]]


def test_publication_lineage_holds_each_published_item_above_its_upstream():
    result = run_scenario("publication_dataset", EVERYWHERE_CORE)

    assert result["links"][0] == link(
        "DATA_SOURCE:pub-ds", DATASET, "pubco", ["DATA_SOURCE:pub-src"]
    )
    assert [x["key"] for x in result["links"]] == [
        "DATA_SOURCE:pub-ds",
        "DATA_SOURCE:pub-src",
    ]
    assert result["gaps"] == []


def test_publication_lineage_reports_an_item_it_cannot_model():
    result = run_scenario("publication_mixed", EVERYWHERE_CORE)

    assert result["gaps"] == [["unmodeled_type", "ORG_TEMPLATE", "tmpl-1"]]


def test_subscription_lineage_for_a_subscriber_dataset():
    result = run_scenario("subscription_dataset_filled", EVERYWHERE_CORE, DATASET_CORE)

    assert result["links"] == [
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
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
        subco={dataset_path("sub-ds"), SUMMARIES},
        pubco={
            ASSOCIATIONS,
            ONE_PUBLICATION,
            dataset_path("pub-ds"),
            dataset_path("pub-src"),
            lineage_path("DATA_SOURCE/pub-ds"),
        },
    )
    assert_retrieved_publisher_domain(result)


def test_a_card_matched_by_a_subscription_trace_is_published():
    result = run_scenario("subscription_card", EVERYWHERE_CORE, CARD_CORE)

    assert result["origin"] == "published"


def test_subscription_lineage_for_a_card_on_a_published_page():
    result = run_scenario("subscription_card_filled", EVERYWHERE_CORE, CARD_CORE)

    # The card is matched by title on the published page. The publication depends
    # on that card, then on the page content's own graph (page, card, dataset);
    # PAGE:901 is a dependency only and is not in the returned list.
    assert result["links"] == [
        link(
            "PUBLICATION:pub-1",
            PUBLICATION,
            "pubco",
            ["CARD:911", "PAGE:901", "DATA_SOURCE:pub-ds"],
        ),
        link("CARD:911", CARD, "pubco", ["DATA_SOURCE:pub-ds"]),
        link("DATA_SOURCE:pub-ds", DATASET, "pubco", dependents=["CARD:911"]),
    ]
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS | {SUMMARIES},
        pubco=PUBLISHER_CARD_CALLS | {ASSOCIATIONS, ONE_PUBLICATION},
    )
    assert_retrieved_publisher_domain(result)


def test_downstream_of_a_published_dataset_with_parent_auth():
    result = run_scenario("downstream_filled", DATASET_CORE)

    # The association row for this dataset is the dataset itself: it depends on
    # the subscription and is not one of its own dependents.
    assert result["links"] == [
        link(
            "DATA_SOURCE:sub-ds",
            DATASET,
            "subco",
            ["SUBSCRIPTION:sub-1"],
            ["CARD:111"],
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
    assert result["immediate_dependents"] == ["CARD:111"]
    assert_calls(
        result,
        subco=SUBSCRIBER_CARD_CALLS
        | {dataset_path("sub-ds"), lineage_path("DATA_SOURCE/sub-ds"), SUMMARIES},
        pubco={ASSOCIATIONS, ONE_PUBLICATION},
    )


def test_published_dataset_traces_when_the_rows_name_no_subscriber_object():
    result = run_scenario("dataset_trace", DATASET_CORE)

    assert "DATA_SOURCE:pub-ds" in [x["key"] for x in result["links"]]
    links = {x["key"]: x for x in result["links"]}
    assert "DATA_SOURCE:pub-ds" in links["DATA_SOURCE:sub-ds"]["dependencies"]
    assert result["gaps"] == []


def test_card_traces_when_the_rows_name_no_subscriber_object():
    result = run_scenario("card_listed", CARD_CORE, EVERYWHERE_CORE)

    assert result["links"] == CARD_THROUGH_PAGE


def test_two_published_datasets_of_one_name_are_no_match():
    result = run_scenario("dataset_ambiguous", DATASET_CORE)

    assert [x["key"] for x in result["links"] if x["instance"] == "pubco"] == []
    assert ["ambiguous_match", "DATA_SOURCE", "sub-ds"] in result["gaps"]


@pytest.mark.parametrize(
    ("scenario", "entry_modules"),
    [
        pytest.param(
            "subscription_dataset_filled",
            (EVERYWHERE_CORE, DATASET_CORE),
            id="subscription_dataset",
        ),
        pytest.param(
            "subscription_card_filled",
            (EVERYWHERE_CORE, CARD_CORE),
            id="subscription_card",
        ),
        pytest.param("downstream_filled", (DATASET_CORE,), id="downstream"),
    ],
)
def test_graph_has_unique_nodes_and_no_self_edges(scenario, entry_modules):
    links = run_scenario(scenario, *entry_modules)["links"]

    keys = [x["key"] for x in links]
    self_edges = [
        x["key"] for x in links if x["key"] in x["dependencies"] + x["dependents"]
    ]
    assert (len(keys), self_edges) == (len(set(keys)), [])


def keys(result) -> list[str]:
    return [x["key"] for x in result["links"]]


def test_publication_lineage_holds_a_published_app():
    result = run_scenario("publication_app", EVERYWHERE_CORE)

    assert {"DATA_SOURCE:pub-ds", "DATA_SOURCE:pub-src", "DATA_APP:1101"} <= set(
        keys(result)
    )
    assert result["gaps"] == []


def test_subscription_lineage_for_a_published_app():
    result = run_scenario("subscription_app", EVERYWHERE_CORE, APP_CORE)

    assert "DATA_APP:1101" in keys(result)
    assert (result["origin"], result["gaps"]) == ("published", [])


def test_an_app_whose_upstream_is_refused_is_a_gap():
    result = run_scenario("subscription_app_refused", EVERYWHERE_CORE, APP_CORE)

    assert "DATA_APP:1101" in keys(result)
    assert result["gaps"] == [["request_refused", "DATA_APP", "1101"]]


@pytest.mark.parametrize(
    ("scenario", "entry_modules"),
    [
        ("trace_card_twin", (CARD_CORE,)),
        ("probe_card_twin", (CARD_CORE,)),
        ("match_card_twin", (EVERYWHERE_CORE, CARD_CORE)),
        ("trace_page_twin", (PAGE_CORE, CARD_CORE)),
    ],
)
def test_local_content_is_not_matched_by_title(scenario, entry_modules):
    result = run_scenario(scenario, *entry_modules)

    assert result.get("origin") == "unknown"
    assert result.get("gaps", []) == []
    assert result.get("publisher_id") is None
    assert ["pubco", "/api/content/v1/cards"] not in result["calls"]
    assert ["pubco", "/api/content/v3/stacks/901/cards"] not in result["calls"]


def test_a_page_trace_reads_each_publisher_url_once_and_a_few_at_a_time():
    result = run_scenario("trace_page_wide", PAGE_CORE, CARD_CORE)

    reads = Counter(url for instance, url in result["urls"] if instance == "pubco")
    assert {url: n for url, n in reads.items() if n > 1} == {}
    assert result["max_in_flight"]["pubco"] <= 6
    assert result["max_in_flight"]["subco"] <= 6
    assert {f"CARD:92{i}" for i in range(8)} <= set(keys(result))
    assert "PAGE:902" in keys(result)
    assert result["gaps"] == []
