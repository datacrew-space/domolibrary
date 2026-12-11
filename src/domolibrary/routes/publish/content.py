"""Publication content and page routes under ``/api/publish/v2/``.

Read-only (GET) routes for publication contents (cards, datasources, beastmode,
apps) and content pages (pages, files, forms, variables), plus the subscriber
associations read. Shapes come from the Postman "Domo Everywhere" collection
(Associations and Publication Content folders); none of these endpoints take
query parameters there, and their response bodies are passed through untouched.
Response semantics are not asserted here: no integration proof exists yet for
what these endpoints return."""

from __future__ import annotations

from typing import Any

from ...auth.base import DomoAuth
from ...client import (
    get_data as gd,
)
from ...client import (
    response as rgd,
)
from ...client.context import RouteContext
from ...utils.logging.colored_logger import LogDecoratorConfig, log_call
from ...utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from ._request import publish_request
from .exceptions import (
    GET_Publish_Error,
    GET_PublishContent_Error,
)

__all__ = [
    "get_email_configs",
    "get_embed_content",
    "get_file",
    "get_file_details",
    "get_filter_view",
    "get_form_definition",
    "get_org_templates",
    "get_page_associations",
    "get_page_embed",
    "get_page_navigations",
    "get_publication_app_collections",
    "get_publication_app_templates",
    "get_publication_beastmode_templates",
    "get_publication_card_calc_dspub_map",
    "get_publication_card_union",
    "get_publication_card_union_v2",
    "get_publication_chart_color_palettes",
    "get_publication_custom_map",
    "get_publication_custom_roles",
    "get_publication_datasource",
    "get_publication_doc_preview_file",
    "get_publication_doc_preview_metadata",
    "get_publication_orchestration_entity",
    "get_publication_page",
    "get_publication_shared_beastmode_map",
    "get_subscriber_content_details",
    "get_variable_definition",
]


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_card_union(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Card Union V2 (``GET .../contents/{publicationId}/card``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_app_collections(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Domo App Collections (``GET .../contents/{publicationId}/card/app/collections``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/app/collections",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_app_templates(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Domo App Template (``GET .../contents/{publicationId}/card/app/templates``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/app/templates",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_card_calc_dspub_map(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Card Calc Ds Pub Map (``GET .../contents/{publicationId}/card/calc-dspub-map``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/calc-dspub-map",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_doc_preview_metadata(
    auth: DomoAuth,
    publication_id: str,
    data_file_id: str,
    revision_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Doc Card Preview Metadata (``GET .../contents/{publicationId}/card/doc-previews/{dataFileId}/{revisionId}/metadata``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        data_file_id: Data file ID of the document.
        revision_id: Revision ID of the document.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/doc-previews/{data_file_id}/{revision_id}/metadata",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_doc_preview_file(
    auth: DomoAuth,
    publication_id: str,
    data_file_id: str,
    revision_id: str,
    image_type: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Doc Card Preview File (``GET .../contents/{publicationId}/card/doc-previews/{dataFileId}/{revisionId}/{imageType}``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        data_file_id: Data file ID of the document.
        revision_id: Revision ID of the document.
        image_type: Preview image type.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/doc-previews/{data_file_id}/{revision_id}/{image_type}",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_card_union_v2(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Card Union V2 (v2 path) (``GET .../contents/{publicationId}/card/v2``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/card/v2",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_chart_color_palettes(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Chart Color Palette (``GET .../contents/{publicationId}/chart-color-palettes``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/chart-color-palettes",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_orchestration_entity(
    auth: DomoAuth,
    publication_id: str,
    entity_type: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Orchestration Entity (``GET .../contents/{publicationId}/content-orchestration/entity/{entityType}``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        entity_type: Orchestration entity type.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/content-orchestration/entity/{entity_type}",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_custom_map(
    auth: DomoAuth,
    publication_id: str,
    custom_map_name: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Custom Map (``GET .../contents/{publicationId}/custom-maps/{customMapName}``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        custom_map_name: Name of the custom map.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/custom-maps/{custom_map_name}",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_custom_roles(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Custom Role (``GET .../contents/{publicationId}/custom-roles``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/custom-roles",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_datasource(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Publication Data Source Info (``GET .../contents/{publicationId}/datasource``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/datasource",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_shared_beastmode_map(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Data Source Shared Beast Mode Map (``GET .../contents/{publicationId}/datasource/shared-beastmode-map``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/datasource/shared-beastmode-map",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_beastmode_templates(
    auth: DomoAuth,
    publication_id: str,
    data_source_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get Beast Mode Template (``GET .../contents/{publicationId}/datasources/{dataSourceId}/beastmodes/templates``).

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        data_source_id: ID of the data source.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Optional route context.
        **context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The response from Domo.

    Raises:
        GET_PublishContent_Error: If the response is not a success and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/datasources/{data_source_id}/beastmodes/templates",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
        error=GET_PublishContent_Error,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_page_associations(
    auth: DomoAuth,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the page associations for the publisher.

    Calls ``GET /publish/v2/associations/pages`` (Postman: "Get Page Associations For Publisher").

    Args:
        auth: Authenticated Domo session.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        "associations/pages",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_email_configs(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the email configuration of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/email-configs`` (Postman: "Get Email Config").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/email-configs",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_embed_content(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the embed content details of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/embed-content`` (Postman: "Get Embed Content Details").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/embed-content",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_file_details(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the file details of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/file/details`` (Postman: "Get File Details").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/file/details",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_file(
    auth: DomoAuth,
    publication_id: str,
    data_file_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get a data file of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/file/{dataFileId}`` (Postman: "Get File").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        data_file_id: ID of the data file.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/file/{data_file_id}",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_filter_view(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the filter view of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/filter-view`` (Postman: "Get Publication Filter View").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/filter-view",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_form_definition(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the form definition of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/form`` (Postman: "Get Form Definition").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/form",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_org_templates(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the org templates of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/org-templates`` (Postman: "Get Org Template").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/org-templates",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_page(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the page (with layout) of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/page`` (Postman: "Get Publication Page With Layout").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/page",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_page_embed(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the page embed details of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/page-embed`` (Postman: "Get Page Embed Details").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/page-embed",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_page_navigations(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the page navigations of a publication.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/pages/navigations`` (Postman: "Get Page Navigations").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/pages/navigations",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_variable_definition(
    auth: DomoAuth,
    publication_id: str,
    content_type: str,
    content_id: str,
    timeout_seconds: int = 10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the variable definition of a piece of publication content.

    Calls ``GET /publish/v2/publications/contents/{publicationId}/variables/{contentType}/{contentId}`` (Postman: "Get Variable Definition").

    Args:
        auth: Authenticated Domo session.
        publication_id: ID of the publication.
        content_type: Type of the content (path segment).
        content_id: ID of the content.
        timeout_seconds: Request timeout in seconds.
        return_raw: When True, return the response even if it failed.
        context: Optional route context.
        **context_kwargs: Extra context overrides.

    Returns:
        The response from Domo.

    Raises:
        GET_Publish_Error: If the response is not successful and
            ``return_raw`` is False.
    """
    return await publish_request(
        auth,
        f"publications/contents/{publication_id}/variables/{content_type}/{content_id}",
        timeout_seconds=timeout_seconds,
        return_raw=return_raw,
        context=context,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_subscriber_content_details(
    auth: DomoAuth,
    publication_id,
    subscriber_instance: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    if not subscriber_instance.endswith(".domo.com"):
        subscriber_instance = f"{subscriber_instance}.domo.com"

    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/associations/{publication_id}/subscribers/{subscriber_instance}"

    res = await gd.get_data(
        method="GET",
        url=url,
        auth=auth,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_Publish_Error(res)

    return res
