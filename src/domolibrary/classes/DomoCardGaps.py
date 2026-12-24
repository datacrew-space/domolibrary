from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from ..auth.base import DomoAuth
from ..client.context import RouteContext
from ..routes import card as card_routes
from ..routes import card_gaps as card_gaps_routes


@dataclass
class DomoCardGaps:
    """Route shims for card endpoints not yet covered by the entity classes.

    Not a Manager: it has no get() and returns no entity collection.
    """

    auth: DomoAuth = field(repr=False)

    async def get_cards_via_core(
        self,
        card_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_routes.get_card_by_id(
            card_id=card_id,
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_kpi_definition_via_core(
        self,
        card_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_routes.get_kpi_definition(
            auth=self.auth,
            card_id=card_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_apps_instances_instanceid_cards(
        self,
        instanceId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_apps_instances_instanceid_cards(
            auth=self.auth,
            instanceId=instanceId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_access_users_id_cards(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_access_users_id_cards(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_analytics_views_cards_counts(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_analytics_views_cards_counts(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_analytics_views_cards_increment(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_analytics_views_cards_increment(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_content_badges_cardid_problems(
        self,
        cardId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_content_badges_cardid_problems(
            auth=self.auth,
            cardId=cardId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_cardid_problems_problemid_states(
        self,
        cardId: str,
        problemId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_cardid_problems_problemid_states(
            auth=self.auth,
            cardId=cardId,
            problemId=problemId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_content_cards_bulk(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.delete_content_cards_bulk(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_cards_bulk_pages(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_content_cards_bulk_pages(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_kpi_palette(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_kpi_palette(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_kpi_cardid_comparemove_datasetid(
        self,
        cardId: str,
        datasetId: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_kpi_cardid_comparemove_datasetid(
            auth=self.auth,
            cardId=cardId,
            datasetId=datasetId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_cards_kpi_charttype_options(
        self,
        chartType: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_cards_kpi_charttype_options(
            auth=self.auth,
            chartType=chartType,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_cards_kpi_id_render(
        self,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_cards_kpi_id_render(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_minmaxdates(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_minmaxdates(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_notebook_id(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_notebook_id(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_cards_cardid_datasource_newdatasetid(
        self,
        cardId: str,
        newDatasetId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_cards_cardid_datasource_newdatasetid(
            auth=self.auth,
            cardId=cardId,
            newDatasetId=newDatasetId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_id_details(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_id_details(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_content_cards_id_link(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.delete_content_cards_id_link(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_id_link(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_id_link(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_content_cards_id_link(
        self,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_content_cards_id_link(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_datasources_id_cards(
        self,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_datasources_id_cards(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_bulk_badge_type_id(
        self,
        entity_type: str,
        entry_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.delete_bulk_badge_type_id(
            auth=self.auth,
            type=entity_type,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_bulk_badge_type_id(
        self,
        entity_type: str,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_bulk_badge_type_id(
            auth=self.auth,
            type=entity_type,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_content_cards_adminsummary(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_content_cards_adminsummary(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_cards_formulausage(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_content_cards_formulausage(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_cards_kpi(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_content_cards_kpi(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_cards_kpi_definition(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_content_cards_kpi_definition(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_cards_kpi_id(
        self,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_content_cards_kpi_id(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_drillpath_drillnumber_drillview_drillpathid(
        self,
        cardId: str,
        drillNumber: str,
        drillPathId: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.delete_drillpath_drillnumber_drillview_drillpathid(
            auth=self.auth,
            cardId=cardId,
            drillNumber=drillNumber,
            drillPathId=drillPathId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_kpis_id_history(
        self,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_kpis_id_history(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_kpis_id_remove(
        self,
        entry_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_kpis_id_remove(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_cards(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_cards(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_cards_chart(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_cards_chart(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_cards_chart_cardurn(
        self,
        cardUrn: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_cards_chart_cardurn(
            auth=self.auth,
            cardUrn=cardUrn,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_cards_chart_cardurn(
        self,
        cardUrn: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.put_cards_chart_cardurn(
            auth=self.auth,
            cardUrn=cardUrn,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_cards_chart_cardurn_drill(
        self,
        cardUrn: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_cards_chart_cardurn_drill(
            auth=self.auth,
            cardUrn=cardUrn,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_cards_chart_cardurn_drillpath(
        self,
        cardUrn: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_cards_chart_cardurn_drillpath(
            auth=self.auth,
            cardUrn=cardUrn,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_cards_embed_auth(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.post_cards_embed_auth(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_cards_cardurn(
        self,
        cardUrn: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await card_gaps_routes.get_cards_cardurn(
            auth=self.auth,
            cardUrn=cardUrn,
            context=context,
        )
        if return_raw:
            return res
        return res.response
