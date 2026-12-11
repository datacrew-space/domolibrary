from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from ..auth.base import DomoAuth
from ..client.context import RouteContext
from ..routes import dataflow_gaps as dataflow_gaps_routes
from ..routes.dataflow import tags as dataflow_routes_tags


@dataclass
class DomoDataflowGaps:
    """Route shims for dataflow endpoints not yet covered by the entity classes.

    Not a Manager: it has no get() and returns no entity collection.
    """

    auth: DomoAuth = field(repr=False)

    async def put_dataflow_tags_by_id_via_core(
        self,
        dataflow_id: int,
        tag_ls: list[str],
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
        res = await dataflow_routes_tags.put_dataflow_tags_by_id(
            auth=self.auth,
            dataflow_id=dataflow_id,
            tag_ls=tag_ls,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataprocessing_dataflows_bulk_delete(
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
        res = await dataflow_gaps_routes.put_dataprocessing_dataflows_bulk_delete(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_dataprocessing_dataflows_bulk_execute(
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
        res = await dataflow_gaps_routes.post_dataprocessing_dataflows_bulk_execute(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataprocessing_dataflows_bulk_patch(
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
        res = await dataflow_gaps_routes.put_dataprocessing_dataflows_bulk_patch(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataprocessing_dataflows_bulk_tag(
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
        res = await dataflow_gaps_routes.put_dataprocessing_dataflows_bulk_tag(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataflows_bulk_tag_delete(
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
        res = await dataflow_gaps_routes.put_dataflows_bulk_tag_delete(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_dataprocessing_dataflows_previews_run(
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
        res = await dataflow_gaps_routes.post_dataprocessing_dataflows_previews_run(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_dataprocessing_dataflows_timezones(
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
        res = await dataflow_gaps_routes.get_dataprocessing_dataflows_timezones(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataprocessing_dataflows_id_patch(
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
        res = await dataflow_gaps_routes.put_dataprocessing_dataflows_id_patch(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_dataprocessing_dataflows_id_subscription(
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
        res = await dataflow_gaps_routes.get_dataprocessing_dataflows_id_subscription(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_dataprocessing_dataflows_id_tags(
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
        res = await dataflow_gaps_routes.delete_dataprocessing_dataflows_id_tags(
            auth=self.auth,
            id=entry_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_dataprocessing_dataflows_id_tags(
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
        res = await dataflow_gaps_routes.post_dataprocessing_dataflows_id_tags(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_dataprocessing_dataflows_id_tags(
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
        res = await dataflow_gaps_routes.put_dataprocessing_dataflows_id_tags(
            auth=self.auth,
            id=entry_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_dataflows_id_tags_tag(
        self,
        entry_id: str,
        tag: str,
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
        res = await dataflow_gaps_routes.delete_dataflows_id_tags_tag(
            auth=self.auth,
            id=entry_id,
            tag=tag,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_automl_job_modelid_explain(
        self,
        modelId: str,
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
        res = await dataflow_gaps_routes.get_automl_job_modelid_explain(
            auth=self.auth,
            modelId=modelId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_automl_job_modelid_schema(
        self,
        modelId: str,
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
        res = await dataflow_gaps_routes.get_automl_job_modelid_schema(
            auth=self.auth,
            modelId=modelId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_ml_datasetid_automl_job(
        self,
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
        res = await dataflow_gaps_routes.get_ml_datasetid_automl_job(
            auth=self.auth,
            datasetId=datasetId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_datasetid_automl_job_modelid(
        self,
        datasetId: str,
        modelId: str,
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
        res = await dataflow_gaps_routes.get_datasetid_automl_job_modelid(
            auth=self.auth,
            datasetId=datasetId,
            modelId=modelId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_dataprocessing_dataflows_filters_dataflowtype(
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
        res = await dataflow_gaps_routes.get_dataprocessing_dataflows_filters_dataflowtype(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_search_saved(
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
        res = await dataflow_gaps_routes.get_search_saved(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response
