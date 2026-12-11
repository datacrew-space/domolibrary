from __future__ import annotations

__all__ = [
    "DomoFileset",
    "DomoFilesetAccessController",
    "DomoFileset_Files",
    "DomoFileset_Index",
    "DomoFilesets",
]

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth import DomoAuth
from ...base.entities import DomoEntity, DomoManager, DomoSubEntity
from ...client.context import RouteContext
from ...client.response import ResponseGetData
from ...routes import filesets as fileset_routes
from .access_controller import DomoFilesetAccessController


# ---------------------------------------------------------------------------
# DomoFileset – single fileset entity  # noqa: RUF003
# ---------------------------------------------------------------------------


@dataclass
class DomoFileset(DomoEntity):
    """Represents a single Domo Fileset entity."""

    entity_type: ClassVar[str] = "FILESET"
    has_lineage: ClassVar[bool] = False

    id: str
    auth: DomoAuth = field(repr=False)
    raw: dict = field(default_factory=dict, repr=False)

    name: str | None = None
    description: str | None = None
    ai_enabled: bool | None = None
    index_status: str | None = None
    connector: str | None = None
    created: str | None = None
    created_by: int | None = None
    updated: str | None = None
    updated_by: int | None = None
    owner: str | None = None
    size: int | None = None
    file_count: int | None = None
    account_id: int | None = None
    connector_context: str | None = None
    permission: str | None = None

    # Sub-entities (wired in __post_init__)
    Files: DomoFileset_Files | None = field(default=None, repr=False, init=False)
    Index: DomoFileset_Index | None = field(default=None, repr=False, init=False)
    Access: DomoFilesetAccessController | None = field(
        default=None, repr=False, init=False
    )

    def __post_init__(self) -> None:
        """Wire the ``Files``, ``Index`` and ``Access`` sub-entities to this fileset."""
        self.Files = DomoFileset_Files.from_parent(parent=self)
        self.Index = DomoFileset_Index.from_parent(parent=self)
        self.Access = DomoFilesetAccessController.from_parent(parent=self)

    @property
    def display_url(self) -> str:
        """Return the Domo UI URL for this fileset."""
        return f"https://{self.auth.domo_instance}.domo.com/data/documents/{self.id}"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoFileset:
        """Build a fileset from an API payload.

        Args:
            auth: Authentication object for Domo APIs.
            obj: Fileset payload as returned by the fileset routes. Missing
                keys become ``None``.

        Returns:
            The populated ``DomoFileset``.
        """
        return cls(
            auth=auth,
            id=str(obj.get("id")),
            name=obj.get("name"),
            description=obj.get("description"),
            ai_enabled=obj.get("aiEnabled"),
            index_status=obj.get("indexStatus"),
            connector=obj.get("connector"),
            created=obj.get("created"),
            created_by=obj.get("createdBy"),
            updated=obj.get("updated"),
            updated_by=obj.get("updatedBy"),
            owner=obj.get("owner"),
            size=obj.get("size"),
            file_count=obj.get("fileCount"),
            account_id=obj.get("accountId"),
            connector_context=obj.get("connectorContext"),
            permission=obj.get("permission"),
            raw=obj,
        )

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Any | None = None,
        parent_auth: Any | None = None,
        **kwargs: Any,
    ) -> DomoFileset:
        """Internal wrapper used by the base ``refresh()`` method.

        Args:
            auth: Authentication object for Domo APIs.
            entity_id: The fileset ID.
            debug_num_stacks_to_drop: Stack frames to drop in debug output.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            check_if_published: Unused; accepted for base-class compatibility.
            parent_auth_retrieval_fn: Unused; accepted for base-class compatibility.
            parent_auth: Unused; accepted for base-class compatibility.
            **kwargs: Ignored additional parameters.

        Returns:
            The retrieved ``DomoFileset``.
        """
        return await cls.get_by_id(
            auth=auth,
            fileset_id=entity_id,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            debug_api=debug_api,
            session=session,
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        fileset_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoFileset | ResponseGetData:
        """Retrieve a fileset by ID.

        Args:
            auth: Authentication object for Domo APIs.
            fileset_id: The fileset ID.
            debug_num_stacks_to_drop: Stack frames to drop in debug output.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            A ``DomoFileset``, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await fileset_routes.get_fileset_by_id(
            auth=auth,
            fileset_id=fileset_id,
            context=context,
        )

        if return_raw:
            return res

        return cls.from_dict(auth=auth, obj=res.response)

    async def update(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoFileset | ResponseGetData:
        """Update this fileset, then refresh it.

        Args:
            body: Fields to update.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            This fileset (refreshed), or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.update_fileset(
            fileset_id=self.id,
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        await self.refresh()
        return self

    async def delete(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> bool | ResponseGetData:
        """Delete this fileset.

        Args:
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            ``True`` when the delete succeeded, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.delete_fileset(
            fileset_id=self.id,
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        return res.is_success


# ---------------------------------------------------------------------------
# DomoFilesets – collection manager  # noqa: RUF003
# ---------------------------------------------------------------------------


@dataclass
class DomoFilesets(DomoManager):
    """Collection manager for DomoFileset objects."""

    auth: DomoAuth = field(repr=False)

    async def get(
        self,
        limit: int | None = None,
        offset: int | None = None,
        body: dict[str, Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoFileset] | ResponseGetData:
        """Search or list filesets and return ``DomoFileset`` instances.

        Args:
            limit: Unused; accepted for interface compatibility.
            offset: Unused; accepted for interface compatibility.
            body: Optional custom search body.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            A list of ``DomoFileset``, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.search_filesets(
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        filesets = res.response if isinstance(res.response, list) else []
        return [DomoFileset.from_dict(auth=self.auth, obj=fs) for fs in filesets]

    async def create(
        self,
        name: str,
        description: str | None = None,
        body: dict[str, Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoFileset | ResponseGetData:
        """Create a new fileset and return a ``DomoFileset`` instance.

        Args:
            name: Name of the new fileset.
            description: Optional description.
            body: Optional full request body; overrides ``name`` and ``description``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The created ``DomoFileset``, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not body:
            body = {"name": name}
            if description is not None:
                body["description"] = description

        res = await fileset_routes.create_fileset(
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return DomoFileset.from_dict(auth=self.auth, obj=res.response)


# ---------------------------------------------------------------------------
# DomoFileset_Files – sub-entity for file operations within a fileset  # noqa: RUF003
# ---------------------------------------------------------------------------


@dataclass
class DomoFileset_Files(DomoSubEntity):
    """Sub-entity for interacting with files within a DomoFileset."""

    async def search(
        self,
        directory_path: str | None = None,
        loop_until_end: bool = False,
        limit: int = 100,
        maximum: int = 0,
        body: dict[str, Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_loop: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[dict] | ResponseGetData:
        """Search files within this fileset.

        Args:
            directory_path: Optional directory path to scope the search.
            loop_until_end: If True, retrieve all files across all pages.
            limit: Maximum files per request (pagination).
            maximum: Maximum total files to retrieve (0 = no limit).
            body: Optional custom search body.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            debug_loop: If True, print pagination debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.search_fileset_files(
            auth=self.auth,
            domo_fileset_id=self.parent.id,
            body=body,
            directory_path=directory_path or "",
            immediate_children=False if loop_until_end else (not directory_path),
            loop_until_end=loop_until_end,
            limit=limit,
            maximum=maximum,
            debug_loop=debug_loop,
            context=context,
        )

        if return_raw:
            return res

        if isinstance(res.response, list):
            return res.response
        if isinstance(res.response, dict) and "files" in res.response:
            return res.response["files"]
        return []

    async def get_by_id(
        self,
        file_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """Get a file from this fileset by file ID.

        Args:
            file_id: The file ID.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The file payload, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.get_fileset_file(
            auth=self.auth,
            fileset_id=self.parent.id,
            file_id=file_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_by_path(
        self,
        file_path: str,
        body: dict[str, Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """Get a file from this fileset by path.

        Args:
            file_path: Path of the file within the fileset.
            body: Optional custom request body; overrides ``file_path``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The file payload, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not body:
            body = {"filePath": file_path}

        res = await fileset_routes.get_fileset_file_by_path(
            auth=self.auth,
            fileset_id=self.parent.id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def upload(
        self,
        file_name: str,
        file_content: bytes | str,
        directory_path: str | None = None,
        content_type: str | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """Upload a file to this fileset.

        Args:
            file_name: Name of the file, including extension.
            file_content: File content as bytes or text.
            directory_path: Optional target directory within the fileset.
            content_type: MIME type; defaults to ``text/plain``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The upload response payload, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.upload_fileset_file(
            auth=self.auth,
            fileset_id=self.parent.id,
            file_name=file_name,
            file_content=file_content,
            directory_path=directory_path or "",
            content_type=content_type or "text/plain",
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def download(
        self,
        file_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> bytes | ResponseGetData:
        """Download a file from this fileset by file ID.

        Args:
            file_id: The file ID.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The raw file bytes, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.download_fileset_file(
            auth=self.auth,
            fileset_id=self.parent.id,
            file_id=file_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def download_by_path(
        self,
        file_path: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> bytes | ResponseGetData:
        """Download a file from this fileset by path.

        Args:
            file_path: Path of the file within the fileset, e.g. ``dir/name.md``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The raw file bytes, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.download_fileset_file_by_path(
            auth=self.auth,
            fileset_id=self.parent.id,
            path=file_path,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def delete_by_id(
        self,
        file_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> bool | ResponseGetData:
        """Delete a file from this fileset by file ID.

        Args:
            file_id: The file ID.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            ``True`` when the delete succeeded, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.delete_fileset_file(
            auth=self.auth,
            fileset_id=self.parent.id,
            file_id=file_id,
            context=context,
        )

        if return_raw:
            return res

        return res.is_success

    async def delete_by_path(
        self,
        file_path: str,
        body: dict[str, Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> bool | ResponseGetData:
        """Delete a file from this fileset by path.

        Args:
            file_path: Path of the file within the fileset.
            body: Optional custom request body; overrides ``file_path``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            ``True`` when the delete succeeded, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not body:
            body = {"filePath": file_path}

        res = await fileset_routes.delete_fileset_file_by_path(
            auth=self.auth,
            fileset_id=self.parent.id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.is_success


# ---------------------------------------------------------------------------
# DomoFileset_Index – sub-entity for index/AI operations within a fileset  # noqa: RUF003
# ---------------------------------------------------------------------------


@dataclass
class DomoFileset_Index(DomoSubEntity):
    """Sub-entity for interacting with index/AI features of a DomoFileset."""

    async def query(
        self,
        query_text: str,
        directory_path: str | None = None,
        top_k: int | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[dict] | ResponseGetData:
        """Query the fileset index for relevant documents.

        Args:
            query_text: Natural-language query.
            directory_path: Optional directory to scope the query.
            top_k: Optional maximum number of matches.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The query response payload, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.query_fileset(
            auth=self.auth,
            fileset_id=self.parent.id,
            query=query_text,
            directory_path=directory_path,
            top_k=top_k,
            context=context,
        )

        if return_raw:
            return res

        return res.response if isinstance(res.response, list) else res.response  # noqa: RUF034

    async def create(
        self,
        index_id: str,
        embedding_model: str = "domo.domo_ai.domo-embed-text-multilingual-v1:cohere",
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """Create a vectorDB index for this fileset.

        Args:
            index_id: ID for the new index.
            embedding_model: Embedding model identifier.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The created index payload, or the raw ``ResponseGetData`` when ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.create_filesets_index(
            auth=self.auth,
            index_id=index_id,
            embedding_model=embedding_model,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_access(
        self,
        index_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """Get the access list for a Recall (vectorDB) index.

        Args:
            index_id: The ID of the Recall index, as passed to ``create``.
            return_raw: If True, return the raw ResponseGetData.
            debug_api: If True, print API debug info.
            session: Optional httpx.AsyncClient session.
            context: Optional RouteContext.
            **context_kwargs: Additional context parameters.

        Returns:
            The access list payload, or the raw ``ResponseGetData`` when
            ``return_raw``.

        Raises:
            RouteError: If the underlying route request fails.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileset_routes.get_recall_index_access(
            auth=self.auth,
            index_id=index_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def rag_chat(
        self,
        question: str,
        *,
        directory_path: str | None = None,
        top_k: int = 5,
        score_threshold: float = 0.6,
        llm_url: str | None = None,
        llm_model: str = "qwen3.5-9b",
        llm_api_key: str = "no-key-required",
        system_prompt: str | None = None,
        return_context: bool = False,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict | ResponseGetData:
        """RAG chat: query fileset, assemble context, synthesize answer with LLM.

        This is the "Option C" convenience method that wraps:
        1. fileset_routes.query_fileset() — retrieve relevant chunks
        2. Context assembly — filter by score, format chunks
        3. LLM synthesis — call external LLM (gateway) or Domo native LLM

        Args:
            question: The user's question.
            directory_path: Optional directory to scope the search (e.g., "api-reference/").
            top_k: Maximum number of chunks to retrieve.
            score_threshold: Minimum relevance score to include (default 0.6).
            llm_url: External LLM endpoint URL (e.g., "http://localhost:7630/v1/chat/completions").
                      If None, attempts to use Domo native LLM (may not be available on all instances).
            llm_model: Model name for external LLM (default "qwen3.5-9b").
            llm_api_key: API key for external LLM (default "no-key-required" for gateway).
            system_prompt: Override the default RAG system prompt.
            return_context: If True, include raw context chunks in response.
            return_raw: If True, return raw ResponseGetData from LLM call.
            debug_api: Enable API debug logging.
            session: Optional shared httpx.AsyncClient.
            context: Route context.
            **context_kwargs: Additional context parameters.

        Returns:
            dict with:
                - "answer": The synthesized answer string.
                - "sources": List of {"path": str, "score": float}.
                - "context": List of chunk dicts (only if return_context=True).
        """
        from ...routes import ai as ai_routes

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        # Step 1: Query fileset for relevant chunks
        query_res = await fileset_routes.query_fileset(
            auth=self.auth,
            fileset_id=self.parent.id,
            query=question,
            directory_path=directory_path,
            top_k=top_k,
            context=context,
        )

        matches = query_res.response.get("matches", [])

        # Step 2: Filter by score threshold
        filtered = [m for m in matches if m.get("score", 0) >= score_threshold]

        if not filtered:
            return {
                "answer": "I couldn't find any relevant information in the indexed documents.",
                "sources": [],
                "context": [] if return_context else None,
            }

        # Step 3: Assemble context from chunks
        context_chunks = []
        sources = []
        for m in filtered:
            metadata = m.get("metadata", {})
            content = m.get("content", {})
            path = metadata.get("path", "unknown")
            score = m.get("score", 0)

            text = content.get("text", "") if isinstance(content, dict) else ""
            if not text:
                text = m.get("content", "") if isinstance(m.get("content"), str) else ""

            context_chunks.append(f"Source: {path}\n{text}")
            sources.append({"path": path, "score": score})

        context_text = "\n\n---\n\n".join(context_chunks)

        # Step 4: Build RAG prompt
        default_system = (
            "You are a helpful assistant that answers questions based on provided context. "
            "Use ONLY the information from the context to answer. "
            "If the context doesn't contain enough information to answer the question, say so. "
            "Cite sources when possible by mentioning the file path."
        )
        prompt = (
            f"Context:\n{context_text}\n\n"
            f"Question: {question}\n\n"
            "Answer the question based on the context above. Cite sources when helpful."
        )

        # Step 5: Call LLM for synthesis
        if llm_url:
            # External LLM (e.g., gateway)
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {llm_api_key}",
            }
            body = {
                "model": llm_model,
                "messages": [
                    {"role": "system", "content": system_prompt or default_system},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
            }

            client = session or httpx.AsyncClient(timeout=60.0)
            try:
                res = await client.post(llm_url, headers=headers, json=body)
                res.raise_for_status()
                llm_response = res.json()
                answer = (
                    llm_response.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )
            finally:
                if not session:
                    await client.aclose()
        else:
            # Domo native LLM
            chat_body = {
                "input": prompt,
                "promptTemplate": {"template": "${input}"},
                "model": "domo.domo_ai.domogpt-chat-medium-v1.1:anthropic",
            }

            llm_res = await ai_routes.llm_generate_text(
                text_input=prompt,
                auth=self.auth,
                chat_body=chat_body,
                return_raw=return_raw,
                context=context,
            )

            if return_raw:
                return llm_res

            answer = llm_res.response.get("output", "")

        return {
            "answer": answer,
            "sources": sources,
            "context": context_chunks if return_context else None,
        }
