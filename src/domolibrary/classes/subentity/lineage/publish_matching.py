"""Find which publisher object a subscriber object is a copy of (ADR 0002).

Observed, unverified elsewhere: nothing Domo returned links the two. A
subscription names the publisher and the publication, the publisher's
association rows list what that publication delivers, and their
``subscriberObjectId`` came back empty, which leaves the name.
"""

from __future__ import annotations

__all__ = ["fetch_manifest", "match_in_manifest", "subscriber_host"]

from ....auth.base import DomoAuth
from ....base.exceptions import DomoError
from ....client.context import RouteContext
from ....routes import appstudio as appstudio_routes
from ....routes import card as card_routes
from ....routes.dataset import core as dataset_routes
from ....routes.page import core as page_routes
from ....routes.publish import content as publish_routes_content
from ....utils import chunk_execution as dmce
from ....utils.logging.colored_logger import get_colored_logger
from .publish_models import PublisherMatch, PublishManifest, normalise_type

logger = get_colored_logger()

_NAMED_TYPES = frozenset({"CARD", "DATA_SOURCE", "PAGE", "DATA_APP"})


def subscriber_host(subscriber_domain: str) -> str:
    """The subscriber's host name, ``<instance>.domo.com``."""
    if subscriber_domain.lower().endswith(".domo.com"):
        return subscriber_domain
    return f"{subscriber_domain}.domo.com"


async def fetch_manifest(
    *,
    publisher_auth: DomoAuth,
    publication_id: str,
    subscriber_domain: str,
    context: RouteContext | None = None,
) -> PublishManifest:
    """Read what a publication delivers to one subscriber."""
    host = subscriber_host(subscriber_domain)
    res = await publish_routes_content.get_subscriber_content_details(
        auth=publisher_auth,
        publication_id=publication_id,
        subscriber_instance=host,
        context=context,
    )
    return PublishManifest.from_rows(publication_id, host, res.response or [])


async def _read_name(
    entity_type: str,
    entity_id: str,
    auth: DomoAuth,
    context: RouteContext | None,
) -> tuple[str, str | None]:
    try:
        if entity_type == "DATA_SOURCE":
            res = await dataset_routes.get_dataset_by_id(
                entity_id, auth, context=context
            )
            return entity_id, res.response.get("name")
        if entity_type == "PAGE":
            res = await page_routes.get_page_by_id(auth, entity_id, context=context)
        else:
            res = await appstudio_routes.get_appstudio_by_id(
                auth, entity_id, context=context
            )
        return entity_id, res.response.get("title")
    except DomoError as exc:
        await logger.warning(f"Publisher {entity_type} {entity_id} not read: {exc}")
        return entity_id, None


async def _read_names(
    entity_type: str,
    ids: list[str],
    auth: DomoAuth,
    context: RouteContext | None,
) -> dict[str, str]:
    """The publisher's name or title for each ID; an ID left out was not read."""
    if not ids:
        return {}

    if entity_type == "CARD":
        try:
            res = await card_routes.get_cards_by_ids(ids, auth, context=context)
        except DomoError as exc:
            await logger.warning(f"Publisher cards {ids} not read: {exc}")
            return {}
        return {
            str(card["id"]): card["title"] for card in res.response if "title" in card
        }

    pairs = await dmce.gather_with_concurrency(
        *[_read_name(entity_type, i, auth, context) for i in ids], n=10
    )
    return {entity_id: name for entity_id, name in pairs if name is not None}


async def match_in_manifest(
    manifest: PublishManifest,
    *,
    entity_type: str,
    subscriber_id: str,
    subscriber_name: str | None,
    publisher_auth: DomoAuth,
    context: RouteContext | None = None,
) -> PublisherMatch:
    """Match a subscriber object among the manifest's items of the same type.

    Domo's object ID decides when the rows carry it. Otherwise the name must be
    equal to exactly one item whose row names no subscriber object, and every
    such item's name must have been read.
    """
    entity_type = normalise_type(entity_type)
    items = manifest.of_type(entity_type)

    by_id = tuple(
        dict.fromkeys(
            x.publisher_id for x in items if x.subscriber_id == str(subscriber_id)
        )
    )
    if by_id:
        return PublisherMatch(by_id[0] if len(by_id) == 1 else None, "domo_id", by_id)

    if not subscriber_name or entity_type not in _NAMED_TYPES:
        return PublisherMatch(None, "name")

    unnamed = list(
        dict.fromkeys(x.publisher_id for x in items if x.subscriber_id is None)
    )
    names = await _read_names(entity_type, unnamed, publisher_auth, context)
    candidates = tuple(i for i in unnamed if names.get(i) == subscriber_name)
    unread = tuple(i for i in unnamed if i not in names)
    proven = len(candidates) == 1 and not unread
    return PublisherMatch(candidates[0] if proven else None, "name", candidates, unread)
