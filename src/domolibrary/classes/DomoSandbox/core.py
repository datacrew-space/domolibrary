__all__ = [
    "DomoRepository",
    "DomoSandbox",
    "Sandbox_CRUD_Error",
    # Sandbox Route Exceptions
    "Sandbox_GET_Error",
]

import datetime as dt
from dataclasses import dataclass, field
from typing import Any, ClassVar

import dateutil.parser as dtut
import httpx
import pandas as pd

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity_w_Lineage, DomoManager
from ...client import response as rgd
from ...client.context import RouteContext
from ...models.sandbox import (
    CommitCreate,
    ContentMapping,
    PromoteAndSeedRequest,
    RepositoryPermissionUpdate,
)
from ...routes import sandbox as sandbox_routes
from ...routes.sandbox import Sandbox_CRUD_Error, Sandbox_GET_Error
from .lineage import DomoLineage_Sandbox


@dataclass
class DomoRepository(DomoEntity_w_Lineage):
    entity_type: ClassVar[str] = "REPOSITORY"

    # All fields need defaults because Python 3.13 treats the parent's `name`
    # @property as a descriptor-default, so any field after it must also have a default.
    # This matches the DomoDataset_Default pattern.
    name: str = ""
    last_updated_dt: dt.datetime | None = None
    commit_dt: dt.datetime | None = None
    commit_version: str | None = None

    content_page_id_ls: list[str] | None = None
    content_card_id_ls: list[str] | None = None
    content_dataflow_id_ls: list[str] | None = None
    content_view_id_ls: list[str] | None = None

    def __post_init__(self):
        """Initialize lineage tracking for the repository."""
        self.lineage = DomoLineage_Sandbox.from_parent(parent=self, auth=self.auth)

    @property
    def display_url(self):
        return f"https://{self.auth.domo_instance}.domo.com/admin/sandbox/repositories/{self.id}"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]):
        """Create DomoRepository instance from API response dictionary.

        Args:
            auth: Authentication object
            obj: API response dictionary

        Returns:
            DomoRepository instance
        """
        return cls(
            auth=auth,
            id=obj["id"],
            raw=obj,
            name=obj["name"],
            content_page_id_ls=obj["repositoryContent"]["pageIds"],
            content_card_id_ls=obj["repositoryContent"]["cardIds"],
            content_dataflow_id_ls=obj["repositoryContent"]["dataflowIds"],
            content_view_id_ls=obj["repositoryContent"]["viewIds"],
            last_updated_dt=dtut.parse(obj["updated"]).replace(tzinfo=None),
            commit_dt=dtut.parse(obj["lastCommit"]["completed"]).replace(tzinfo=None),
            commit_version=obj["lastCommit"]["commitName"],
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        repository_id: str,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
    ):
        """Get a repository by ID using RouteContext for logging and caching."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=cls.__name__,
        )

        res = await sandbox_routes.get_repo_from_id(
            auth=auth,
            repository_id=repository_id,
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return res

        return cls.from_dict(obj=res.response, auth=auth)

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
    ):
        """Internal method to get entity by ID (required by DomoEntity_w_Lineage)."""
        return await cls.get_by_id(
            auth=auth,
            repository_id=entity_id,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
        )

    def convert_lineage_to_dataframe(self, return_raw: bool = False) -> pd.DataFrame:
        flat_lineage_ls = self.Lineage._flatten_lineage()

        output_ls = [
            {
                "sandbox_id": self.id,
                "sandbox_name": self.name,
                "version": self.commit_version,
                "commit_dt": self.commit_dt,
                "last_updated_dt": self.last_updated_dt,
                "entity_type": row.get("entity_type"),
                "entity_id": row.get("entity_id"),
            }
            for row in flat_lineage_ls
        ]

        if return_raw:
            return output_ls

        return pd.DataFrame(output_ls)

    async def commit(
        self,
        summary: str,
        hidden: bool = False,
        commit: CommitCreate | dict[str, Any] | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Create a commit on this repository (POST .../commitRequests).

        Args:
            summary: Commit summary (ignored if ``commit`` is provided)
            hidden: Whether the commit is hidden from the history UI
            commit: Optional full ``CommitCreate`` (or raw dict) overriding summary/hidden
        """
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        body = (
            commit
            if commit is not None
            else CommitCreate(summary=summary, hidden=hidden)
        )
        return await sandbox_routes.create_commit(
            auth=self.auth,
            repository_id=self.id,
            commit=body,
            context=context,
        )

    async def get_commits(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Get commits for this repository (GET .../commits)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.get_commits(
            auth=self.auth,
            repository_id=self.id,
            context=context,
        )

    async def get_commit_requests(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Get commit requests for this repository (GET .../commitRequests)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.get_commit_requests(
            auth=self.auth,
            repository_id=self.id,
            context=context,
        )

    async def get_permissions(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Get user/group permissions for this repository (GET .../permissions)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.get_repo_permissions(
            auth=self.auth,
            repository_id=self.id,
            context=context,
        )

    async def set_permissions(
        self,
        updates: list[RepositoryPermissionUpdate | dict[str, Any]],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Update user/group permissions for this repository (POST .../permissions).

        Args:
            updates: ``RepositoryPermissionUpdate`` entries (or raw dicts)
        """
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.update_repo_permissions(
            auth=self.auth,
            repository_id=self.id,
            updates=updates,
            context=context,
        )

    async def get_instance_access(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Get the instances with access to this repository (GET .../access)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.get_instance_access(
            auth=self.auth,
            repository_id=self.id,
            context=context,
        )

    async def set_instance_access(
        self,
        domains: list[str],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Set the instances with access to this repository (POST .../access).

        Args:
            domains: Instance domains, e.g. ``["sub.domain.tld"]``
        """
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.update_repo_instance_access(
            auth=self.auth,
            repository_id=self.id,
            domains=domains,
            context=context,
        )

    async def promote_and_link(
        self,
        deployment_id: str,
        commit_id: str,
        mapping: list[ContentMapping | dict[str, Any]] | None = None,
        seeding_repo_name: str | None = None,
        approval_id: str | None = None,
        request: PromoteAndSeedRequest | dict[str, Any] | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Promote a commit to a deployment and link/seed content (POST .../promoteAndSeed).

        Args:
            deployment_id: Target deployment
            commit_id: Commit to promote
            mapping: Content mapping entries (required if ``request`` not given)
            seeding_repo_name: Optional seeding repository name
            approval_id: Optional approval ID
            request: Optional full ``PromoteAndSeedRequest`` (or raw dict) overriding the above
        """
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        body = (
            request
            if request is not None
            else PromoteAndSeedRequest(
                commit_id=commit_id,
                mapping=mapping or [],
                seeding_repo_name=seeding_repo_name,
                approval_id=approval_id,
            )
        )
        return await sandbox_routes.promote_and_seed(
            auth=self.auth,
            repository_id=self.id,
            deployment_id=deployment_id,
            request=body,
            context=context,
        )


@dataclass
class DomoSandbox(DomoManager):
    auth: DomoAuth = field(repr=False)

    repositories: list[DomoRepository] | None = None

    async def get_repositories(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await sandbox_routes.get_shared_repos(
            auth=self.auth,
            context=context,
        )

        self.repositories = [
            DomoRepository.from_dict(obj=obj, auth=self.auth) for obj in res.response
        ]

        return self.repositories

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
        )
        await self.get_repositories(context=context)

        return self.repositories

    async def list_instances(
        self,
        limit: int = 250,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """List authorized instances (GET /version/v1/authorizations)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.get_instances(
            auth=self.auth,
            limit=limit,
            context=context,
        )

    async def update_instance_alias(
        self,
        aliased_domain: str,
        alias: str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Update an instance alias (POST /version/v1/authorizations/aliases)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.update_instance_alias(
            auth=self.auth,
            aliased_domain=aliased_domain,
            alias=alias,
            context=context,
        )

    async def search_commit_history(
        self,
        filters: dict | None = None,
        sort: str = "completed",
        order: str = "desc",
        date_filters: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Search commit history across repositories (POST /version/v1/commitRequests/search)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.search_commit_history(
            auth=self.auth,
            filters=filters,
            sort=sort,
            order=order,
            date_filters=date_filters,
            context=context,
        )

    async def search_promotion_history(
        self,
        filters: dict | None = None,
        sort: str = "completed",
        order: str = "desc",
        date_filters: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Search promotion history across repositories (POST /version/v1/promotions/search)."""
        context = RouteContext.build_context(
            context=context, session=session, debug_api=debug_api, **context_kwargs
        )
        return await sandbox_routes.search_promotion_history(
            auth=self.auth,
            filters=filters,
            sort=sort,
            order=order,
            date_filters=date_filters,
            context=context,
        )
