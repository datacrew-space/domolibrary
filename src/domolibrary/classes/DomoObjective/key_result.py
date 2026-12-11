"""Class-based approach for interacting with an objective's key results."""

from __future__ import annotations

__all__ = ["DomoKeyResult", "DomoKeyResults"]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...routes.objectives import key_results as objectives_routes_key_results


@dataclass
class DomoKeyResult:
    """Represents a single key result belonging to an objective."""

    id: int
    name: str = None
    description: str = None
    state: str = None
    status: str = None
    owner_id: int = None
    owner_type: str = None
    owners: list[Any] = None
    resource_id: str = None
    resource_type: str = None
    measurement: str = None
    start_value: float = None
    current_value: float = None
    target_value: float = None
    color_value: str = None
    operator: str = None
    raw: dict = field(repr=False, default=None)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DomoKeyResult:
        return cls(
            id=obj.get("id"),
            name=obj.get("name"),
            description=obj.get("description"),
            state=obj.get("state"),
            status=obj.get("status"),
            owner_id=obj.get("ownerId"),
            owner_type=obj.get("ownerType"),
            owners=obj.get("owners"),
            resource_id=obj.get("resourceId"),
            resource_type=obj.get("resourceType"),
            measurement=obj.get("measurement"),
            start_value=obj.get("startValue"),
            current_value=obj.get("currentValue"),
            target_value=obj.get("targetValue"),
            color_value=obj.get("colorValue"),
            operator=obj.get("operator"),
            raw=obj,
        )


@dataclass
class DomoKeyResults(DomoSubEntity):
    """Sub-entity for managing an objective's key results."""

    key_results: list[DomoKeyResult] = field(default_factory=list)

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoKeyResult]:
        """Populate key results from the parent objective's raw data."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        raw = getattr(self.parent, "raw", None) or {}
        self.key_results = [
            DomoKeyResult.from_dict(obj) for obj in raw.get("keyResults", [])
        ]
        return self.key_results

    async def create(
        self,
        name: str,
        owner_id: int,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoKeyResult:
        """Create a new key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_key_results.create_key_result(
            auth=self.auth,
            name=name,
            owner_id=owner_id,
            context=context,
        )

        if return_raw:
            return res

        key_result = DomoKeyResult.from_dict(res.response)
        self.key_results.append(key_result)
        return key_result

    async def update(
        self,
        key_result_id: int | str,
        payload: dict,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoKeyResult:
        """Update an existing key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_key_results.update_key_result(
            auth=self.auth,
            key_result_id=key_result_id,
            payload=payload,
            context=context,
        )

        return DomoKeyResult.from_dict(res.response)

    async def update_tags(
        self,
        key_result_id: int | str,
        tag_ids: list[int],
        period_id: int | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Replace the tags assigned to a key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await objectives_routes_key_results.update_key_result_tags(
            auth=self.auth,
            key_result_id=key_result_id,
            tag_ids=tag_ids,
            period_id=period_id,
            context=context,
        )

    async def delete(
        self,
        key_result_id: int | str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete a key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_key_results.delete_key_result(
            auth=self.auth,
            key_result_id=key_result_id,
            context=context,
        )

        self.key_results = [
            kr for kr in self.key_results if str(kr.id) != str(key_result_id)
        ]
        return res

    async def get_chart(
        self,
        key_result_id: int | str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get chart data for a key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await objectives_routes_key_results.get_key_result_chart(
            auth=self.auth,
            key_result_id=key_result_id,
            context=context,
        )

    async def get_values(
        self,
        key_result_id: int | str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get historical values for a key result."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await objectives_routes_key_results.get_key_result_values(
            auth=self.auth,
            key_result_id=key_result_id,
            context=context,
        )
