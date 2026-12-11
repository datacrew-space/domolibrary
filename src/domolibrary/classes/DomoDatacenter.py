__all__ = ["DomoDatacenter"]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ..auth.base import DomoAuth
from ..base.base import DomoBase
from ..base.exceptions import DomoError
from ..client.context import RouteContext
from ..routes import card as card_routes
from ..routes.datacenter import core as datacenter_routes_core
from ..routes.datacenter.core import generate_search_datacenter_filter
from ..utils import chunk_execution as dmce
from ..utils.logging.colored_logger import get_colored_logger
from .DomoAccount import core as dmac_core
from .DomoCard import core as dmc_core
from .DomoCodeEngine import CodeEngine as dmceg
from .DomoDataset import core as dmds_core

logger = get_colored_logger()


@dataclass
class DomoDatacenter(DomoBase):
    "class for quering entities in the datacenter"

    auth: DomoAuth = field(repr=False)

    async def search_datacenter(
        self,
        maximum: int | None = None,  # maximum number of results to return
        body: (
            dict | None
        ) = None,  # either pass a body or generate a body in the function using search_text, entity_type, and additional_filters parameters
        search_text: str | None = None,
        # can accept one value or a list of values
        entity_type: str | list = "dataset",
        additional_filters_ls: list | None = None,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
    ) -> list[Any]:
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
        )

        res = await datacenter_routes_core.search_datacenter(
            auth=self.auth,
            maximum=maximum,
            body=body,
            search_text=search_text,
            entity_type=entity_type,
            additional_filters_ls=additional_filters_ls,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def search_datasets(
        self,
        maximum: int | None = None,  # maximum number of results to return
        search_text: str | None = None,
        # can accept one value or a list of values
        additional_filters_ls: list | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        context = RouteContext.build_context(
            context=context,
            **context_kwargs,
        )

        json_list = await self.search_datacenter(
            maximum=maximum,
            search_text=search_text,
            entity_type=datacenter_routes_core.Datacenter_Enum.DATASET.value,
            additional_filters_ls=additional_filters_ls,
            return_raw=return_raw,
            context=context,
        )

        if return_raw or len(json_list) == 0:
            return json_list

        # return await dmce.gather_with_concurrency(
        #     n=60,
        #     *[
        #         dmds.DomoDataset.get_by_id(
        #             dataset_id=obj.get("databaseId"),
        #             auth=self.auth,
        #             debug_api=debug_api,
        #             session=session,
        #         )
        #         for obj in json_list
        #     ],
        # )

        return [
            dmds_core.DomoDataset.from_dict(
                obj=obj,
                auth=self.auth,
                # debug_api=debug_api,
                # session=session,
            )
            for obj in json_list
        ]

    async def get_accounts(
        self,
        maximum: int | None = None,  # maximum number of results to return
        # can accept one value or a list of values
        search_text: (
            str | None
        ) = None,  # will search for "search_text" in account.name (do not pass wildcards
        additional_filters_ls: list | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """search Domo Datacenter account api.
        Note: at the time of this writing 7/18/2023, the datacenter api does not support searching accounts by name
        """

        context = RouteContext.build_context(
            context=context,
            **context_kwargs,
        )

        additional_filters_ls = additional_filters_ls or []

        if search_text:
            # if search_text is provided, we will add a filter to the additional_filters_ls
            # this will not work with the datacenter api, but it is here for consistency with other search functions
            additional_filters_ls.append(
                generate_search_datacenter_filter(
                    "displayName",
                    search_text,
                )
            )

        json_list = await self.search_datacenter(
            maximum=maximum,
            entity_type=datacenter_routes_core.Datacenter_Enum.ACCOUNT.value,
            additional_filters_ls=additional_filters_ls,
            return_raw=return_raw,
            context=context,
        )

        if return_raw or len(json_list) == 0:
            return json_list

        if search_text:
            json_list = [
                obj
                for obj in json_list
                if search_text.lower() in obj.get("displayName", "").lower()
            ]

        domo_account_ls = [
            dmac_core.DomoAccount.from_dict(obj, auth=self.auth) for obj in json_list
        ]

        return domo_account_ls  # noqa: RET504

    async def search_cards(
        self,
        maximum: int | None = None,  # maximum number of results to return
        search_text: str | None = None,
        # can accept one value or a list of values
        additional_filters_ls: list | None = None,
        return_raw: bool = False,
        is_suppress_errors: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        context = RouteContext.build_context(
            context=context,
            **context_kwargs,
        )

        json_list = await self.search_datacenter(
            maximum=maximum,
            search_text=search_text,
            entity_type=datacenter_routes_core.Datacenter_Enum.CARD.value,
            additional_filters_ls=additional_filters_ls,
            return_raw=return_raw,
            context=context,
        )

        if return_raw or len(json_list) == 0:
            return json_list

        return await dmce.gather_with_concurrency(
            n=60,
            *[  # noqa: B026
                dmc_core.DomoCard.get_by_id(
                    card_id=obj.get("databaseId"),
                    auth=self.auth,
                    is_suppress_errors=is_suppress_errors,
                    context=context,
                )
                for obj in json_list
            ],
        )

    async def get_cards_admin_summary(
        self,
        auth: type[DomoAuth] = DomoAuth,
        page_ids: list[str] | None = None,
        card_search_text: str | None = None,
        page_search_text: str | None = None,
        maximum: int | None = None,  # maximum number of results to return
        # can accept one value or a list of values
        return_raw: bool = False,
        debug_api: bool = False,
        debug_loop: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """search Domo Datacenter card api.

        Note:
            `page_search_text` is filtered client-side, not by Domo's API -- see
            `card_routes.search_cards_admin_summary` for why.
        """

        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        search_body = card_routes.generate_body_search_cards_admin_summary(
            page_ids=page_ids,
            card_search_text=card_search_text,
        )

        res = await card_routes.search_cards_admin_summary(
            auth=self.auth,
            body=search_body,
            maximum=maximum,
            page_search_text=page_search_text,
            debug_loop=debug_loop,
            wait_sleep=5,
            context=context,
        )

        if return_raw or len(res.response) == 0:
            return res

        domo_account_ls = await dmce.gather_with_concurrency(
            n=60,
            *[dmc_core.DomoCard.from_dict(obj, auth=self.auth) for obj in res.response],  # noqa: B026
        )

        return domo_account_ls  # noqa: RET504

    async def search_codeengine(
        self,
        maximum: int | None = None,  # maximum number of results to return
        search_text: str | None = None,
        # can accept one value or a list of values
        additional_filters_ls: list | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        context = RouteContext.build_context(
            context=context,
            **context_kwargs,
        )

        res = await self.search_datacenter(
            maximum=maximum,
            search_text=search_text,
            entity_type=datacenter_routes_core.Datacenter_Enum.PACKAGE.value,
            additional_filters_ls=additional_filters_ls,
            return_raw=return_raw,
            context=context,
        )

        if return_raw or len(res) == 0:
            return res

        async def _get_current_version(auth, package_id, context):
            try:
                return await dmceg.DomoCodeEngine_Package.get_current_version_by_id(
                    auth=auth,
                    package_id=package_id,
                    context=context,
                )

            except DomoError as e:
                await logger.exception(
                    f"unable to get current version for package {package_id}: {e}"
                )
                return False

        package_ls = await dmce.gather_with_concurrency(
            *[
                _get_current_version(
                    auth=self.auth,
                    package_id=obj["uuid"],
                    context=context,
                )
                for obj in res
                if obj.get("uuid")
            ],
            n=10,
        )

        return [package for package in package_ls if package]
