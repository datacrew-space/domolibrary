"""Lineage handler for Dataflow entities."""

from __future__ import annotations

__all__ = ["DomoLineageLink_Dataflow", "DomoLineage_Dataflow"]

from dataclasses import dataclass

import httpx

from ...client.context import RouteContext
from ..subentity.lineage.base import DomoLineage, register_lineage
from ..subentity.lineage.lineage_link import (
    DomoLineage_Link,
    register_lineage_link,
)


@register_lineage("DomoDataflow", "MagicETL_Dataflow")
@dataclass
class DomoLineage_Dataflow(DomoLineage):
    """Lineage handler for dataflow entities."""


@register_lineage_link("DATAFLOW")
@dataclass
class DomoLineageLink_Dataflow(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        from .core import DomoDataflow

        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoDataflow.get_by_id(
            dataflow_id=self.id,
            auth=self.auth,
            context=context,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DomoLineageLink_Dataflow):
            return False
        return self.id == other.id and self.type == other.type
