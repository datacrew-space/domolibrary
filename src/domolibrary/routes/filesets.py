"""Domo FileSet API routes.

Undocumented behaviour, confirmed live on `a second test instance`:

Indexer classifies by UPLOADED FILENAME extension only. `Content-Type` and the
`fileType`/`name`/`path` form fields are accepted, then ignored::

    .md .json .txt  -> TEXT      COMPLETED  (searchable)
    .yml .yaml      -> DOCUMENT  SKIPPED
    .mdx            -> OTHER     SKIPPED

Upload of a SKIPPED type returns 200 and is never searchable. Store content
under a `.md` path if it must be indexed.

File identity is `(directoryPath, name)` — no upsert. Replace = search by path,
delete by id, upload.
"""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import quote

import httpx

from ..auth.base import DomoAuth
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils.logging.colored_logger import (
    LogDecoratorConfig,
    get_colored_logger,
    log_call,
)
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

logger = get_colored_logger()

__all__ = [
    "EmbedData_Type",
    "Fileset_CRUD_Error",
    "Fileset_GET_Error",
    "create_data_file",
    "create_fileset",
    "create_fileset_folder",
    "create_filesets_index",
    "delete_fileset",
    "delete_fileset_file",
    "delete_fileset_file_by_path",
    "download_fileset_file",
    "download_fileset_file_by_path",
    "embed_image",
    "get_data_file_by_id",
    "get_data_file_details",
    "get_data_file_revision",
    "get_data_file_revision_details",
    "get_fileset_access",
    "get_fileset_by_id",
    "get_fileset_file",
    "get_fileset_file_by_path",
    "get_fileset_stats",
    "get_recall_index_access",
    "query_fileset",
    "search_fileset_files",
    "search_filesets",
    "share_fileset",
    "transfer_fileset_ownership",
    "update_data_file",
    "update_fileset",
    "upload_fileset_file",
]


class Fileset_GET_Error(RouteError):
    """Raised when fileset retrieval operations fail."""

    def __init__(
        self,
        fileset_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or "Fileset retrieval failed",
            entity_id=fileset_id,
            res=res,
            **kwargs,
        )


class Fileset_CRUD_Error(RouteError):
    """Raised when fileset create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str,
        fileset_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or f"Fileset {operation} operation failed",
            entity_id=fileset_id,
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
async def create_filesets_index(
    auth: DomoAuth,
    index_id: str,
    embedding_model: str = "domo.domo_ai.domo-embed-text-multilingual-v1:cohere",
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Creates a new vectorDB index."""

    url = f"{auth.domo_instance}.domo.com/api/recall/v1/indexes"

    payload = {
        "indexId": index_id,
        "embeddingModel": embedding_model,
    }
    res = await gd.get_data(
        url,
        method="POST",
        body=payload,
        auth=auth,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="create index", res=res)

    return res


EmbedData_Type = Literal["base64"]


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def embed_image(
    auth: DomoAuth,
    body: dict | None = None,
    image_data: str | None = None,
    media_type: str | None = None,
    data_type: EmbedData_Type = "base64",
    model: str = "domo.domo_ai",
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Create an embedding for a base64 encoded image using Domo's AI services.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    # Utility function is_valid_base64_image should be called by the orchestrator before this.
    # This route function assumes valid base64 data.

    api_url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/embedding/image"

    body = body or {
        "input": [{"type": "", "mediaType": "", "data": ""}],
        "model": "",
    }
    if image_data:
        body["input"][0].update({"data": image_data})

    if media_type:
        body["input"][0].update({"mediaType": media_type})

    if data_type:
        body["input"][0].update({"type": data_type})

    if model:
        body.update({"model": model})

    res = await gd.get_data(
        auth=auth,
        url=api_url,
        method="POST",
        body=body,
        context=context,
    )
    if not res.is_success:
        raise Fileset_CRUD_Error(operation="embed image", res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_fileset_by_id(
    auth: DomoAuth,
    fileset_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}"
    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_fileset_files(
    auth: DomoAuth,
    domo_fileset_id: str,
    body: dict | None = None,
    directory_path: str = "",
    immediate_children: bool = True,
    loop_until_end: bool = False,
    limit: int = 100,
    maximum: int = 0,
    debug_loop: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search files within a fileset.

    Args:
        auth: DomoAuth object.
        domo_fileset_id: The fileset ID to search.
        body: Optional custom search body.
        directory_path: Directory path to scope the search.
        immediate_children: If True, return only immediate children; if False, return all files recursively.
        loop_until_end: If True, retrieve all files across all pages.
        limit: Maximum files per request (pagination).
        maximum: Maximum total files to retrieve (0 = no limit).
        debug_loop: Enable loop debugging.
        context: Optional RouteContext.

    Returns:
        ResponseGetData with files in response.
    """
    base_url = (
        f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{domo_fileset_id}/files/search"
        f"?directoryPath={directory_path}&immediateChildren={str(immediate_children).lower()}&limit={limit}"
    )

    if not body:
        body = {
            "fieldSort": [{"field": "created", "order": "DESC"}],
            "filters": [],
            "dateFilters": [],
        }

    if not loop_until_end:
        res = await gd.get_data(
            auth=auth,
            method="POST",
            url=base_url,
            body=body,
            context=context,
        )
        if not res.is_success:
            raise Fileset_GET_Error(fileset_id=domo_fileset_id, res=res)
        return res

    # Cursor-based pagination via looper
    # The fileset search API's cursor is a QUERY PARAM (`next=`) on the URL,
    # not a field in the POST body — passing it as `body.pageContext.next`
    # is silently ignored by the API and every page repeats page 1. Confirmed
    # live against the domo-documentation-hub fileset: identical `files[0]`
    # and identical (never-advancing) `pageContext.next` on every page when
    # the cursor was sent in the body.
    all_files: list[dict] = []
    next_cursor: str | None = None
    prev_cursor: str | None = None
    res = None

    while True:
        url = (
            base_url
            if not next_cursor
            else f"{base_url}&next={quote(next_cursor, safe='')}"
        )
        res = await gd.get_data(
            auth=auth,
            method="POST",
            url=url,
            body=body,
            context=context,
        )
        if not res.is_success:
            raise Fileset_GET_Error(fileset_id=domo_fileset_id, res=res)

        page_files = (
            res.response.get("files", [])
            if isinstance(res.response, dict)
            else res.response
            if isinstance(res.response, list)
            else []
        )
        all_files.extend(page_files)

        if debug_loop:
            await logger.debug(
                f"🐛 search_fileset_files: {len(all_files)} files so far (page: {len(page_files)})"
            )

        # Check for cursor
        page_ctx = (
            res.response.get("pageContext", {})
            if isinstance(res.response, dict)
            else {}
        )
        next_cursor = page_ctx.get("next")
        if not next_cursor or next_cursor == prev_cursor:
            break

        # Check maximum
        if maximum and len(all_files) >= maximum:
            all_files = all_files[:maximum]
            break

        prev_cursor = next_cursor

    return rgd.ResponseGetData(
        status=res.status,
        response=all_files,
        is_success=True,
        request_metadata=res.request_metadata if res else None,
        additional_information=res.additional_information if res else None,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_data_file_by_id(
    auth: DomoAuth,
    file_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Retrieves the content of a data file from Domo.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files/{file_id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=file_id, res=res)
    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets  - Create FileSet
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_fileset(
    auth: DomoAuth,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="create", res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{filesetId}/files  - Create Folder
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_fileset_folder(
    auth: DomoAuth,
    fileset_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a folder within a fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/files"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(
            operation="create folder", fileset_id=fileset_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# DELETE /files/v1/filesets/{id}  - Delete FileSet
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_fileset(
    auth: DomoAuth,
    fileset_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a fileset by ID."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="delete", fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# DELETE /files/v1/filesets/{filesetId}/files/{fileId}  - Delete File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_fileset_file(
    auth: DomoAuth,
    fileset_id: str,
    file_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a file from a fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/files/{file_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(
            operation="delete file", fileset_id=fileset_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# DELETE /files/v1/filesets/{filesetId}/path  - Delete File by Path
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_fileset_file_by_path(
    auth: DomoAuth,
    fileset_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a file from a fileset by path."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/path"
    )

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(
            operation="delete file by path", fileset_id=fileset_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{filesetId}/files/{fileId}  - Get File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_fileset_file(
    auth: DomoAuth,
    fileset_id: str,
    file_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a file from a fileset by file ID."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/files/{file_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{filesetId}/path  - Get File by Path
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_fileset_file_by_path(
    auth: DomoAuth,
    fileset_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get a file from a fileset by path."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/path"
    )

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/search  - List/Search FileSets
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_filesets(
    auth: DomoAuth,
    body: dict[str, Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search/list filesets."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/search"

    if not body:
        body = {
            "fieldSort": [{"field": "created", "order": "DESC"}],
            "filters": [],
            "dateFilters": [],
        }

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{id}  - Update FileSet
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_fileset(
    auth: DomoAuth,
    fileset_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update a fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="update", fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /data/v1/data-files  - Create Data File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_data_file(
    auth: DomoAuth,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new data file."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="create data file", res=res)

    return res


# ---------------------------------------------------------------------------
# PUT /data/v1/data-files/{id}  - Update Data File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_data_file(
    auth: DomoAuth,
    file_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update an existing data file."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files/{file_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(
            operation="update data file", fileset_id=file_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{filesetId}/files  - Upload File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def upload_fileset_file(
    auth: DomoAuth,
    fileset_id: str,
    file_name: str,
    file_content: str | bytes,
    directory_path: str = "",
    content_type: str = "text/plain",
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Upload a file to a Domo fileset using multipart/form-data.

    Args:
        auth: Authentication object for Domo APIs.
        fileset_id: The ID of the fileset to upload to.
        file_name: Name for the uploaded file.
        file_content: The file content (string or bytes).
        directory_path: Directory path within the fileset (default: "").
        content_type: MIME type for the file (default: "text/plain").
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the upload result.

    `content_type` does not affect indexing — only `file_name`'s extension does
    (module docstring). `.mdx` + `content_type="text/markdown"` still lands
    SKIPPED, and still returns 200. Silent failure.

    Uploading over an existing `(directory_path, file_name)` duplicates rather
    than replaces. Delete first.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/files"

    # Build auth headers (without Content-Type; httpx sets multipart boundary automatically)
    headers = {
        "Connection": "keep-alive",
        "accept": "application/json, text/plain",
    }
    if auth:
        headers.update(**auth.auth_header)

    # Build the multipart form fields.
    #
    # NOTE: this used to send a single `createFileRequest` field containing
    # `{"directoryPath": ...}` as a JSON string. That shape uploads
    # successfully (200) but the API silently classifies the file as
    # `fileType: "OTHER"` / `indexStatus: "SKIPPED"` ("File type is not
    # supported") — confirmed live against the domo-documentation-hub
    # fileset. The working shape (confirmed against the same fileset via
    # the `Domo Docs Sync` CodeEngine package, which reliably lands files as
    # `indexStatus: "COMPLETED"`) is four flat form fields, not one JSON
    # blob: name, path, directoryPath, fileType — where fileType is the bare
    # extension (e.g. "md", "mdx"), not a MIME type.
    path = f"{directory_path.strip('/')}/{file_name}" if directory_path else file_name
    file_type = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    files = {
        "file": (file_name, file_content, content_type),
    }
    form_data = {
        "name": file_name,
        "path": path,
        "directoryPath": directory_path,
        "fileType": file_type,
    }

    request_metadata = rgd.RequestMetadata(
        url=url, headers=headers, body=None, params=None
    )

    # Use httpx directly for multipart upload
    session, is_close_session = gd._create_httpx_session(
        session=context.session,
        is_verify=context.is_verify,
    )

    try:
        response = await session.request(
            method="POST",
            url=url,
            headers=headers,
            files=files,
            data=form_data,
            follow_redirects=context.is_follow_redirects,
            timeout=gd.DEFAULT_TIMEOUT,
        )
    except httpx.HTTPError:
        raise Fileset_CRUD_Error(operation="upload file", fileset_id=fileset_id)  # noqa: B904
    finally:
        if is_close_session:
            await session.aclose()

    result = rgd.ResponseGetData.from_httpx_response(
        res=response,
        request_metadata=request_metadata,
    )

    if not result.is_success:
        raise Fileset_CRUD_Error(
            operation="upload file", fileset_id=fileset_id, res=result
        )

    return result


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{filesetId}/files/{fileId}/download  - Download File
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def download_fileset_file(
    auth: DomoAuth,
    fileset_id: str,
    file_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Download a file's binary content from a Domo fileset.

    Args:
        auth: Authentication object for Domo APIs.
        fileset_id: The ID of the fileset.
        file_id: The ID of the file to download.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the raw bytes content in the ``response`` field.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/files/{file_id}/download"

    # Build auth headers (accept any content type for binary downloads)
    headers = {
        "Connection": "keep-alive",
        "accept": "*/*",
    }
    if auth:
        headers.update(**auth.auth_header)

    request_metadata = rgd.RequestMetadata(
        url=url, headers=headers, body=None, params=None
    )

    # Use httpx directly to preserve raw bytes
    session, is_close_session = gd._create_httpx_session(
        session=context.session,
        is_verify=context.is_verify,
    )

    try:
        response = await session.request(
            method="GET",
            url=url,
            headers=headers,
            follow_redirects=context.is_follow_redirects,
            timeout=gd.DEFAULT_TIMEOUT,
        )
    except httpx.HTTPError:
        raise Fileset_GET_Error(fileset_id=fileset_id)  # noqa: B904
    finally:
        if is_close_session:
            await session.aclose()

    ok = 200 <= response.status_code <= 399
    response_headers = dict(response.headers) if response.headers else None
    elapsed = None
    try:
        if hasattr(response, "elapsed") and response.elapsed:
            elapsed = response.elapsed.total_seconds()
    except RuntimeError:
        elapsed = None

    if ok:
        result = rgd.ResponseGetData(
            status=response.status_code,
            response=response.content,
            is_success=True,
            request_metadata=request_metadata,
            response_headers=response_headers,
            elapsed=elapsed,
        )
    else:
        result = rgd.ResponseGetData.from_httpx_response(
            res=response,
            request_metadata=request_metadata,
        )
        raise Fileset_GET_Error(fileset_id=fileset_id, res=result)

    return result


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{filesetId}/path/download  - Download File by Path
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def download_fileset_file_by_path(
    auth: DomoAuth,
    fileset_id: str,
    path: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Download a file's binary content from a Domo fileset by its path.

    Mirrors ``download_fileset_file`` (raw bytes via httpx) but addresses the
    file by ``path`` instead of file id. Response behaviour is unverified
    against a live Domo.

    Args:
        auth: Authentication object for Domo APIs.
        fileset_id: The ID of the fileset.
        path: Path of the file within the fileset, e.g. ``dir/name.md``.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the raw bytes content in the ``response`` field.

    Raises:
        Fileset_GET_Error: If the request fails or returns a non-2xx status.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/path/download"
    params = {"path": path}

    headers = {
        "Connection": "keep-alive",
        "accept": "*/*",
    }
    if auth:
        headers.update(**auth.auth_header)

    request_metadata = rgd.RequestMetadata(
        url=url, headers=headers, body=None, params=params
    )

    # Use httpx directly to preserve raw bytes
    session, is_close_session = gd._create_httpx_session(
        session=context.session,
        is_verify=context.is_verify,
    )

    try:
        response = await session.request(
            method="GET",
            url=url,
            headers=headers,
            params=params,
            follow_redirects=context.is_follow_redirects,
            timeout=gd.DEFAULT_TIMEOUT,
        )
    except httpx.HTTPError:
        raise Fileset_GET_Error(fileset_id=fileset_id)  # noqa: B904
    finally:
        if is_close_session:
            await session.aclose()

    ok = 200 <= response.status_code <= 399
    response_headers = dict(response.headers) if response.headers else None
    elapsed = None
    try:
        if hasattr(response, "elapsed") and response.elapsed:
            elapsed = response.elapsed.total_seconds()
    except RuntimeError:
        elapsed = None

    if not ok:
        result = rgd.ResponseGetData.from_httpx_response(
            res=response,
            request_metadata=request_metadata,
        )
        raise Fileset_GET_Error(fileset_id=fileset_id, res=result)

    return rgd.ResponseGetData(
        status=response.status_code,
        response=response.content,
        is_success=True,
        request_metadata=request_metadata,
        response_headers=response_headers,
        elapsed=elapsed,
    )


# ---------------------------------------------------------------------------
# GET /data/v1/data-files/{fileId}/revisions/{revisionId}  - Get Revision
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_data_file_revision(
    auth: DomoAuth,
    file_id: str,
    revision_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Retrieve a specific revision of a Domo data file.

    Response shape is unverified against a live Domo.

    Args:
        auth: Authentication object for Domo APIs.
        file_id: The ID of the data file.
        revision_id: The ID of the revision.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the revision in the ``response`` field.

    Raises:
        Fileset_GET_Error: If the request returns a non-2xx status.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files/{file_id}/revisions/{revision_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=file_id, res=res)

    return res


# ---------------------------------------------------------------------------
# GET /data/v1/data-files/{fileId}/revisions/{revisionId}/details
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_data_file_revision_details(
    auth: DomoAuth,
    file_id: str,
    revision_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Retrieve the details of a specific revision of a Domo data file.

    Response shape is unverified against a live Domo.

    Args:
        auth: Authentication object for Domo APIs.
        file_id: The ID of the data file.
        revision_id: The ID of the revision.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the revision details in the ``response`` field.

    Raises:
        Fileset_GET_Error: If the request returns a non-2xx status.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files/{file_id}/revisions/{revision_id}/details"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=file_id, res=res)

    return res


# ---------------------------------------------------------------------------
# GET /data/v1/data-files/{id}/details  - Get File Details
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_data_file_details(
    auth: DomoAuth,
    file_id: str,
    expand: str | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Retrieve the details of a Domo data file.

    Response shape is unverified against a live Domo.

    Args:
        auth: Authentication object for Domo APIs.
        file_id: The ID of the data file.
        expand: Optional ``expand`` query value (the register example is
            ``revisions``); only sent when given.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the file details in the ``response`` field.

    Raises:
        Fileset_GET_Error: If the request returns a non-2xx status.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/data/v1/data-files/{file_id}/details"
    params = {"expand": expand} if expand is not None else None

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        params=params,
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=file_id, res=res)

    return res


# ---------------------------------------------------------------------------
# GET /recall/v1/indexes/{indexId}/access  - Get Recall Index Access
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_recall_index_access(
    auth: DomoAuth,
    index_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the access list for a Recall (vectorDB) index.

    Lives here beside ``create_filesets_index``, the existing ``recall/v1``
    route. Response shape is unverified against a live Domo.

    Args:
        auth: Authentication object for Domo APIs.
        index_id: The ID of the Recall index.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the access list in the ``response`` field.

    Raises:
        Fileset_GET_Error: If the request returns a non-2xx status.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/recall/v1/indexes/{index_id}/access"
    )

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=index_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{filesetId}/query  - AI Query Fileset
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def query_fileset(
    auth: DomoAuth,
    fileset_id: str,
    query: str,
    directory_path: str | None = None,
    top_k: int | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Perform an AI search query across indexed files in a fileset.

    Args:
        auth: Authentication object for Domo APIs.
        fileset_id: The ID of the fileset to query.
        query: The search text.
        directory_path: Optional directory path to scope the search.
        top_k: Optional maximum number of results to return.
        context: Optional route context.
        **context_kwargs: Additional context parameters.

    Returns:
        ResponseGetData with the query results.

    Shape::

        {"matches": [{"content":  {"text", "type"},
                      "metadata": {"fileId", "path"},
                      "score":    0.6334517}]}

    `score` is a float ~0-1. Metric undocumented — thresholds tuned on another
    embedding model do NOT transfer; re-derive per corpus.

    `directory_path` -> API `pathPrefixFilter`. Scopes retrieval to a sub-tree,
    but access is granted per FILESET (`get_fileset_access`) — a prefix narrows
    results, it does not isolate permissions.

    SKIPPED files never appear in `matches` (see module docstring).
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/query"

    body: dict[str, Any] = {"query": query}
    if directory_path is not None:
        body["directoryPath"] = directory_path
    if top_k is not None:
        body["topK"] = top_k

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{id}/access  - Get Fileset Access
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_fileset_access(
    auth: DomoAuth,
    fileset_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get the access list for a fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/access"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{id}/access  - Share Fileset (Add Access)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def share_fileset(
    auth: DomoAuth,
    fileset_id: str,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Add access entries to a fileset. The body must contain a 'fileSetAccess' key
    with a list of access entries. Each entry has entityId (int), entityType ('USER'|'GROUP'),
    and permission ('READ'). Cannot include OWNER permission entries."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/access"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(operation="share", fileset_id=fileset_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /files/v1/filesets/{id}/ownership  - Transfer Fileset Ownership
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def transfer_fileset_ownership(
    auth: DomoAuth,
    fileset_id: str,
    user_id: int,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Transfer ownership of a fileset to a different user."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/ownership"

    body = {"userId": user_id}

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Fileset_CRUD_Error(
            operation="transfer ownership", fileset_id=fileset_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# GET /files/v1/filesets/{id}/stats  - Get Fileset Stats
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_fileset_stats(
    auth: DomoAuth,
    fileset_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get file type counts and index status for a fileset."""
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/files/v1/filesets/{fileset_id}/stats"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise Fileset_GET_Error(fileset_id=fileset_id, res=res)

    return res
