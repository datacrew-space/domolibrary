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
from pathlib import Path

import httpx

from domolibrary.auth.token import DomoTokenAuth

PUB = "pubco"
SUB = "subco"
RESULT_MARKER = "RESULT:"
ERROR_MARKER = "ERROR:"

SUBSCRIPTION = {
    "id": "sub-1",
    "subscriptionId": "sub-1",
    "publicationId": "pub-1",
    "domain": f"{SUB}.domo.com",
    "subscriberDomain": f"{SUB}.domo.com",
    "publisherDomain": f"{PUB}.domo.com",
}


class UnfakedRequestError(Exception):
    """A request the fake has no answer for.

    Deliberately not a ValueError, KeyError, DomoError or any other type the
    library catches, so a missing fake cannot turn into "not published".
    """


CALLS: list[list[str]] = []
UNFAKED: list[str] = []
RETRIEVED_DOMAINS: list[str] = []


def dataset(dataset_id: str, *, federated: bool = False) -> dict:
    payload = {"id": dataset_id, "name": dataset_id, "rowCount": 1, "columnCount": 1}
    kind = "federated" if federated else "api"
    return {**payload, "displayType": kind, "dataProviderType": kind}


def card(card_id: str, *, pages: tuple[str, ...] = (), federated: bool = False) -> dict:
    return {
        "id": card_id,
        "title": "Revenue",
        "type": "kpi",
        "isFederated": federated,
        "pages": [{"id": page_id} for page_id in pages],
    }


def page(page_id: str, card_id: str, *, federated: bool = False) -> dict:
    return {
        "id": page_id,
        "title": f"Page {page_id}",
        "isFederated": federated,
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
# which feeds card 911 on page 901.
PUBLISHER = {
    "datasets": {"pub-ds": dataset("pub-ds"), "pub-src": dataset("pub-src")},
    "cards": {"911": card("911", pages=("901",))},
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
    },
}

SUBSCRIBER = {
    "datasets": {"sub-ds": dataset("sub-ds", federated=True)},
    "cards": {"111": card("111", pages=("201",), federated=True)},
    "pages": {"201": page("201", "111", federated=True)},
    "upstream": {
        "DATA_SOURCE/sub-ds": lineage(node("DATA_SOURCE", "sub-ds")),
        "CARD/111": lineage(node("CARD", "111")),
    },
    "downstream": {
        "DATA_SOURCE/sub-ds": lineage(
            node("DATA_SOURCE", "sub-ds", children=[("CARD", "111")]),
            node("CARD", "111", parents=[("DATA_SOURCE", "sub-ds")]),
        ),
    },
}

DATASET_PUBLICATION = publication(("DATASET", "pub-ds"))
DATASET_ROWS = [association("DATA_SOURCE", "pub-ds", "sub-ds")]
PAGE_PUBLICATION = publication(("PAGE", "901"))
PAGE_ROWS = [association("PAGE", "901", "201")]


def world(scenario: str) -> dict:
    """The publication and the association rows each scenario sees."""
    if scenario.startswith("card_"):
        rows = list(PAGE_ROWS)
        if scenario == "card_listed":
            rows.append(association("CARD", "911", "111"))
        return {"publication": PAGE_PUBLICATION, "rows": rows}
    if scenario == "publication_page_dataset":
        content = publication(("PAGE", "901"), ("DATASET", "pub-ds"))
        return {"publication": content, "rows": []}
    if scenario == "publication_mixed":
        content = publication(("PAGE", "901"), ("CARD", "911"), ("DATASET", "pub-ds"))
        return {"publication": content, "rows": []}
    if scenario == "subscription_card":
        return {"publication": PAGE_PUBLICATION, "rows": PAGE_ROWS}
    return {"publication": DATASET_PUBLICATION, "rows": DATASET_ROWS}


class FakeDomo:
    def __init__(self, scenario: str):
        self.world = world(scenario)
        self.instances = {PUB: PUBLISHER, SUB: SUBSCRIBER}
        if scenario == "dataset_not_federated":
            local = {**SUBSCRIBER, "datasets": {"sub-ds": dataset("sub-ds")}}
            self.instances = {PUB: PUBLISHER, SUB: local}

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
            case _, ["api", "content", "v1", "cards"]:
                found = data["cards"].get(query["urns"])
                return [found] if found else None
            case _, ["api", "content", "v3", "stacks", page_id, "cards"]:
                return data["pages"].get(page_id)
            case "subco", ["api", "publish", "v2", "subscription", "summaries"]:
                return [SUBSCRIPTION]
            case "subco", ["api", "publish", "v2", "subscription", "sub-1"]:
                return SUBSCRIPTION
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


async def dataset_trace(modules) -> dict:
    ds = await modules["core"].DomoDataset.get_by_id(auth=SUB_AUTH, dataset_id="sub-ds")
    ds_lineage = await type(ds.Lineage).get_lineage_from_entity(
        ds,
        check_is_published=True,
        parent_auth_retrieval_fn=retrieve_publisher_auth,
    )
    links = await ds_lineage.get(parent_auth_retrieval_fn=retrieve_publisher_auth)
    return {
        "published": ds_lineage.is_published,
        "is_federated": [ds.is_federated, ds_lineage.is_federated],
        "links": graph(links),
    }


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
        "content": [[c.entity_type, class_name(c.entity)] for c in pub.content],
        "links": graph(links),
    }


async def subscription_trace(modules, scenario: str) -> dict:
    if scenario == "subscription_card":
        entity = await modules["DomoCard"].DomoCard.get_by_id(
            auth=SUB_AUTH, card_id="111"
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
    return {"links": graph(links)}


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

    if scenario.startswith("dataset_"):
        return await dataset_trace(modules)
    if scenario.startswith("card_"):
        return await card_trace(modules)
    if scenario.startswith("publication_"):
        return await publication_trace(modules)
    if scenario.startswith("subscription_"):
        return await subscription_trace(modules, scenario)
    if scenario == "downstream":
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

    async def handle_async_request(_transport, request):
        return await fake.handle(request)

    httpx.AsyncHTTPTransport.handle_async_request = handle_async_request

    result = asyncio.run(run(scenario, entry_modules))
    result.update(
        calls=CALLS,
        unfaked=UNFAKED,
        retrieved_domains=RETRIEVED_DOMAINS,
        library=importlib.import_module("domolibrary").__file__,
    )
    print(RESULT_MARKER + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
