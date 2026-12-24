from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from ..auth.base import DomoAuth
from ..base.entities import DomoEntity, DomoManager
from ..client.context import RouteContext
from ..client.response import ResponseGetData
from ..routes import metrics as metric_routes

__all__ = ["DomoMetric", "DomoMetrics"]


@dataclass(eq=False)
class DomoMetric(DomoEntity):
    """Domo Metric entity."""

    entity_type: ClassVar[str] = "METRIC"
    has_lineage: ClassVar[bool] = False

    id: str
    auth: DomoAuth = field(repr=False)
    raw: dict = field(default_factory=dict, repr=False)

    name: str | None = None
    owner_id: str | None = field(repr=False, default=None)

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/kpis/details/{self.id}"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoMetric:
        """Convert an API response dict to a DomoMetric instance."""
        return cls(
            auth=auth,
            id=str(obj.get("id") or obj.get("metricId") or ""),
            name=obj.get("name"),
            owner_id=str(obj["ownerId"]) if obj.get("ownerId") else None,
            raw=obj,
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        metric_id: str,
        **kwargs,
    ) -> DomoMetric:
        """Not supported — the Metrics API has no individual get-by-ID endpoint."""
        raise NotImplementedError(
            "DomoMetric does not support get_by_id — "
            "use DomoMetrics.get() or DomoMetrics.get_owned_by()."
        )

    @classmethod
    async def get_entity_by_id(
        cls, entity_id: str, auth: DomoAuth, **kwargs
    ) -> DomoMetric:
        """Internal wrapper used by the base refresh() method."""
        return await cls.get_by_id(auth=auth, metric_id=entity_id, **kwargs)

    async def update_owner(
        self,
        to_user_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoMetric:
        """Transfer ownership of this metric to another user."""
        await metric_routes.update_metric_owner(
            auth=self.auth,
            metric_id=self.id,
            to_user_id=to_user_id,
            context=context,
        )
        self.owner_id = to_user_id
        return self


@dataclass
class DomoMetrics(DomoManager):
    """Collection manager for DomoMetric objects."""

    auth: DomoAuth = field(repr=False)

    async def get(
        self,
        filter_body: dict | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoMetric] | ResponseGetData:
        """Retrieve metrics, optionally filtered by a custom body."""
        res = await metric_routes.get_metrics(
            auth=self.auth,
            filter_body=filter_body,
            context=context,
        )

        if return_raw:
            return res

        items = res.response if isinstance(res.response, list) else []
        return [DomoMetric.from_dict(auth=self.auth, obj=obj) for obj in items]

    async def get_owned_by(
        self,
        user_id: str,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoMetric] | ResponseGetData:
        """Retrieve all metrics owned by a specific user."""
        res = await metric_routes.get_owned_metrics(
            auth=self.auth,
            user_id=user_id,
            context=context,
        )

        if return_raw:
            return res

        items = res.response if isinstance(res.response, list) else []
        return [DomoMetric.from_dict(auth=self.auth, obj=obj) for obj in items]

    async def transfer_all(
        self,
        from_user_id: str,
        to_user_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData:
        """Transfer all metrics from one user to another."""
        return await metric_routes.transfer_metrics(
            auth=self.auth,
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            context=context,
        )
