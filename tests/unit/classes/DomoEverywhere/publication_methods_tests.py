"""Unit tests for the read-only publication methods on DomoPublication / DomoEverywhere.

Each method is a thin wrapper over one GET route. The route is patched, so no
network is used; the tests pin which route each method calls, with which
arguments, and that the route response is returned untouched.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domolibrary.classes.DomoEverywhere import DomoEverywhere, DomoPublication
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData

CORE = "domolibrary.classes.DomoEverywhere.core"
CONTENT = f"{CORE}.publish_routes"
PAGES = f"{CORE}.publish_routes"
STATUS = f"{CORE}.publish_routes"

PUB_ID = "pub-123"

# (patch target prefix, route fn, method name, method kwargs, extra route kwargs)
PUBLICATION_CASES = [
    (CONTENT, "get_publication_card_union", "get_card_union", {}, {}),
    (CONTENT, "get_publication_app_collections", "get_app_collections", {}, {}),
    (CONTENT, "get_publication_app_templates", "get_app_templates", {}, {}),
    (
        CONTENT,
        "get_publication_card_calc_dspub_map",
        "get_card_calc_dspub_map",
        {},
        {},
    ),
    (
        CONTENT,
        "get_publication_doc_preview_metadata",
        "get_doc_preview_metadata",
        {"data_file_id": "f1", "revision_id": "r1"},
        {"data_file_id": "f1", "revision_id": "r1"},
    ),
    (
        CONTENT,
        "get_publication_doc_preview_file",
        "get_doc_preview_file",
        {"data_file_id": "f1", "revision_id": "r1", "image_type": "png"},
        {"data_file_id": "f1", "revision_id": "r1", "image_type": "png"},
    ),
    (CONTENT, "get_publication_card_union_v2", "get_card_union_v2", {}, {}),
    (
        CONTENT,
        "get_publication_chart_color_palettes",
        "get_chart_color_palettes",
        {},
        {},
    ),
    (
        CONTENT,
        "get_publication_orchestration_entity",
        "get_orchestration_entity",
        {"entity_type": "CARD"},
        {"entity_type": "CARD"},
    ),
    (
        CONTENT,
        "get_publication_custom_map",
        "get_custom_map",
        {"custom_map_name": "usa"},
        {"custom_map_name": "usa"},
    ),
    (CONTENT, "get_publication_custom_roles", "get_custom_roles", {}, {}),
    (CONTENT, "get_publication_datasource", "get_datasource", {}, {}),
    (
        CONTENT,
        "get_publication_shared_beastmode_map",
        "get_shared_beastmode_map",
        {},
        {},
    ),
    (
        CONTENT,
        "get_publication_beastmode_templates",
        "get_beastmode_templates",
        {"data_source_id": "ds1"},
        {"data_source_id": "ds1"},
    ),
    (PAGES, "get_email_configs", "get_email_configs", {}, {}),
    (PAGES, "get_embed_content", "get_embed_content", {}, {}),
    (PAGES, "get_file_details", "get_file_details", {}, {}),
    (
        PAGES,
        "get_file",
        "get_file",
        {"data_file_id": "f1"},
        {"data_file_id": "f1"},
    ),
    (PAGES, "get_filter_view", "get_filter_view", {}, {}),
    (PAGES, "get_form_definition", "get_form_definition", {}, {}),
    (PAGES, "get_org_templates", "get_org_templates", {}, {}),
    (PAGES, "get_publication_page", "get_page", {}, {}),
    (PAGES, "get_page_embed", "get_page_embed", {}, {}),
    (PAGES, "get_page_navigations", "get_page_navigations", {}, {}),
    (
        PAGES,
        "get_variable_definition",
        "get_variable_definition",
        {"content_type": "PAGE", "content_id": "c1"},
        {"content_type": "PAGE", "content_id": "c1"},
    ),
]


@pytest.fixture
def mock_auth():
    auth = MagicMock()
    auth.domo_instance = "test-instance"
    return auth


@pytest.fixture
def publication(mock_auth):
    return DomoPublication(auth=mock_auth, id=PUB_ID, raw={})


@pytest.fixture
def everywhere(mock_auth):
    return DomoEverywhere(auth=mock_auth)


def _res() -> ResponseGetData:
    return ResponseGetData(status=200, response={"ok": True}, is_success=True)


@pytest.mark.parametrize(
    ("prefix", "route_fn", "method", "kwargs", "route_kwargs"), PUBLICATION_CASES
)
async def test_publication_content_method_calls_route(
    publication, mock_auth, prefix, route_fn, method, kwargs, route_kwargs
):
    """Each DomoPublication content method forwards to its route and returns the response."""
    res = _res()
    with patch(f"{prefix}.{route_fn}", new=AsyncMock(return_value=res)) as route:
        out = await getattr(publication, method)(timeout_seconds=7, **kwargs)

    assert out is res
    route.assert_awaited_once()
    call = route.await_args.kwargs
    assert call["auth"] is mock_auth
    assert call["publication_id"] == PUB_ID
    assert call["timeout_seconds"] == 7
    assert isinstance(call["context"], RouteContext)
    for key, value in route_kwargs.items():
        assert call[key] == value


async def test_publication_method_passes_context_through(publication):
    """An explicit context reaches the route."""
    ctx = RouteContext.build_context(debug_api=True)
    with patch(
        f"{CONTENT}.get_publication_datasource", new=AsyncMock(return_value=_res())
    ) as route:
        await publication.get_datasource(context=ctx)

    assert route.await_args.kwargs["context"].debug_api is True


async def test_publication_method_debug_api_kwarg(publication):
    """debug_api given as a keyword reaches the route context."""
    with patch(
        f"{PAGES}.get_email_configs", new=AsyncMock(return_value=_res())
    ) as route:
        await publication.get_email_configs(debug_api=True)

    assert route.await_args.kwargs["context"].debug_api is True


async def test_publication_get_status(publication, mock_auth):
    """get_status calls the by-id status route with pub_id."""
    res = _res()
    with patch(
        f"{STATUS}.get_publication_status_by_id", new=AsyncMock(return_value=res)
    ) as route:
        out = await publication.get_status()

    assert out is res
    call = route.await_args.kwargs
    assert call["auth"] is mock_auth
    assert call["pub_id"] == PUB_ID
    assert isinstance(call["context"], RouteContext)


async def test_publication_get_history(publication, mock_auth):
    """get_history calls the history route with publication_id."""
    res = _res()
    with patch(
        f"{STATUS}.get_publication_history", new=AsyncMock(return_value=res)
    ) as route:
        out = await publication.get_history()

    assert out is res
    call = route.await_args.kwargs
    assert call["auth"] is mock_auth
    assert call["publication_id"] == PUB_ID


EVERYWHERE_CASES = [
    (PAGES, "get_page_associations", "get_page_associations", True),
    (STATUS, "get_publication_status", "get_publication_status", False),
    (STATUS, "get_publications_status", "get_publications_status", False),
    (STATUS, "get_all_publications_status", "get_all_publications_status", False),
    (STATUS, "get_publication_summary_counts", "get_publication_summary_counts", False),
]


@pytest.mark.parametrize(
    ("prefix", "route_fn", "method", "takes_timeout"), EVERYWHERE_CASES
)
async def test_everywhere_instance_level_method_calls_route(
    everywhere, mock_auth, prefix, route_fn, method, takes_timeout
):
    """Instance-wide DomoEverywhere methods forward to their route."""
    res = _res()
    with patch(f"{prefix}.{route_fn}", new=AsyncMock(return_value=res)) as route:
        kwargs = {"timeout_seconds": 7} if takes_timeout else {}
        out = await getattr(everywhere, method)(**kwargs)

    assert out is res
    call = route.await_args.kwargs
    assert call["auth"] is mock_auth
    assert isinstance(call["context"], RouteContext)
    assert "publication_id" not in call
    if takes_timeout:
        assert call["timeout_seconds"] == 7
