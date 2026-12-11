from __future__ import annotations

import warnings
from enum import Enum

from ..auth.base import DomoAuth
from ..base import exceptions as de
from ..base.base import DomoEnumMixin
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils import enums as dmue
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

__all__ = [
    "CardApiError",
    "CardSearch_NotFoundError",
    "CardSearch_UnsupportedFilterError",
    "Card_OptionalParts_Enum",
    "create_card",
    "delete_card",
    "generate_body_search_cards_admin_summary",
    "generate_body_search_cards_only_apps_filter",
    "get_card_access_list",
    "get_card_by_id",
    "get_card_metadata",
    "get_cards_by_ids",
    "get_kpi_definition",
    "replace_card_owners",
    "replace_card_pages",
    "search_cards_admin_summary",
    "update_card_owners",
    "update_card_pages",
]


class CardApiError(de.RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message)


class CardSearch_NotFoundError(de.RouteError):
    def __init__(
        self,
        card_id: str,
        domo_instance: str,
        function_name: str,
        status: int,
        parent_class: str | None = None,
        message: str | None = None,
    ):
        super().__init__(
            status=status,
            message=message or f"card {card_id} not found",
            domo_instance=domo_instance,
            function_name=function_name,
            parent_class=parent_class,
        )


class CardSearch_UnsupportedFilterError(de.RouteError):
    """Raised when a caller asks for a search filter that Domo's
    /content/v2/cards/adminsummary endpoint does not support server-side.

    Raising here is deliberate: silently building a request body the API
    ignores makes every caller believe they got filtered results when they
    actually got the unfiltered set.
    """

    def __init__(
        self,
        function_name: str,
        message: str,
        parent_class: str | None = None,
    ):
        super().__init__(
            message=message,
            function_name=function_name,
            parent_class=parent_class,
        )


class Card_OptionalParts_Enum(DomoEnumMixin, Enum):
    CERTIFICATION = "certification"
    DATASOURCES = "datasources"
    DOMOAPP = "domoapp"
    DRILLPATH = "drillPath"
    MASONDATA = "masonData"
    METADATA = "metadata"
    OWNERS = "owners"
    PAGES = "pages"
    PROBLEMS = "problems"
    PROPERTIES = "properties"


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_card_access_list(
    auth: DomoAuth,
    card_id: str,
    is_expand_users: bool = True,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Retrieve card access list showing which users and groups have access.

    Args:
        auth: Authentication object containing credentials and instance info
        card_id: Unique identifier for the card
        is_expand_users: Whether to expand group memberships to include individual users
        return_raw: Return raw API response without processing
        context: RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing access list with users and groups

    Raises:
        CardApiError: If access list retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/share/accesslist/badge/{card_id}?expandUsers={is_expand_users}"

    res = await gd.get_data(
        url,
        method="GET",
        auth=auth,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise CardApiError(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def replace_card_pages(
    auth: DomoAuth,
    card_id: str,
    page_ids: list[str | int],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """REPLACES the set of pages a card lives on. Omitted pages lose the card.

    PUT-the-whole-list, same shape as `replace_card_owners`. Named
    `update_card_pages` until it was renamed — "update" read as "add" and it is
    not. The old name remains as a deprecated alias.

    Args:
        auth: Authentication object
        card_id: Card ID to update
        page_ids: List of page IDs the card should belong to
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData object containing API response

    Raises:
        ValueError: page_ids is empty.
        CardApiError: The request failed.
    """
    if not page_ids:
        raise ValueError("page_ids must be a non-empty list")

    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{card_id}/pages"
    body = [int(page_id) for page_id in page_ids]

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def replace_card_owners(
    auth: DomoAuth,
    card_id: str,
    owners: list[dict[str, str]],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """REPLACES the owners of a card. Anyone not in `owners` loses ownership.

    NOT independently proven — this rests on the endpoint shape (PUT of a whole
    list), not a live before/after. Treat it as a strong lead, not a fact; see
    CODING_STANDARDS.md, "Claims about Domo carry a proof".

    The 404-for-domoapp-cards behaviour below IS proven: `tests/integration/api_semantics/design_access_semantics_tests.py::test_app_cards_have_no_owner_list`.

    PUT-the-whole-list, not add. Named `update_card_owners` until it was
    renamed; the old name remains as a deprecated alias. To add an owner you must
    GET the current owners, append, and pass the merged list — see
    `DomoCard_OwnerManager.add_owners` (classes/DomoCard/manager_owner.py:152),
    which does that and reads back afterwards.

    Note this route does NOT work for `domoapp`-type cards: it 404s, because app
    cards carry no owner list and inherit from their page and app instance.

    A 200 here does not prove the write landed: read the owners back to confirm.

    Args:
        auth: Authentication object
        card_id: Card ID to update
        owners: List of owner dicts with keys "id" and "type" (USER/GROUP)
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData object containing API response

    Raises:
        ValueError: owners is empty.
        CardApiError: The request failed.
    """
    if not owners:
        raise ValueError("owners must be a non-empty list")

    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{card_id}/owners"
    body = owners

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_card_by_id(
    card_id: str,
    auth: DomoAuth,
    optional_parts: (
        list[Card_OptionalParts_Enum] | str
    ) = "certification,datasources,drillPath,owners,properties,domoapp,pages",
    *,
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
):
    """Retrieve a card by ID with optional parts.

    Args:
        card_id: The card ID to retrieve
        auth: Authentication object
        optional_parts: List of Card_OptionalParts_Enum values (preferred) or comma-separated string
            (for backward compatibility). Defaults to "certification,datasources,drillPath,owners,properties,domoapp,pages"

            **Note:** Enum values are preferred over strings for type safety and better IDE support.
        return_raw: Return the response list unchanged instead of unwrapping its first element
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData whose response is the card dict (the raw list when return_raw)

    Raises:
        CardApiError: The request failed. Raised before return_raw is honoured.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/"

    parts_str = dmue.normalize_optional_parts(optional_parts)
    params = {"parts": parts_str, "urns": card_id}

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        params=params,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    if return_raw:
        return res

    res.response = res.response[0]

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_cards_by_ids(
    card_ids: list[str],
    auth: DomoAuth,
    optional_parts: (
        list[Card_OptionalParts_Enum] | str
    ) = "metadata,certification,datasources,drillPath,owners,properties,domoapp",
    *,
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
):
    """Retrieve multiple cards by ID in a single batch request.

    Uses the same /api/content/v1/cards endpoint with comma-separated urns,
    allowing efficient batch retrieval of card metadata (including chartType).

    Args:
        card_ids: List of card IDs to retrieve
        auth: Authentication object
        optional_parts: Comma-separated metadata parts or list of Card_OptionalParts_Enum.
            Defaults to include metadata for chartType/badge_type hydration.
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData with response as a list of card dicts
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards"

    parts_str = dmue.normalize_optional_parts(optional_parts)
    urns_str = ",".join(str(cid) for cid in card_ids)
    params = {"parts": parts_str, "urns": urns_str}

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        params=params,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_card(
    auth: DomoAuth,
    definition: dict,
    dataset_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new KPI card via PUT /content/v3/cards/kpi.

    Args:
        auth: DomoAuth instance
        definition: Card definition dict (from KpiCardBuilder.to_dict()["definition"]
                     or KpiDefinition.definition property)
        dataset_id: The dataSourceId to bind the card to
        context: Optional RouteContext

    Returns:
        ResponseGetData with the created card's id and metadata
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/cards/kpi"

    body = {
        "definition": definition,
        "dataProvider": {"dataSourceId": dataset_id},
        "variables": True,
    }

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(
            res=res,
            message=f"Failed to create card: {res.response}",
        )

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_card(
    auth: DomoAuth,
    card_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a card via DELETE /content/v1/cards/bulk.

    The bulk endpoint takes the card ids as a ``cardIds`` query parameter
    (comma-separated for multiple); passing a single id deletes just that card.

    Args:
        auth: DomoAuth instance
        card_id: The id of the card to delete
        context: Optional RouteContext
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/bulk"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        params={"cardIds": str(card_id)},
        context=context,
    )

    if not res.is_success:
        raise CardApiError(
            res=res,
            message=f"Failed to delete card {card_id}: {res.response}",
        )

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_kpi_definition(
    auth: DomoAuth,
    card_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/cards/kpi/definition"

    body = {"urn": card_id}

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body,
        context=context,
    )

    if not res.is_success and res.response == "Not Found":
        raise CardSearch_NotFoundError(
            card_id=card_id,
            status=res.status,
            domo_instance=auth.domo_instance,
            function_name="get_kpi_definition",
        )

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_card_metadata(
    auth: DomoAuth,
    card_id: str,
    optional_parts: (
        list[Card_OptionalParts_Enum] | str
    ) = "metadata,certification,datasources,owners,problems,domoapp",
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Retrieve card metadata with optional parts.

    Args:
        auth: Authentication object
        card_id: The card ID to retrieve metadata for
        optional_parts: List of Card_OptionalParts_Enum values (preferred) or comma-separated string
            (for backward compatibility). Defaults to "metadata,certification,datasources,owners,problems,domoapp"

            **Note:** Enum values are preferred over strings for type safety and better IDE support.
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData whose response is the card metadata dict

    Raises:
        CardApiError: The request failed.
        CardSearch_NotFoundError: The request succeeded but returned no card.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards"

    parts_str = dmue.normalize_optional_parts(optional_parts)
    params = {"urns": card_id, "parts": parts_str}

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        params=params,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    if res.is_success and len(res.response) == 0:
        raise CardSearch_NotFoundError(
            card_id=card_id,
            status=res.status,
            domo_instance=auth.domo_instance,
            parent_class=context.parent_class,
            function_name="get_card_metadata",
        )

    res.response = res.response[0]

    return res


def generate_body_search_cards_only_apps_filter() -> dict:
    return {
        "includeCardTypeClause": True,
        "cardTypes": ["domoapp", "mason", "custom"],
        "ascending": True,
        "orderBy": "cardTitle",
    }


def generate_body_search_cards_admin_summary(
    page_ids: list[str] | None = None,
    #  searchPages: bool = True,
    card_search_text: str | None = None,
    page_search_text: str | None = None,
) -> dict:
    """Build the POST body for ``search_cards_admin_summary``.

    Args:
        page_ids: Restrict results to cards on these page ids. This *is* enforced
            server-side (verified live: a bogus id returns 0 rows, a real id returns
            only cards on that page).
        card_search_text: Card-title substring filter. Enforced server-side (verified
            live: a nonsense term returns 0 rows).
        page_search_text: **Not supported by this endpoint.** Domo's
            ``POST /content/v2/cards/adminsummary`` silently ignores every page-title
            search body key tried against a live instance (`a test instance`):
            ``pageTitleSearchText``, ``pageSearchText``, ``pageTitle``, ``searchText``,
            ``query`` -- with and without ``searchPages: true`` -- all returned the
            same unfiltered result set. Rather than build a body the
            API quietly drops, this raises immediately. Pass ``page_search_text`` to
            ``search_cards_admin_summary`` (or
            ``DomoDatacenter.get_cards_admin_summary``) instead, which apply the
            filter client-side against each card's ``pageHierarchy`` titles.

    Raises:
        CardSearch_UnsupportedFilterError: if `page_search_text` is provided.
    """
    if page_search_text:
        raise CardSearch_UnsupportedFilterError(
            function_name="generate_body_search_cards_admin_summary",
            message=(
                "page_search_text is not supported by POST /content/v2/cards/"
                "adminsummary -- Domo silently ignores every page-title filter body "
                "key tested (pageTitleSearchText, pageSearchText, pageTitle, "
                "searchText, query). Pass page_search_text to "
                "search_cards_admin_summary(...) or "
                "DomoDatacenter.get_cards_admin_summary(...) instead; they filter "
                "client-side against each card's pageHierarchy titles."
            ),
        )

    body = {"ascending": True, "orderBy": "cardTitle"}

    if card_search_text:
        body.update(
            {"cardTitleSearchText": card_search_text, "includeCardTitleClause": True}
        )

    if page_ids:
        body.update({"pageIds": page_ids})

    return body


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_cards_admin_summary(
    auth: DomoAuth,
    body: dict,
    maximum: int | None = None,
    optional_parts: (
        list[Card_OptionalParts_Enum] | str
    ) = "certification,datasources,drillPath,owners,properties,domoapp",
    debug_loop: bool = False,
    wait_sleep: int = 3,
    return_raw: bool = False,
    page_search_text: str | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search cards admin summary with optional parts.

    Args:
        auth: Authentication object
        body: Search body dictionary
        maximum: Maximum number of results to return
        optional_parts: List of Card_OptionalParts_Enum values (preferred) or comma-separated string
            (for backward compatibility). Defaults to "certification,datasources,drillPath,owners,properties,domoapp"

            **Note:** Enum values are preferred over strings for type safety and better IDE support.
        debug_loop: Enable loop debugging
        wait_sleep: Sleep time between requests
        return_raw: Return raw API response
        page_search_text: Filter results to cards whose page hierarchy contains a page
            (or parent page) title matching this text (case-insensitive substring match).

            Domo's ``POST /content/v2/cards/adminsummary`` endpoint has no server-side
            equivalent of this filter -- verified live against `a test instance`: every
            body-key variant tried (``pageTitleSearchText``, ``pageSearchText``,
            ``pageTitle``, ``searchText``, ``query``, with/without ``searchPages``) was
            silently ignored and returned the unfiltered result set. So this filter is
            applied client-side, against each card's ``pageHierarchy`` entries, after
            fetching. Because the filter can only be applied after the full page-set is
            known, passing this parameter forces a full (``loop_until_end``) fetch before
            `maximum` truncates the *filtered* results -- it no longer bounds the number
            of raw API pages walked.
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData object containing card admin summaries
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    limit = 100
    offset = 0
    # page_search_text is a client-side filter applied after the fetch (see docstring),
    # so `maximum` cannot be used to cap the raw fetch -- doing so could truncate the
    # unfiltered set before a match later in the pages is ever seen, silently returning
    # fewer (or zero) matches than actually exist.
    loop_until_end = not maximum or bool(page_search_text)

    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/cards/adminsummary"

    parts_str = dmue.normalize_optional_parts(optional_parts)
    params = {"parts": parts_str}

    offset_params = {
        "offset": "skip",
        "limit": "limit",
    }

    def arr_fn(res):
        return res.response.get("cardAdminSummaries", [])

    res = await gd.looper(
        auth=auth,
        method="POST",
        url=url,
        arr_fn=arr_fn,
        offset_params=offset_params,
        offset_params_in_body=False,
        limit=limit,
        skip=offset,
        body=body,
        maximum=None if page_search_text else maximum,
        fixed_params=params,
        debug_loop=debug_loop,
        loop_until_end=loop_until_end,
        wait_sleep=wait_sleep,
        context=context,
    )

    if not res.is_success:
        raise CardApiError(res=res)

    if page_search_text:
        needle = page_search_text.lower()

        def _page_hierarchy_matches(card: dict) -> bool:
            for page in card.get("pageHierarchy") or []:
                if needle in (page.get("title") or "").lower():
                    return True
                if needle in (page.get("parentPageTitle") or "").lower():
                    return True
            return False

        filtered_rows = [row for row in res.response if _page_hierarchy_matches(row)]

        if maximum:
            filtered_rows = filtered_rows[:maximum]

        res.response = filtered_rows

    return res


async def update_card_pages(
    auth: DomoAuth,
    card_id: str,
    page_ids: list[str | int],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Deprecated alias for `replace_card_pages`, which REPLACES."""
    warnings.warn(
        "update_card_pages is deprecated; use replace_card_pages instead. It "
        "REPLACES the card's page list — pages omitted from `page_ids` lose the "
        "card.",
        DeprecationWarning,
        stacklevel=2,
    )
    return await replace_card_pages(
        auth=auth, card_id=card_id, page_ids=page_ids, context=context, **context_kwargs
    )


async def update_card_owners(
    auth: DomoAuth,
    card_id: str,
    owners: list[dict[str, str]],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Deprecated alias for `replace_card_owners`, which REPLACES."""
    warnings.warn(
        "update_card_owners is deprecated; use replace_card_owners instead. It "
        "REPLACES the card's owner list — anyone omitted from `owners` loses "
        "ownership.",
        DeprecationWarning,
        stacklevel=2,
    )
    return await replace_card_owners(
        auth=auth, card_id=card_id, owners=owners, context=context, **context_kwargs
    )
