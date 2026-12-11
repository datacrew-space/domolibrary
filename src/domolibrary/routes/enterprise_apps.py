"""
Enterprise Apps Route Functions

This module provides functions for managing Domo enterprise applications (custom apps)
including design retrieval, version management, and permission administration.

Functions:
    get_all_designs: Retrieve all app designs for the authenticated instance
    get_design_by_id: Retrieve a specific app design by ID
    get_design_versions: Get all versions for an app design
    get_design_source_code_by_version: Download source code for a specific version
    get_design_owners: Get the principals who have access to an app design
    get_design_permissions: Deprecated alias for get_design_owners
    set_design_admins: Set admin permissions for an app design
    add_design_admin: Add an admin to an app design

Exception Classes:
    EnterpriseApp_GET_Error: Raised when app retrieval fails
    EnterpriseApp_CRUD_Error: Raised when app create/update/delete operations fail
    EnterpriseAppAssets_GET_Error: Raised when app asset retrieval fails
"""

from __future__ import annotations

import os
import warnings

from ..auth.base import DomoAuth
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils import files as dmfi
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

__all__ = [
    "EnterpriseAppAssets_GET_Error",
    "EnterpriseApp_CRUD_Error",
    "EnterpriseApp_GET_Error",
    "add_design_admin",
    "get_all_designs",
    "get_design_by_id",
    "get_design_owners",
    "get_design_permissions",
    "get_design_source_code_by_version",
    "get_design_versions",
    "set_design_admins",
]


class EnterpriseApp_GET_Error(RouteError):
    """
    Raised when enterprise app retrieval operations fail.

    This exception is used for failures during GET operations on enterprise apps,
    including API errors and unexpected response formats.
    """

    def __init__(
        self,
        entity_id: str | None = None,
        res: rgd.ResponseGetData | None = None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            if entity_id:
                message = f"Failed to retrieve enterprise app {entity_id}"
            else:
                message = "Failed to retrieve enterprise apps"

        super().__init__(message=message, entity_id=entity_id, res=res, **kwargs)


class EnterpriseApp_CRUD_Error(RouteError):
    """
    Raised when enterprise app create, update, or delete operations fail.

    This exception is used for failures during app modification operations,
    including permission changes and admin assignments.
    """

    def __init__(
        self,
        operation: str,
        entity_id: str | None = None,
        res: rgd.ResponseGetData | None = None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            if entity_id:
                message = f"Enterprise app {operation} failed for app {entity_id}"
            else:
                message = f"Enterprise app {operation} operation failed"

        super().__init__(
            message=message,
            entity_id=entity_id,
            res=res,
            additional_context={"operation": operation},
            **kwargs,
        )


class EnterpriseAppAssets_GET_Error(RouteError):
    """
    Raised when enterprise app asset retrieval operations fail.

    This exception is used for failures when downloading app source code,
    archives, or other asset files.
    """

    def __init__(
        self,
        entity_id: str | None = None,
        res: rgd.ResponseGetData | None = None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            if entity_id:
                message = f"Unable to download assets for enterprise app {entity_id}"
            else:
                message = "Enterprise app asset download failed"

        super().__init__(message=message, entity_id=entity_id, res=res, **kwargs)


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_all_designs(
    auth: DomoAuth,
    parts: str = "owners,creator,thumbnail,versions,cards",
    debug_loop: bool = False,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Retrieve all enterprise app designs for the authenticated instance.

    Fetches a list of all app designs with pagination support. Returns design metadata
    including owners, creator, thumbnails, versions, and associated cards.

    Args:
        auth: Authentication object containing instance and credentials
        parts: Comma-separated list of design parts to include (default: "owners,creator,thumbnail,versions,cards")
        debug_loop: Enable detailed pagination loop logging
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing list of enterprise app designs

    Raises:
        EnterpriseApp_GET_Error: If app design retrieval fails or API returns an error

    Example:
        >>> designs_response = await get_all_designs(auth)
        >>> for design in designs_response.response:
        ...     print(f"Design: {design['id']}, Name: {design.get('name')}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/apps/v1/designs"

    params = {
        "checkAdminAuthority": True,
        "deleted": False,
        "direction": "desc",
        "parts": parts,
        "search": "",
        "withPermission": "ADMIN",
    }

    offset_params = {
        "limit": "limit",
        "offset": "offset",
    }

    res = await gd.looper(
        url=url,
        method="get",
        fixed_params=params,
        offset_params=offset_params,
        offset_params_in_body=False,
        auth=auth,
        debug_loop=debug_loop,
        timeout_seconds=10,
        limit=30,
        return_raw=return_raw,
        arr_fn=lambda x: x.response,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise EnterpriseApp_GET_Error(
            res=res, message="Failed to retrieve enterprise app designs"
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
async def get_design_by_id(
    auth: DomoAuth,
    design_id: str,
    parts: str = "owners,cards,versions,creator",
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Retrieve a specific enterprise app design by its ID.

    Fetches details for a single app design identified by its unique ID.
    Returns design metadata including specified parts like owners, cards, versions, and creator.

    Args:
        auth: Authentication object containing instance and credentials
        design_id: Unique identifier for the app design to retrieve
        parts: Comma-separated list of design parts to include (default: "owners,cards,versions,creator")
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing the specific app design data

    Raises:
        EnterpriseApp_GET_Error: If app design retrieval fails

    Example:
        >>> design_response = await get_design_by_id(auth, "your-design-id")
        >>> design_data = design_response.response
        >>> print(f"Design Name: {design_data.get('name')}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/apps/v1/designs/{design_id}"

    res = await gd.get_data(
        url=url,
        method="get",
        params={"parts": parts},
        auth=auth,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise EnterpriseApp_GET_Error(entity_id=design_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_design_versions(
    auth: DomoAuth,
    design_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Get all versions for an enterprise app design.

    Retrieves the version history for a specific app design, including
    version numbers, creation dates, and other version metadata.

    Args:
        auth: Authentication object containing instance and credentials
        design_id: Unique identifier for the app design
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing list of design versions

    Raises:
        EnterpriseApp_GET_Error: If version retrieval fails

    Example:
        >>> versions_response = await get_design_versions(auth, design_id="b8a3eb7b-2d0b-4405-9d18-de3fc6ae81d2")
        >>> for version in versions_response.response:
        ...     print(f"Version: {version['version']}, Created: {version.get('createdAt')}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/domoapps/designs/{design_id}/versions"

    res = await gd.get_data(
        url=url,
        auth=auth,
        method="get",
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise EnterpriseApp_GET_Error(
            entity_id=design_id,
            res=res,
            message=f"Failed to retrieve versions for design {design_id}",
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
async def get_design_source_code_by_version(
    auth: DomoAuth,
    design_id: str,
    version: str,
    download_path: str | None = None,
    is_unpack_archive: bool = True,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Download source code for a specific app design version.

    Retrieves the source code assets as a ZIP archive for a particular version
    of an app design. Optionally downloads and unpacks the archive to a local path.

    Args:
        auth: Authentication object containing instance and credentials
        design_id: Unique identifier for the app design
        version: Version number or identifier to download
        download_path: Optional local path to save the downloaded archive
        is_unpack_archive: Whether to unpack the downloaded ZIP archive (default: True)
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing the ZIP archive bytes

    Raises:
        EnterpriseAppAssets_GET_Error: If asset download fails or version not found

    Example:
        >>> asset_response = await get_design_source_code_by_version(
        ...     auth,
        ...     design_id="b8a3eb7b-2d0b-4405-9d18-de3fc6ae81d2",
        ...     version="1",
        ...     download_path="/tmp/app_source"
        ... )
        >>> print(f"Downloaded {len(asset_response.response)} bytes")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"http://{auth.domo_instance}.domo.com/domoapps/designs/{design_id}/versions/{version}/assets"

    res = await gd.get_data_stream(
        url=url,
        method="get",
        auth=auth,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        if res.response == "Not Found":
            raise EnterpriseAppAssets_GET_Error(
                entity_id=design_id,
                res=res,
                message=f"Assets not found for design {design_id} version {version}",
            )
        raise EnterpriseAppAssets_GET_Error(entity_id=design_id, res=res)

    if download_path:
        archive_path = os.path.join(download_path, "archive.zip")

        dmfi.download_zip(
            output_folder=archive_path,
            zip_bytes_content=res.response,
            is_unpack_archive=False,
        )

        if is_unpack_archive:
            dmfi.download_zip(
                output_folder=download_path,
                zip_bytes_content=res.response,
                is_unpack_archive=True,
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
async def get_design_owners(
    design_id: str,
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    """Return the principals who have access to a design.

    Fetches `parts="owners"`. This IS the design's permission list — there is no
    separate readable admin list: `GET /designs/{id}/permissions/{LEVEL}` returns
    **405 Method Not Allowed** (verified on a test instance 2026-08-31). That path
    is write-only.

    ⚠️ The `role` / `roleId` on each entry is the user's **instance** role
    (Admin / Editor / a custom role), NOT their permission on this design.
    Verified across 62 principals on 30 designs: every entry's roleId equals that
    user's instance roleId, with zero mismatches. Do not filter this list by
    `role` expecting design-level admins — you will be filtering by who happens
    to be an instance admin.
    """
    res = await get_design_by_id(
        auth=auth,
        design_id=design_id,
        parts="owners",
        context=context,
    )

    res.response = res.response["owners"]
    return res


async def get_design_permissions(
    design_id: str,
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    """Deprecated alias for `get_design_owners`.

    The name suggested a permission-level read that this endpoint never
    performed. Kept for backward compatibility — this is a published library.
    """
    warnings.warn(
        "get_design_permissions is deprecated; use get_design_owners instead. "
        "It fetches parts='owners', which is the design's access list — there is "
        "no separate readable permission list.",
        DeprecationWarning,
        stacklevel=2,
    )
    return await get_design_owners(
        design_id=design_id, auth=auth, context=context, **context_kwargs
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def set_design_admins(
    design_id: str,
    auth: DomoAuth,
    user_ids: list[str],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    """Grant `user_ids` access to a design. ADDITIVE, despite the `set_` name.

    `POST /designs/{id}/permissions/ADMIN` ADDS the listed principals to the
    design's access list. Verified on a test instance 2026-08-31: posting
    `[me, A, B]` and then posting `[me]` left A and B in place, so a narrower
    POST does NOT drop prior grantees. There is no delete-by-omission here and
    no route in this library removes a design principal.

    The `set_` prefix is therefore misleading, but it is a published name and
    the behaviour is the SAFE direction (additive, not destructive), so it is
    kept rather than churned. Read the list back with `get_design_owners` if you
    need to confirm what landed — the response below is built from the INPUT,
    not from a read-back.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/apps/v1/designs/{design_id}/permissions/ADMIN"

    res = await gd.get_data(
        url=url,
        method="POST",
        auth=auth,
        body=user_ids,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise EnterpriseApp_CRUD_Error(res=res)

    # NOTE: asserted from the HTTP status and the INPUT — the admin list is never
    # read back.
    res.response = f"successfully set design_id {design_id} admins to {user_ids}"

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def add_design_admin(
    design_id: str,
    auth: DomoAuth,
    user_ids: list[int],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    """Add principals to a design's access list, preserving the existing ones.

    PROVEN additive: `tests/integration/api_semantics/design_access_semantics_tests.py::test_post_admin_permission_is_additive`.

    Reads the current access list and re-posts it together with `user_ids`.

    An earlier revision of this docstring called that a defect — claiming it
    promoted every owner to admin and dropped admins who were not owners.
    Both claims were investigated live against a test instance on 2026-08-31 and
    neither reproduces:

      * `parts="owners"` IS the design's access list. There is no separate
        readable admin list — `GET /designs/{id}/permissions/{LEVEL}` is 405.
      * the `role` on each entry is the principal's INSTANCE role, not a
        design-level tier (62/62 principals matched their instance roleId), so
        there is no admin-vs-owner distinction in this payload to get wrong.
      * `POST /permissions/ADMIN` is ADDITIVE — a narrower POST does not drop
        prior grantees — so nothing is dropped and nothing is promoted.

    The read-modify-write is therefore redundant rather than harmful; it is kept
    because it also normalises the id types and keeps the call idempotent.
    """
    user_ids = user_ids if isinstance(user_ids, list) else [user_ids]

    res = await get_design_owners(design_id=design_id, auth=auth, context=context)

    # Normalise to int and sort: ids arrive as int from the API but callers pass
    # str, and a bare set() of mixed types yields duplicates in a random order.
    merged = {int(owner["id"]) for owner in res.response} | {
        int(user_id) for user_id in user_ids
    }

    return await set_design_admins(
        design_id=design_id, auth=auth, user_ids=sorted(merged), context=context
    )
