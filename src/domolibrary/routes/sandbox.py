from __future__ import annotations

from typing import Any

from ..auth.base import DomoAuth
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..models.sandbox import (
    CommitCreate,
    InstanceAliasUpdate,
    PromoteAndSeedRequest,
    RepositoryPermissionUpdate,
)
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

__all__ = [
    "Sandbox_CRUD_Error",
    "Sandbox_GET_Error",
    "create_commit",
    "get_commit_requests",
    "get_commits",
    "get_instance_access",
    "get_instances",
    "get_is_allow_same_instance_promotion_enabled",
    "get_repo_from_id",
    "get_repo_permissions",
    "get_shared_repos",
    "promote_and_seed",
    "search_commit_history",
    "search_promotion_history",
    "toggle_allow_same_instance_promotion",
    "update_instance_alias",
    "update_repo_instance_access",
    "update_repo_permissions",
]


class Sandbox_GET_Error(RouteError):
    """Raised when sandbox retrieval operations fail."""

    def __init__(
        self,
        repository_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or "Sandbox retrieval failed",
            entity_id=repository_id,
            res=res,
            **kwargs,
        )


class Sandbox_CRUD_Error(RouteError):
    """Raised when sandbox create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str,
        repository_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or f"Sandbox {operation} operation failed",
            entity_id=repository_id,
            res=res,
            **kwargs,
        )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_is_allow_same_instance_promotion_enabled(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/version/v1/settings"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(res=res)

    res.response = {
        "name": "allow_same_instance_promotion",
        "is_enabled": res.response["allowSelfPromotion"],
    }

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def toggle_allow_same_instance_promotion(
    auth: DomoAuth,
    is_enabled: bool,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Toggle the allow same instance promotion setting.

    Args:
        auth: Authentication object
        is_enabled: Whether to enable same instance promotion
        return_raw: Return raw response without processing
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData object

    Raises:
        Sandbox_CRUD_Error: If the operation fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/version/v1/settings"

    body = {"allowSelfPromotion": is_enabled}

    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=url,
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_CRUD_Error(operation="toggle same instance promotion", res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_shared_repos(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/version/v1/repositories/search"

    body = {
        "query": {
            "offset": 0,
            "limit": 50,
            "fieldSearchMap": {},
            "sort": "lastCommit",
            "order": "desc",
            "filters": {"userId": None},
            "dateFilters": {},
        },
        "shared": False,
    }

    def arr_fn(res: rgd.ResponseGetData) -> list[dict]:
        return res.response["repositories"]

    offset_params = {"offset": "offset", "limit": "limit"}

    def body_fn(skip, limit, body):
        body["query"].update({"offset": skip, "limit": limit})
        return body

    res = await gd.looper(
        auth=auth,
        method="POST",
        url=url,
        arr_fn=arr_fn,
        body_fn=body_fn,
        body=body,
        loop_until_end=True,
        offset_params=offset_params,
        offset_params_in_body=True,
        return_raw=return_raw,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_repo_from_id(
    auth: DomoAuth,
    repository_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a sandbox repository by ID.

    Args:
        auth: Authentication object
        repository_id: Repository identifier
        return_raw: Return raw response without processing
        context: Optional RouteContext for request configuration

    Returns:
        ResponseGetData object

    Raises:
        Sandbox_GET_Error: If retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/version/v1/repositories/{repository_id}"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(repository_id=repository_id, res=res)

    return res


_ROUTE_LOG_CONFIG = LogDecoratorConfig(
    entity_extractor=DomoEntityExtractor(),
    result_processor=DomoEntityResultProcessor(),
)

# Candidate list keys for the search endpoints. The Postman collection has no
# response examples, so which key holds the list is unverified (no
# tests/integration/api_semantics proof yet) -- we try each in turn.
_COMMIT_SEARCH_KEYS = ("commitRequests", "commits", "results", "items")
_PROMOTION_SEARCH_KEYS = ("promotions", "results", "items")


def _base_url(auth: DomoAuth) -> str:
    return f"https://{auth.domo_instance}.domo.com/api/version/v1"


def _to_body(model_cls, value):
    """Accept a request model instance or a raw dict; return the wire body."""
    if isinstance(value, model_cls):
        return value.to_body()
    if isinstance(value, dict):
        return value
    raise TypeError(
        f"expected {model_cls.__name__} or dict, got {type(value).__name__}"
    )


def _list_extractor(keys: tuple[str, ...]):
    def arr_fn(res: rgd.ResponseGetData) -> list[dict]:
        payload = res.response
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in keys:
                if key in payload:
                    return payload[key]
        raise Sandbox_GET_Error(
            message=f"No result list under any of {list(keys)} (unverified response shape)",
            res=res,
        )

    return arr_fn


def _search_body(
    filters: dict | None, sort: str, order: str, date_filters: dict | None
) -> dict:
    return {
        "offset": 0,
        "limit": 500,
        "filters": filters or {},
        "fieldSearchMap": {},
        "sort": sort,
        "order": order,
        "searchDistinct": False,
        "dateFilters": date_filters or {},
    }


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def get_instances(
    auth: DomoAuth,
    limit: int = 250,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List authorized instances (GET /version/v1/authorizations).

    Raises:
        Sandbox_GET_Error: If retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=f"{_base_url(auth)}/authorizations",
        params={"limit": limit},
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(res=res)

    return res


async def _get_repo_subresource(
    auth: DomoAuth,
    repository_id: str,
    suffix: str,
    return_raw: bool,
    context: RouteContext,
) -> rgd.ResponseGetData:
    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=f"{_base_url(auth)}/repositories/{repository_id}/{suffix}",
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(repository_id=repository_id, res=res)

    return res


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def get_instance_access(
    auth: DomoAuth,
    repository_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get instances with access to a repository (GET .../repositories/{id}/access)."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _get_repo_subresource(
        auth, repository_id, "access", return_raw, context
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def get_commit_requests(
    auth: DomoAuth,
    repository_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a repository's commit requests (GET .../repositories/{id}/commitRequests)."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _get_repo_subresource(
        auth, repository_id, "commitRequests", return_raw, context
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def get_commits(
    auth: DomoAuth,
    repository_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a repository's commits (GET .../repositories/{id}/commits)."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _get_repo_subresource(
        auth, repository_id, "commits", return_raw, context
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def get_repo_permissions(
    auth: DomoAuth,
    repository_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a repository's user/group permissions (GET .../repositories/{id}/permissions)."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _get_repo_subresource(
        auth, repository_id, "permissions", return_raw, context
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def update_instance_alias(
    auth: DomoAuth,
    alias_update: InstanceAliasUpdate | dict[str, Any],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Set an instance alias (POST /version/v1/authorizations/aliases).

    Args:
        alias_update: ``InstanceAliasUpdate`` or a raw dict
            ``{"aliasedDomain": ..., "alias": ...}``

    Raises:
        Sandbox_CRUD_Error: If the operation fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=f"{_base_url(auth)}/authorizations/aliases",
        body=_to_body(InstanceAliasUpdate, alias_update),
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_CRUD_Error(operation="update instance alias", res=res)

    return res


async def _search_history(
    auth: DomoAuth,
    path: str,
    keys: tuple[str, ...],
    body: dict,
    return_raw: bool,
    context: RouteContext | None,
) -> rgd.ResponseGetData:
    # offset/limit sit at the TOP LEVEL of the body per the Postman examples
    # (no "query" wrapper, unlike repositories/search) -- unverified.
    res = await gd.looper(
        auth=auth,
        method="POST",
        url=f"{_base_url(auth)}/{path}",
        arr_fn=_list_extractor(keys),
        body=body,
        loop_until_end=True,
        offset_params={"offset": "offset", "limit": "limit"},
        offset_params_in_body=True,
        return_raw=return_raw,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_GET_Error(res=res)

    return res


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def search_commit_history(
    auth: DomoAuth,
    filters: dict | None = None,
    sort: str = "completed",
    order: str = "desc",
    date_filters: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search commit history (POST /version/v1/commitRequests/search), paginated.

    Request shape follows the Postman example; the response list key is
    UNVERIFIED (tries ``commitRequests``, ``commits``, ``results``, ``items``,
    or a bare list) -- rests on the endpoint shape, not on a runnable proof.

    Args:
        filters: e.g. ``{"repositoryName": [], "commitName": [], "status": []}``
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _search_history(
        auth,
        "commitRequests/search",
        _COMMIT_SEARCH_KEYS,
        _search_body(filters, sort, order, date_filters),
        return_raw,
        context,
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def search_promotion_history(
    auth: DomoAuth,
    filters: dict | None = None,
    sort: str = "completed",
    order: str = "desc",
    date_filters: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search promotion history (POST /version/v1/promotions/search), paginated.

    Request shape follows the Postman example; the response list key is
    UNVERIFIED (tries ``promotions``, ``results``, ``items``, or a bare list)
    -- rests on the endpoint shape, not on a runnable proof.

    Args:
        filters: e.g. ``{"repositoryName": [], "commitName": [], "status": [], "userId": []}``
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _search_history(
        auth,
        "promotions/search",
        _PROMOTION_SEARCH_KEYS,
        _search_body(filters, sort, order, date_filters),
        return_raw,
        context,
    )


async def _post_repo(
    auth: DomoAuth,
    repository_id: str,
    suffix: str,
    body: dict | list,
    operation: str,
    return_raw: bool,
    context: RouteContext,
) -> rgd.ResponseGetData:
    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=f"{_base_url(auth)}/repositories/{repository_id}/{suffix}",
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise Sandbox_CRUD_Error(
            operation=operation, repository_id=repository_id, res=res
        )

    return res


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def create_commit(
    auth: DomoAuth,
    repository_id: str,
    commit: CommitCreate | dict[str, Any],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a commit (POST .../repositories/{id}/commitRequests).

    ``commit`` may be a ``CommitCreate`` (adds a fresh ``pusherEventId``) or a
    raw dict, sent as-is.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _post_repo(
        auth,
        repository_id,
        "commitRequests",
        _to_body(CommitCreate, commit),
        "create commit",
        return_raw,
        context,
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def promote_and_seed(
    auth: DomoAuth,
    repository_id: str,
    deployment_id: str,
    request: PromoteAndSeedRequest | dict[str, Any],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Promote and link/seed a commit (POST .../deployments/{deploymentId}/promoteAndSeed).

    ``request`` may be a ``PromoteAndSeedRequest`` (adds a fresh
    ``pusherEventId``) or a raw dict, sent as-is.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _post_repo(
        auth,
        repository_id,
        f"deployments/{deployment_id}/promoteAndSeed",
        _to_body(PromoteAndSeedRequest, request),
        "promote and seed",
        return_raw,
        context,
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def update_repo_permissions(
    auth: DomoAuth,
    repository_id: str,
    updates: list[RepositoryPermissionUpdate | dict[str, Any]],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update repository user/group permissions (POST .../repositories/{id}/permissions).

    Each item may be a ``RepositoryPermissionUpdate`` or a raw dict; the unused
    ``userId``/``groupId`` is sent as ``''`` per the Postman example.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    body = {
        "repositoryPermissionUpdates": [
            _to_body(RepositoryPermissionUpdate, u) for u in updates
        ]
    }
    return await _post_repo(
        auth,
        repository_id,
        "permissions",
        body,
        "update permissions",
        return_raw,
        context,
    )


@gd.route_function
@log_call(level_name="route", config=_ROUTE_LOG_CONFIG)
async def update_repo_instance_access(
    auth: DomoAuth,
    repository_id: str,
    domains: list[str],
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Set the instances with access to a repository (POST .../repositories/{id}/access).

    Body is a bare list of domain strings. The Postman collection lists the path
    as ``/repositories{repositoryId}/access`` (missing slash); the slash is
    assumed a typo and this rests on the GET sibling's path, not a runnable proof.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    return await _post_repo(
        auth,
        repository_id,
        "access",
        list(domains),
        "update instance access",
        return_raw,
        context,
    )
