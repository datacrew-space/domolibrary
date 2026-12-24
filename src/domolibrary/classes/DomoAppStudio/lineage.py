"""Lineage handler for AppStudio entities."""

from __future__ import annotations

__all__ = ["DomoLineage_AppStudio"]

from dataclasses import dataclass

import httpx

from ...base.exceptions import ClassError, DomoError
from ...client.context import RouteContext
from ...routes import appstudio as appstudio_routes
from ..subentity.lineage.base import DomoLineage, register_lineage
from ..subentity.lineage.lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
)
from ..subentity.lineage.publish_models import GapReason


@register_lineage("DomoAppStudio")
@dataclass
class DomoLineage_AppStudio(DomoLineage):
    """Lineage handler for AppStudio entities.

    AppStudio apps contain views (pages/stacks). Each view may contain
    cards. This lineage handler returns the views as immediate dependencies.
    """

    async def get_datacenter_lineage(self, *args, **kwargs) -> list[DomoLineage_Link]:
        """The app's upstream; a refusal is listed as a gap.

        Observed, unverified elsewhere: whether the lineage API answers for a
        ``DATA_APP``.
        """
        try:
            return await super().get_datacenter_lineage(*args, **kwargs)
        except DomoError as exc:
            await self._record_gap(GapReason.REQUEST_REFUSED, str(exc))
            self.lineage = []
            return []

    async def _get_immediate_lineage(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        max_depth: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get the AppStudio's immediate dependencies (views/pages).

        Fetches the AppStudio structure and returns lineage links for
        each view (page) contained in the app.
        """
        if not self.parent:
            raise ClassError(
                message="Parent must be set. Use from_parent() to create lineage with a parent.",
                cls_instance=self,
            )

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        # If lineage was already set, return a copy to avoid external mutations
        if self.lineage:
            return list(self.lineage)

        # Fetch the AppStudio structure to get its views
        res = await appstudio_routes.get_appstudio_by_id(
            auth=self.auth,
            appstudio_id=str(self.parent.id),
            context=context,
        )

        if not res.is_success:
            return []

        app_data = res.response
        views = app_data.get("views", [])

        lineage: list[DomoLineage_Link] = []
        for view in views:
            view_id = str(view.get("viewId", ""))
            if not view_id:
                continue

            # Create a PAGE lineage link for each view
            link_cls = _get_lineage_link_class("PAGE")
            link = link_cls(
                auth=self.auth,
                id=view_id,
                entity=None,
                _type="PAGE",
                dependents=[],
                dependencies=[],
            )
            lineage.append(link)

        return lineage
