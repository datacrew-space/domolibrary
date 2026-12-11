__all__ = ["DomoConnector", "DomoConnectors"]

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.base import DomoBase
from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes.datacenter import core as datacenter_routes_core
from ...utils import convert as cd


@dataclass
class DomoConnector(DomoBase):
    id: str
    raw: dict = field(repr=False)
    label: str
    title: str
    sub_title: str
    description: str
    create_date: dt.datetime
    last_modified: dt.datetime
    publisher_name: str
    writeback_enabled: bool
    tags: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)

    def to_dict(
        self,
        override_fn=None,
        return_snake_case: bool = False,
        *,
        include_raw: bool = False,
    ) -> dict:
        result = super().to_dict(
            override_fn=override_fn, return_snake_case=return_snake_case
        )

        if include_raw:
            key = "raw" if return_snake_case else "Raw"
            result[key] = self.raw

        return result

    @classmethod
    def from_dict(cls, obj: dict[str, Any]):
        return cls(
            id=obj.get("databaseId"),
            label=obj.get("label"),
            title=obj.get("title"),
            sub_title=obj.get("subTitle"),
            description=obj.get("description"),
            create_date=cd.convert_epoch_millisecond_to_datetime(obj.get("createDate")),
            last_modified=cd.convert_epoch_millisecond_to_datetime(
                obj.get("lastModified")
            ),
            publisher_name=obj.get("publisherName"),
            writeback_enabled=obj.get("writebackEnabled"),
            tags=obj.get("tags", []),
            capabilities=obj.get("capabilities", []),
            raw=obj,
        )


@dataclass
class DomoConnectors(DomoManager):
    auth: DomoAuth = field(repr=False)

    domo_connectors: list[DomoConnector] = field(default=None)

    async def get(
        self,
        search_text=None,
        additional_filters_ls=None,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await datacenter_routes_core.get_connectors(
            auth=self.auth,
            search_text=search_text,
            additional_filters_ls=additional_filters_ls,
            context=context,
        )

        if return_raw:
            return res

        if len(res.response) == 0:
            self.domo_connectors = []

        self.domo_connectors = [DomoConnector.from_dict(obj) for obj in res.response]
        return self.domo_connectors
