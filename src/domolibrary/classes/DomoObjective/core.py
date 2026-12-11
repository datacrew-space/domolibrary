"""Class-based approach for interacting with Domo Goals (Objectives)."""

from __future__ import annotations

__all__ = ["DomoObjective", "DomoObjective_NoMatchError", "DomoObjectives"]

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity, DomoManager
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...routes.objectives import core as objectives_routes_core
from ...routes.objectives import crud as objectives_routes_crud
from ...utils import convert as cd
from .key_result import DomoKeyResults
from .tag import DomoObjectiveTags


class DomoObjective_NoMatchError(ClassError):
    """Raised when a specific objective cannot be found."""

    def __init__(self, objective_id, domo_instance, **kwargs):
        super().__init__(
            message=f"Objective '{objective_id}' not found",
            entity_id=objective_id,
            domo_instance=domo_instance,
            **kwargs,
        )


@dataclass
class DomoObjective(DomoEntity):
    """Represents a Domo Goal/Objective."""

    entity_type: ClassVar[str] = "OBJECTIVE"
    has_lineage: ClassVar[bool] = False

    id: int
    auth: DomoAuth = field(repr=False)

    name: str = None
    description: str = None
    starts_at: Any = None
    expires_at: Any = None
    status: str = None
    owner_id: int = None
    owners: list[Any] = None
    assignees: list[Any] = None
    period_id: int = None
    parent_id: int = None
    tags: list[Any] = None
    write_access: bool = None
    type: str = None

    KeyResults: DomoKeyResults = field(repr=False, init=False, default=None)
    Tags: DomoObjectiveTags = field(repr=False, init=False, default=None)

    def __post_init__(self):
        self.KeyResults = DomoKeyResults.from_parent(parent=self)
        self.Tags = DomoObjectiveTags.from_parent(parent=self)

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/goals/{self.id}"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any], **kwargs) -> DomoObjective:
        """Converts an objectives API response into a DomoObjective instance."""

        return cls(
            id=obj.get("id"),
            auth=auth,
            name=obj.get("name"),
            description=obj.get("description"),
            starts_at=cd.convert_string_to_datetime(obj.get("startsAt")),
            expires_at=cd.convert_string_to_datetime(obj.get("expiresAt")),
            status=obj.get("status"),
            owner_id=obj.get("ownerId"),
            owners=obj.get("owners"),
            assignees=obj.get("assignees"),
            period_id=obj.get("periodId"),
            parent_id=obj.get("parentId"),
            tags=obj.get("tags"),
            write_access=obj.get("writeAccess"),
            type=obj.get("type"),
            raw=obj,
            **kwargs,
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        objective_id: int | str,
        period_id: int | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoObjective:
        """Retrieve a single objective by ID.

        The Goals API does not expose a dedicated "get objective by id"
        endpoint, so this searches all objectives and matches by ID.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_core.get_objectives(
            auth=auth,
            period_id=period_id,
            context=context,
        )

        if return_raw:
            return res

        for obj in res.response:
            if str(obj.get("id")) == str(objective_id):
                return cls.from_dict(auth=auth, obj=obj)

        raise DomoObjective_NoMatchError(
            objective_id=objective_id, domo_instance=auth.domo_instance
        )

    @classmethod
    async def get_entity_by_id(cls, entity_id, **kwargs) -> DomoObjective:
        """Alias for get_by_id."""
        return await cls.get_by_id(objective_id=entity_id, **kwargs)

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        name: str,
        period_id: int,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoObjective:
        """Create a new objective."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_crud.create_objective(
            auth=auth,
            name=name,
            period_id=period_id,
            context=context,
        )

        if return_raw:
            return res

        return cls.from_dict(auth=auth, obj=res.response)

    async def update(
        self,
        payload: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoObjective:
        """Update this objective."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        payload = payload or objectives_routes_crud.generate_create_objective_body(
            name=self.name,
            period_id=self.period_id,
            description=self.description,
            status=self.status,
            owner_id=self.owner_id,
            owners=self.owners,
            assignees=self.assignees,
            parent_id=self.parent_id,
            tags=self.tags,
            write_access=self.write_access,
            type=self.type,
        )

        res = await objectives_routes_crud.update_objective(
            auth=self.auth,
            objective_id=self.id,
            payload=payload,
            period_id=self.period_id,
            context=context,
        )

        if return_raw:
            return res

        updated = self.from_dict(auth=self.auth, obj=res.response)
        self.__dict__.update(
            {
                k: v
                for k, v in updated.__dict__.items()
                if k not in ("KeyResults", "Tags")
            }
        )
        return self

    async def delete(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete this objective."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await objectives_routes_crud.delete_objective(
            auth=self.auth,
            objective_id=self.id,
            context=context,
        )


@dataclass
class DomoObjectives(DomoManager):
    """Manager for retrieving collections of objectives."""

    objectives: list[DomoObjective] = None

    async def get(
        self,
        period_id: int | None = None,
        filter_key_results: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoObjective]:
        """Search for objectives."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_core.get_objectives(
            auth=self.auth,
            period_id=period_id,
            filter_key_results=filter_key_results,
            context=context,
        )

        if return_raw:
            return res

        self.objectives = [
            DomoObjective.from_dict(auth=self.auth, obj=obj) for obj in res.response
        ]
        return self.objectives
