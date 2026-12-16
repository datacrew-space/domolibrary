__all__ = ["DomoAppStudio", "DomoAppStudios"]


from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity_w_Lineage
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...client.trace_scope import within_trace
from ...routes import appstudio as appstudio_routes
from ...utils import (
    DictDot as util_dd,
)
from ...utils import (
    chunk_execution as dmce,
)
from .. import DomoUser as dmdu
from ..DomoGroup import core as dmg
from ..subentity.lineage.base import DomoLineage
from ..subentity.lineage.federation_context import FederationContext
from . import lineage
from .definition import DomoAppStudio_DefinitionManager, DomoAppStudio_ViewsManager
from .style_presets import get_preset_by_name
from .styling_optimizer import optimize_app

# Imported only to register its classes, so no name is kept here.
del lineage


class DomoAppStudio_GetError(ClassError):
    """The API refused a request for AppStudio data."""


@dataclass
class DomoAppStudio(DomoEntity_w_Lineage):
    entity_type: ClassVar[str] = "DATA_APP"

    id: int
    auth: DomoAuth = field(repr=False)

    title: str = None
    is_locked: bool = None

    owners: list = field(default_factory=list)

    custom_attributes: dict = field(default_factory=dict)

    Lineage: DomoLineage = None
    Definition: DomoAppStudio_DefinitionManager | None = field(repr=False, default=None)
    Views: DomoAppStudio_ViewsManager | None = field(repr=False, default=None)

    def __post_init__(self):
        super().__post_init__()
        self.enable_federation_support()
        self.Definition = DomoAppStudio_DefinitionManager.from_parent(parent=self)
        self.Views = DomoAppStudio_ViewsManager.from_parent(parent=self)

    @classmethod
    async def _from_content_stacks_v3(cls, page_obj, auth: DomoAuth = None):
        dd = page_obj
        if isinstance(page_obj, dict):
            dd = util_dd.DictDot(page_obj)

        aps = cls(
            id=int(dd.dataAppId),
            title=dd.title or dd.Title,
            is_locked=dd.locked,
            auth=auth,
            raw=page_obj,
        )

        if dd.owners and len(dd.owners) > 0:
            aps.owners = await aps._get_domo_owners_from_dd(dd.owners)

        return aps

    @classmethod
    @within_trace
    async def get_by_id(
        cls,
        appstudio_id: str,
        auth: DomoAuth,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        debug_num_stacks_to_drop: int = 2,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        # Auto-enable publish checking when parent auth is provided (either directly or via retrieval fn)
        # unless explicitly disabled
        if (parent_auth_retrieval_fn or parent_auth) and check_if_published is None:
            check_if_published = True

        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appstudio_routes.get_appstudio_by_id(
            auth=auth,
            appstudio_id=appstudio_id,
            context=context,
        )

        if return_raw:
            return res

        is_published = False
        subscription = None
        if check_if_published and (parent_auth_retrieval_fn or parent_auth):
            # Create a retrieval function from parent_auth if only parent_auth was provided
            def parent_auth_for(_domain, **_kwargs):
                return parent_auth

            effective_retrieval_fn = parent_auth_retrieval_fn
            if not effective_retrieval_fn and parent_auth:
                effective_retrieval_fn = parent_auth_for

            probe = FederationContext.from_entity_id(
                auth=auth,
                entity_id=str(appstudio_id),
                entity_type="DATA_APP",
            )
            is_published = await probe.check_if_published(
                retrieve_parent_auth_fn=effective_retrieval_fn,
                entity_type="DATA_APP",
                entity_name=res.response.get("title"),
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
            )
            if is_published:
                subscription = probe.subscription

        app = await cls._from_content_stacks_v3(
            page_obj=res.response,
            auth=auth,
        )

        if is_published and subscription:
            helper = app.enable_federation_support()
            helper.hydrate_from_existing(
                subscription=subscription,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                content_type="DATA_APP",
                entity_id=str(appstudio_id),
            )

        # Auto-trace lineage if parent_auth_retrieval_fn is provided
        if parent_auth_retrieval_fn and app.Lineage:
            await app.Lineage.get(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                session=session,
                debug_api=debug_api,
                context=context,
            )

        return app

    @classmethod
    async def get_entity_by_id(cls, entity_id: str, auth: DomoAuth, **kwargs):
        return await cls.get_by_id(auth=auth, appstudio_id=entity_id, **kwargs)

    @property
    def has_publish_evidence(self) -> bool:
        return bool(self.is_locked)

    @property
    def display_url(self):
        return f"https://{self.auth.domo_instance}.domo.com/app-studio/{self.id}"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]):
        """Create a DomoAppStudio instance from a dictionary representation."""
        return cls._from_content_stacks_v3(page_obj=obj, auth=auth)

    async def _get_domo_owners_from_dd(
        self,
        owners: util_dd.DictDot,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        debug_num_stacks_to_drop: int = 3,
    ):
        if not owners or len(owners) == 0:
            return []

        domo_groups = []
        domo_users = []

        owner_group_ls = [
            owner.id for owner in owners if owner.type == "GROUP" and owner.id
        ]

        if len(owner_group_ls) > 0:
            domo_groups = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dmg.DomoGroup.get_by_id(
                        group_id=group_id,
                        auth=self.auth,
                        debug_api=debug_api,
                        session=session,
                        debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                    )
                    for group_id in owner_group_ls
                ],
            )

        owner_user_ls = [
            owner.id for owner in owners if owner.type == "USER" and owner.id
        ]

        if len(owner_user_ls) > 0:
            domo_users_manager = dmdu.DomoUsers(auth=self.auth)
            domo_users = await domo_users_manager.search_by_id(
                user_ids=owner_user_ls,
                only_allow_one=False,
                suppress_no_results_error=True,
            )

        owner_ce = (domo_groups or []) + (domo_users or [])

        res = []
        for owner in owner_ce:
            if isinstance(owner, list):
                [res.append(member) for member in owner]
            else:
                res.append(owner)

        return res

    @classmethod
    async def _from_adminsummary(
        cls,
        appstudio_obj,
        auth: DomoAuth,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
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

        session = context.session
        debug_api = context.debug_api
        dd = appstudio_obj

        if isinstance(appstudio_obj, dict):
            dd = util_dd.DictDot(appstudio_obj)

        aps = cls(
            id=int(dd.id or dd.dataAppId),
            title=dd.title or dd.Title,
            is_locked=dd.locked,
            auth=auth,
            raw=appstudio_obj,
        )

        if dd.owners and len(dd.owners) > 0:
            aps.owners = await aps._get_domo_owners_from_dd(
                dd.owners,
                debug_api=debug_api,
                session=session,
            )

        return aps

    async def get_accesslist(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await appstudio_routes.get_appstudio_access(
            auth=self.auth,
            appstudio_id=self.id,
            context=context,
        )

        if return_raw:
            return res

        if not res.is_success:
            raise DomoAppStudio_GetError(
                cls_instance=self, message="error getting access list"
            )

        s = {
            # "explicit_shared_user_count": res.response.get("explicitSharedUserCount"),
            "total_user_count": res.response.get("totalUserCount"),
        }

        user_ls = res.response.get("users", None)
        domo_users = []
        if user_ls and isinstance(user_ls, list) and len(user_ls) > 0:
            domo_users_manager = dmdu.DomoUsers(auth=self.auth)
            domo_users = await domo_users_manager.search_by_id(
                user_ids=[user.get("id") for user in user_ls],
                only_allow_one=False,
                suppress_no_results_error=True,
            )

        group_ls = res.response.get("groups", None)
        domo_groups = []
        if group_ls and isinstance(group_ls, list) and len(group_ls) > 0:
            domo_groups = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dmg.DomoGroup.get_by_id(group_id=group.get("id"), auth=self.auth)
                    for group in group_ls
                ],
            )

        return {
            **s,
            "domo_users": domo_users,
            "domo_groups": domo_groups,
        }

    async def share(
        self,
        domo_users: list | None = None,  # DomoUsers to share page with,
        domo_groups: list | None = None,  # DomoGroups to share page with
        message: str | None = None,  # message for automated email
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(context=context, **context_kwargs)

        if domo_groups:
            domo_groups = (
                domo_groups if isinstance(domo_groups, list) else [domo_groups]
            )
        if domo_users:
            domo_users = domo_users if isinstance(domo_users, list) else [domo_users]

        res = await appstudio_routes.share(
            auth=self.auth,
            appstudio_ids=[self.id],
            group_ids=[group.id for group in domo_groups] if domo_groups else None,
            user_ids=[user.id for user in domo_users] if domo_users else None,
            message=message,
            context=context,
        )

        return res  # noqa: RET504

    async def optimize_style(
        self,
        preset_name: str = "minimal_light",
        save: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Apply a style preset to the entire app (definition + all views).

        Convenience method that delegates to the styling optimizer module.

        Args:
            preset_name: Name of the preset to apply (case-insensitive).
                Available presets: MINIMAL_LIGHT, MINIMAL_DARK, EXECUTIVE, DENSE.
            save: If True, saves all changes to the API.
            context: Optional RouteContext for request configuration.
            **context_kwargs: Additional context parameters.

        Returns:
            The updated AppStudioDefinition.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)
        preset = get_preset_by_name(preset_name)

        return await optimize_app(
            app=self,
            preset=preset,
            save=save,
            context=context,
        )

    @classmethod
    async def add_appstudio_owner(
        cls,
        auth: DomoAuth,
        appstudio_id_ls: list[int],  # AppStudio IDs to be updated by owner,
        group_id_ls: list[int],  # DomoGroup IDs to share page with
        user_id_ls: list[int],  # DomoUser IDs to share page with
        note: str | None = None,  # message for automated email
        send_email: bool = False,  # send or not email to the new owners
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await appstudio_routes.add_page_owner(
            auth=auth,
            appstudio_id_ls=appstudio_id_ls,
            group_id_ls=group_id_ls,
            user_id_ls=user_id_ls,
            note=note,
            send_email=send_email,
            context=context,
        )

        return res  # noqa: RET504


@dataclass
class DomoAppStudios:
    @classmethod
    async def get_appstudios(
        cls,
        auth=DomoAuth,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_loop: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """use admin_summary to retrieve all appstudios in an instance -- regardless of user access
        NOTE: some appstudios APIs will not return results if appstudio access isn't explicitly shared
        """
        is_close_session = not session

        session = session or httpx.AsyncClient()

        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            parent_class=cls.__name__,
            **context_kwargs,
        )

        try:
            res = await appstudio_routes.get_appstudios_adminsummary(
                auth=auth, debug_loop=debug_loop, context=context
            )

            if return_raw:
                return res

            if not res.is_success:
                raise DomoAppStudio_GetError(
                    cls=cls, message="unable to retrieve appstudios"
                )

            return await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    DomoAppStudio._from_adminsummary(
                        page_obj, auth=auth, context=context
                    )
                    for page_obj in res.response
                ],
            )

        finally:
            if is_close_session:
                await session.aclose()
