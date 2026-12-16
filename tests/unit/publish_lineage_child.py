"""Run one Publish lineage scenario in a fresh interpreter, with Domo's HTTP faked.

Run by ``publish_lineage_tests.py`` as
``python publish_lineage_child.py <scenario> <entry module>...``.

Only the entry modules a user would import are loaded (plus ``DomoTokenAuth``),
and entity classes are reported as strings, so nothing here changes which modules
the library itself imports. The fake sits at the httpx transport: the real routes,
``get_data`` and auth headers all run.
"""

import asyncio
import importlib
import json
import sys
import traceback
from collections import Counter
from pathlib import Path

import httpx

from domolibrary.auth.token import DomoTokenAuth

PUB = "pubco"
SUB = "subco"
RESULT_MARKER = "RESULT:"
ERROR_MARKER = "ERROR:"

# Domo's subscription summaries name the publication and count what was
# delivered; they list no objects. The counts differ from the publisher's
# association rows on purpose: nothing says they match.
SUBSCRIPTION = {
    "id": "sub-1",
    "subscriptionId": "sub-1",
    "publicationId": "pub-1",
    "subscriberDomain": f"{SUB}.domo.com",
    "publisherDomain": f"{PUB}.domo.com",
    "status": "ACTIVE",
    "cards": 2,
    "datasets": 1,
    "pages": 1,
    "dataApps": 0,
}


class UnfakedRequestError(Exception):
    """A request the fake has no answer for.

    Deliberately not a ValueError, KeyError, DomoError or any other type the
    library catches, so a missing fake cannot turn into "not published".
    """


CALLS: list[list[str]] = []
UNFAKED: list[str] = []
RETRIEVED_DOMAINS: list[str] = []
URLS: list[list[str]] = []
MAX_IN_FLIGHT: Counter = Counter()


# A dataset delivered by publish and a federated one share this type.
DELIVERED_TYPE = "domo-federateddata"


def dataset(dataset_id: str, name: str, *, transport: str = "CONNECTOR") -> dict:
    kind = DELIVERED_TYPE if transport == "PUBLISH" else "api"
    return {
        "id": dataset_id,
        "name": name,
        "rowCount": 1,
        "columnCount": 1,
        "type": kind,
        "displayType": kind,
        "dataProviderType": kind,
        "transportType": transport,
    }


def datasource(dataset_id: str, kind: str) -> dict:
    return {
        "dataSourceId": dataset_id,
        "dataType": kind,
        "providerType": kind,
        "displayType": kind,
    }


def card(
    card_id: str,
    title: str,
    *,
    pages: tuple[str, ...] = (),
    datasources: tuple[dict, ...] = (),
) -> dict:
    """A card. Domo marks nothing on it; a text card has no datasource."""
    return {
        "id": card_id,
        "title": title,
        "type": "kpi" if datasources else "text",
        "datasources": list(datasources),
        "pages": [{"id": page_id} for page_id in pages],
    }


def page(
    page_id: str, card_id: str, *, locked: bool = False, title: str = "Sales page"
) -> dict:
    return {
        "id": page_id,
        "title": title,
        "locked": locked,
        "page": {"parentPageId": None, "owners": []},
        "collections": [],
        "cards": [{"id": card_id}],
    }


def node(entity_type: str, entity_id: str, parents=(), children=()) -> dict:
    return {
        "type": entity_type,
        "id": entity_id,
        "parents": [{"type": t, "id": i} for t, i in parents],
        "children": [{"type": t, "id": i} for t, i in children],
    }


def lineage(*nodes: dict) -> dict:
    return {f"{n['type']}:{n['id']}": n for n in nodes}


def publication(*content: tuple[str, str]) -> dict:
    return {
        "id": "pub-1",
        "name": "Publication",
        "description": "",
        "created": None,
        "isV2": True,
        "content": {},
        "subscriptionAuthorizations": [],
        "children": [
            {
                "id": f"content-{object_id}",
                "created": None,
                "isV2": True,
                "useDirectContent": False,
                "content": {
                    "type": content_type,
                    "domoObjectId": object_id,
                    "domain": f"{PUB}.domo.com",
                },
            }
            for content_type, object_id in content
        ],
    }


def association(content_type: str, publisher_id: str, subscriber_id: str) -> dict:
    return {
        "contentType": content_type,
        "publisherObjectId": publisher_id,
        "subscriberObjectId": subscriber_id,
        "subscriberDomain": f"{SUB}.domo.com",
    }


# Publisher side shared by every scenario: dataset pub-src feeds dataset pub-ds,
# which feeds card 911 on page 901. Card 912 is a text card.
PUBLISHER = {
    "datasets": {
        "pub-ds": dataset("pub-ds", "Sales"),
        "pub-src": dataset("pub-src", "Sales source"),
    },
    "cards": {
        "911": card(
            "911",
            "Revenue",
            pages=("901",),
            datasources=(datasource("pub-ds", "api"),),
        ),
        "912": card("912", "Notes"),
    },
    "pages": {"901": page("901", "911")},
    "upstream": {
        "DATA_SOURCE/pub-ds": lineage(
            node("DATA_SOURCE", "pub-ds", parents=[("DATA_SOURCE", "pub-src")]),
            node("DATA_SOURCE", "pub-src", children=[("DATA_SOURCE", "pub-ds")]),
        ),
        "DATA_SOURCE/pub-src": lineage(node("DATA_SOURCE", "pub-src")),
        "CARD/911": lineage(
            node("CARD", "911", parents=[("DATA_SOURCE", "pub-ds")]),
            node("DATA_SOURCE", "pub-ds", children=[("CARD", "911")]),
        ),
        "CARD/912": lineage(node("CARD", "912")),
        "DATA_APP/1101": lineage(node("DATA_APP", "1101")),
    },
}

SUBSCRIBER = {
    "datasets": {
        "sub-ds": dataset("sub-ds", "Sales", transport="PUBLISH"),
        "local-ds": dataset("local-ds", "Local only"),
    },
    "cards": {
        "111": card(
            "111",
            "Revenue",
            pages=("201",),
            datasources=(datasource("sub-ds", DELIVERED_TYPE),),
        ),
        "112": card("112", "Notes"),
        "113": card("113", "Local only", datasources=(datasource("local-ds", "api"),)),
        "114": card("114", "Local note"),
        # Built here, with the title of the card the publisher delivers.
        "115": card("115", "Revenue", datasources=(datasource("local-ds", "api"),)),
    },
    "pages": {
        "201": page("201", "111", locked=True),
        "202": page("202", "113", title="Local page"),
        "203": page("203", "115"),
    },
    "upstream": {
        "DATA_SOURCE/sub-ds": lineage(node("DATA_SOURCE", "sub-ds")),
        "CARD/111": lineage(node("CARD", "111")),
        "CARD/112": lineage(node("CARD", "112")),
        "CARD/113": lineage(node("CARD", "113")),
        "CARD/114": lineage(node("CARD", "114")),
        "CARD/115": lineage(node("CARD", "115")),
        "DATA_SOURCE/local-ds": lineage(node("DATA_SOURCE", "local-ds")),
    },
    "downstream": {
        "DATA_SOURCE/sub-ds": lineage(
            node("DATA_SOURCE", "sub-ds", children=[("CARD", "111")]),
            node("CARD", "111", parents=[("DATA_SOURCE", "sub-ds")]),
        ),
    },
}

# Publication ``children`` are the top-level items only; the association rows
# are the expanded manifest.
DATASET_PUBLICATION = publication(("DATASET", "pub-ds"))
DATASET_ROWS = [association("DATA_SOURCE", "pub-ds", "sub-ds")]
PAGE_PUBLICATION = publication(("PAGE", "901"))
PAGE_ROWS = [
    association("PAGE", "901", "201"),
    association("CARD", "911", "111"),
    association("CARD", "912", "112"),
    association("DATA_SOURCE", "pub-ds", "sub-ds"),
    association("FORM", "form-1", "form-2"),
]


def app(app_id: str, view_id: str) -> dict:
    return {
        "dataAppId": app_id,
        "title": "Sales app",
        "locked": False,
        "owners": [],
        "views": [{"viewId": view_id}],
    }


APP_ROWS = [
    association("DATA_SOURCE", "pub-ds", "sub-ds"),
    association("DATA_SOURCE", "pub-src", "sub-src"),
    association("DATA_APP", "1101", "2101"),
]


# A page of cards, most of them on delivered data.
WIDE = range(10)
for i in WIDE:
    delivered = i < 8
    PUBLISHER["cards"][f"92{i}"] = card(
        f"92{i}",
        f"Wide {i}",
        pages=("902",),
        datasources=(datasource("pub-ds", "api"),),
    )
    PUBLISHER["upstream"][f"CARD/92{i}"] = lineage(
        node("CARD", f"92{i}", parents=[("DATA_SOURCE", "pub-ds")]),
        node("DATA_SOURCE", "pub-ds", children=[("CARD", f"92{i}")]),
    )
    SUBSCRIBER["cards"][f"12{i}"] = card(
        f"12{i}",
        f"Wide {i}",
        pages=("204",),
        datasources=(
            datasource("sub-ds", DELIVERED_TYPE)
            if delivered
            else datasource("local-ds", "api"),
        ),
    )
    SUBSCRIBER["upstream"][f"CARD/12{i}"] = lineage(node("CARD", f"12{i}"))
for book, page_id, prefix, locked in (
    (PUBLISHER, "902", "92", False),
    (SUBSCRIBER, "204", "12", True),
):
    book["pages"][page_id] = page(page_id, f"{prefix}0", locked=locked, title="Wide")
    book["pages"][page_id]["cards"] = [{"id": f"{prefix}{i}"} for i in WIDE]


def world(scenario: str) -> dict:
    """The publication and the association rows each scenario sees.

    Observed, unverified elsewhere: ``subscriberObjectId`` is empty on every
    row. A ``_filled`` scenario is an instance that does fill it.
    """
    name = scenario.removesuffix("_filled")
    if name == "trace_page_wide":
        rows = [association("PAGE", "902", "204")]
        rows += [association("CARD", f"92{i}", f"12{i}") for i in range(8)]
        rows += [association("DATA_SOURCE", "pub-ds", "sub-ds")]
        rows = [{**row, "subscriberObjectId": ""} for row in rows]
        return {"publication": publication(("PAGE", "902")), "rows": rows}
    if name.startswith(
        ("card_", "trace_card", "trace_page", "probe_card", "match_card")
    ):
        content, rows = PAGE_PUBLICATION, list(PAGE_ROWS)
        if name == "card_unlisted":
            rows = [row for row in rows if row["publisherObjectId"] != "911"]
    elif name == "publication_page_dataset":
        content, rows = publication(("PAGE", "901"), ("DATASET", "pub-ds")), []
    elif name == "publication_mixed":
        content = publication(
            ("PAGE", "901"),
            ("CARD", "911"),
            ("DATASET", "pub-ds"),
            ("ORG_TEMPLATE", "tmpl-1"),
        )
        rows = []
    elif name in ("publication_app", "subscription_app", "subscription_app_refused"):
        content = publication(
            ("DATASET", "pub-ds"), ("DATASET", "pub-src"), ("DATA_APP", "1101")
        )
        rows = list(APP_ROWS)
    elif name == "subscription_card":
        content, rows = PAGE_PUBLICATION, list(PAGE_ROWS)
    else:
        content, rows = DATASET_PUBLICATION, list(DATASET_ROWS)
        if name == "dataset_ambiguous":
            rows.append(association("DATA_SOURCE", "pub-twin", "other"))

    if not scenario.endswith("_filled"):
        rows = [{**row, "subscriberObjectId": ""} for row in rows]
    return {"publication": content, "rows": rows}


class FakeDomo:
    def __init__(self, scenario: str):
        self.world = world(scenario)
        self.unsubscribed = scenario.endswith("_unsubscribed")
        self.instances = {PUB: PUBLISHER, SUB: SUBSCRIBER}
        if scenario == "dataset_ambiguous":
            twin = dataset("pub-twin", "Sales")
            self.instances[PUB] = {
                **PUBLISHER,
                "datasets": {**PUBLISHER["datasets"], "pub-twin": twin},
            }
        self.lineage_refused = scenario == "subscription_app_refused"
        transport = None
        if scenario.startswith(("dataset_not_federated", "trace_dataset_local")):
            transport = "CONNECTOR"
        elif scenario == "trace_dataset_federated":
            transport = "FEDERATED"
        if transport:
            changed = dataset("sub-ds", "Sales", transport=transport)
            self.instances = {
                PUB: PUBLISHER,
                SUB: {**SUBSCRIBER, "datasets": {"sub-ds": changed}},
            }

    def body(self, instance: str, path: str, query: httpx.QueryParams):
        data = self.instances[instance]
        match instance, path.strip("/").split("/"):
            case _, ["api", "data", "v3", "datasources", dataset_id]:
                return data["datasets"].get(dataset_id)
            case _, ["api", "data", "v1", "lineage", entity_type, entity_id]:
                direction = "downstream" if query["traverseDown"] == "true" else None
                return data.get(direction or "upstream", {}).get(
                    f"{entity_type}/{entity_id}"
                )
            case "pubco", ["api", "content", "v1", "dataapps", "1101"]:
                return app("1101", "901")
            case "subco", ["api", "content", "v1", "dataapps", "2101"]:
                return app("2101", "201")
            case _, ["api", "content", "v1", "cards"]:
                urns = query["urns"].split(",")
                return [data["cards"][u] for u in urns if u in data["cards"]] or None
            case _, ["api", "content", "v3", "stacks", page_id, "cards"]:
                return data["pages"].get(page_id)
            case "subco", ["api", "publish", "v2", "subscription", "summaries"]:
                return [] if self.unsubscribed else [SUBSCRIPTION]
            case "pubco", ["api", "publish", "v2", "publication", "pub-1"]:
                return self.world["publication"]
            case "pubco", [
                "api",
                "publish",
                "v2",
                "associations",
                "pub-1",
                "subscribers",
                "subco.domo.com",
            ]:
                return self.world["rows"]
        return None

    async def handle(self, request: httpx.Request) -> httpx.Response:
        instance = request.url.host.removesuffix(".domo.com")
        token = request.headers.get("x-domo-developer-token")
        described = f"{request.method} {instance} {request.url.path}"
        body = None
        if request.method == "GET" and token == f"{instance}-token":
            body = self.body(instance, request.url.path, request.url.params)
        if body is None:
            UNFAKED.append(f"{described} {request.url.query.decode()} token={token}")
            raise UnfakedRequestError(UNFAKED[-1])
        CALLS.append([instance, request.url.path])
        if self.lineage_refused and "/lineage/DATA_APP/" in request.url.path:
            return httpx.Response(400, json={"message": "unknown"}, request=request)
        return httpx.Response(200, json=body, request=request)


def make_auth(instance: str) -> DomoTokenAuth:
    return DomoTokenAuth(domo_instance=instance, domo_access_token=f"{instance}-token")


PUB_AUTH = make_auth(PUB)
SUB_AUTH = make_auth(SUB)


async def retrieve_publisher_auth(publisher_domain: str) -> DomoTokenAuth:
    RETRIEVED_DOMAINS.append(publisher_domain)
    return PUB_AUTH


def class_name(obj) -> str | None:
    if obj is None:
        return None
    return f"{type(obj).__module__.removeprefix('domolibrary.classes.')}.{type(obj).__qualname__}"


def key(link) -> str:
    return f"{link.type}:{link.id}"


def graph(links) -> list[dict]:
    return [
        {
            "key": key(link),
            "link": type(link).__name__,
            "entity": class_name(link.entity),
            "instance": link.entity.auth.domo_instance if link.entity else None,
            "dependencies": [key(dep) for dep in link.dependencies],
            "dependents": [key(dep) for dep in link.dependents],
        }
        for link in links
    ]


def describe_gaps(lineage) -> list[list[str]]:
    return [[g.reason.value, g.entity_type, g.entity_id] for g in lineage.gaps]


async def dataset_trace(modules) -> dict:
    ds = await modules["core"].DomoDataset.get_by_id(auth=SUB_AUTH, dataset_id="sub-ds")
    ds_lineage = await type(ds.Lineage).get_lineage_from_entity(
        ds,
        check_is_published=True,
        parent_auth_retrieval_fn=retrieve_publisher_auth,
    )
    links = await ds_lineage.get(parent_auth_retrieval_fn=retrieve_publisher_auth)
    gaps = describe_gaps(ds_lineage)
    await ds_lineage.get(parent_auth_retrieval_fn=retrieve_publisher_auth)
    return {
        "gaps": gaps,
        "cached_gaps": describe_gaps(ds_lineage),
        "published": ds_lineage.is_published,
        "origin": ds.origin.value,
        "links": graph(links),
    }


async def origin_trace(modules, scenario: str) -> dict:
    """``Lineage.get`` with no explicit publish check first."""
    auth_fn = retrieve_publisher_auth
    if scenario.startswith("trace_dataset"):
        entity = await modules["DomoDataset"].DomoDataset.get_by_id(
            auth=SUB_AUTH, dataset_id="sub-ds"
        )
        if scenario == "trace_dataset_noauth":
            auth_fn = None
    elif scenario.startswith("trace_card"):
        card_id = {
            "trace_card_text": "112",
            "trace_card_note": "114",
            "trace_card_twin": "115",
        }.get(scenario, "113")
        entity = await modules["DomoCard"].DomoCard.get_by_id(
            auth=SUB_AUTH, card_id=card_id
        )
    else:
        page_id = {
            "trace_page_local": "202",
            "trace_page_twin": "203",
            "trace_page_wide": "204",
        }.get(scenario, "201")
        entity = await modules["DomoPage"].DomoPage.get_by_id(
            auth=SUB_AUTH, page_id=page_id
        )
    links = await entity.Lineage.get(parent_auth_retrieval_fn=auth_fn)
    return {
        "origin": entity.origin.value,
        "gaps": describe_gaps(entity.Lineage),
        "links": graph(links),
    }


async def probe_local_twin(modules) -> dict:
    """The publish probe inside ``get_by_id``."""
    card = await modules["DomoCard"].DomoCard.get_by_id(
        auth=SUB_AUTH,
        card_id="115",
        parent_auth_retrieval_fn=retrieve_publisher_auth,
    )
    return {"origin": card.origin.value, "gaps": describe_gaps(card.Lineage)}


async def match_local_twin(modules) -> dict:
    card = await modules["DomoCard"].DomoCard.get_by_id(auth=SUB_AUTH, card_id="115")
    pub = await modules["DomoEverywhere"].DomoPublication.get_by_id(
        publication_id="pub-1", auth=PUB_AUTH
    )
    match = await pub.match_publisher(card, "subco.domo.com")
    return {"origin": card.origin.value, "publisher_id": match.publisher_id}


async def card_trace(modules) -> dict:
    subscriber_card = await modules["DomoCard"].DomoCard.get_by_id(
        auth=SUB_AUTH, card_id="111"
    )
    published = await subscriber_card.Lineage.check_is_published(
        parent_auth_retrieval_fn=retrieve_publisher_auth
    )
    links = await subscriber_card.Lineage.get(
        parent_auth_retrieval_fn=retrieve_publisher_auth
    )
    return {"published": published, "links": graph(links)}


async def publication_trace(modules) -> dict:
    pub = await modules["DomoEverywhere"].DomoPublication.get_by_id(
        publication_id="pub-1", auth=PUB_AUTH
    )
    links = await pub.Lineage.get()
    return {
        "gaps": describe_gaps(pub.Lineage),
        "content": [[c.entity_type, class_name(c.entity)] for c in pub.content],
        "links": graph(links),
    }


async def subscription_trace(modules, scenario: str) -> dict:
    if scenario.startswith("subscription_card"):
        entity = await modules["DomoCard"].DomoCard.get_by_id(
            auth=SUB_AUTH, card_id="111"
        )
    elif scenario.startswith("subscription_app"):
        entity = await modules["DomoAppStudio"].DomoAppStudio.get_by_id(
            auth=SUB_AUTH, appstudio_id="2101"
        )
    else:
        entity = await modules["DomoDataset"].DomoDataset.get_by_id(
            auth=SUB_AUTH, dataset_id="sub-ds"
        )
    subscription = await modules["DomoEverywhere"].DomoSubscription.get_by_id(
        auth=SUB_AUTH, subscription_id="sub-1"
    )
    # There is no public setter; Lineage.get reads this key from the raw payload.
    subscription.raw = {**subscription.raw, "_subscriber_entity": entity}
    links = await subscription.Lineage.get(
        parent_auth_retrieval_fn=retrieve_publisher_auth
    )
    return {
        "origin": entity.origin.value,
        "gaps": describe_gaps(subscription.Lineage),
        "links": graph(links),
    }


async def downstream_trace(modules) -> dict:
    ds = await modules["core"].DomoDataset.get_by_id(auth=SUB_AUTH, dataset_id="sub-ds")
    await ds.Lineage.check_is_published(
        parent_auth_retrieval_fn=retrieve_publisher_auth
    )
    links = await ds.Lineage.get_downstream(parent_auth=PUB_AUTH)
    return {
        "links": graph(links),
        "immediate_dependents": [key(x) for x in ds.Lineage.immediate_dependents],
    }


async def run(scenario: str, entry_modules: list[str]) -> dict:
    # "domolibrary.classes.DomoCard.core" is reachable as "DomoCard" and "core".
    modules = {}
    for name in entry_modules:
        module = importlib.import_module(name)
        modules[name.split(".")[-2]] = module
        modules[name.split(".")[-1]] = module

    if scenario.startswith("trace_"):
        return await origin_trace(modules, scenario)
    if scenario.startswith("probe_card"):
        return await probe_local_twin(modules)
    if scenario.startswith("match_card"):
        return await match_local_twin(modules)
    if scenario.startswith("dataset_"):
        return await dataset_trace(modules)
    if scenario.startswith("card_"):
        return await card_trace(modules)
    if scenario.startswith("publication_"):
        return await publication_trace(modules)
    if scenario.startswith("subscription_"):
        return await subscription_trace(modules, scenario)
    if scenario.startswith("downstream"):
        return await downstream_trace(modules)
    raise ValueError(f"unknown scenario {scenario!r}")


def report_error(exc_type, exc, tb) -> None:
    sys.__excepthook__(exc_type, exc, tb)
    frame = traceback.extract_tb(tb)[-1]
    error = {
        "type": exc_type.__name__,
        "message": str(exc),
        "raised_in": f"{Path(frame.filename).parent.name}/{Path(frame.filename).name}:{frame.name}",
        "unfaked": UNFAKED,
    }
    print(ERROR_MARKER + json.dumps(error), file=sys.stderr, flush=True)


def main() -> None:
    sys.excepthook = report_error
    scenario, *entry_modules = sys.argv[1:]
    fake = FakeDomo(scenario)

    in_flight: Counter = Counter()

    async def handle_async_request(_transport, request):
        instance = request.url.host.removesuffix(".domo.com")
        URLS.append([instance, f"{request.url.path}?{request.url.query.decode()}"])
        in_flight[instance] += 1
        MAX_IN_FLIGHT[instance] = max(MAX_IN_FLIGHT[instance], in_flight[instance])
        # Yield, so that requests made together are seen together.
        await asyncio.sleep(0.005)
        try:
            return await fake.handle(request)
        finally:
            in_flight[instance] -= 1

    httpx.AsyncHTTPTransport.handle_async_request = handle_async_request

    result = asyncio.run(run(scenario, entry_modules))
    result.update(
        calls=CALLS,
        urls=URLS,
        max_in_flight=MAX_IN_FLIGHT,
        unfaked=UNFAKED,
        retrieved_domains=RETRIEVED_DOMAINS,
        library=importlib.import_module("domolibrary").__file__,
    )
    print(RESULT_MARKER + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
