from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity_w_Lineage
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...routes.dataflow import core as dataflow_routes_core
from ...routes.dataflow import jupyter as dataflow_routes_jupyter
from ...routes.dataflow import (
    magic_etl_tile_documentation as dataflow_routes_magic_etl_tile_documentation,
)
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoJupyter import Jupyter as dmdj
from ..subentity.lineage import base as dmdl_base
from . import lineage
from .definition import DomoDataflow_Definition
from .history import DomoDataflow_History
from .layout_optimizer import optimize_canvas as _optimize

# Imported only to register its classes, so no name is kept here.
del lineage

logger = get_colored_logger()

__all__ = [
    "DomoDataflow",
    "MagicETL_Dataflow",
]


@dataclass
class DomoDataflow(DomoEntity_w_Lineage):
    """A Domo dataflow.

    `from_dict` returns a `MagicETL_Dataflow` when the definition is Magic ETL.
    """

    entity_type: ClassVar[str] = "DATAFLOW"

    id: str
    auth: DomoAuth = field(repr=False)

    name: str | None = None
    owner: str | None = None
    description: str | None = None
    tags: list[str] | None = None

    version_id: int | None = None
    version_number: int | None = None
    versions: list[dict[str, Any]] | None = None  # list of DomoDataflow Versions

    jupyter_workspace_config: dict | None = None

    # Managers
    Definition: DomoDataflow_Definition | None = None  # manager for dataflow definition
    History: DomoDataflow_History | None = None  # manager for dataflow history
    JupyterWorkspace: dmdj.DomoJupyterWorkspace | None = None

    @property
    def Actions(self):
        """Shorthand for self.Definition.Actions."""
        return self.Definition.Actions if self.Definition else None

    @property
    def Canvas(self):
        """Shorthand for self.Definition.Canvas."""
        return self.Definition.Canvas if self.Definition else None

    @property
    def entity_name(self) -> str:
        """Get the display name for this dataflow.

        Dataflows use the 'name' field as their display name.

        Returns:
            Dataflow name, or dataflow ID as fallback
        """
        return str(self.name) if self.name else self.id

    def __post_init__(self):
        # Create Definition manager which includes Actions and TriggerSettings
        actions_list = self.raw.get("actions") if self.raw else None
        trigger_settings = self.raw.get("triggerSettings") if self.raw else None

        self.Definition = DomoDataflow_Definition.from_parent(
            parent=self,
            actions=actions_list,
            trigger_settings=trigger_settings,
        )

        self.History = DomoDataflow_History(dataflow_id=self.id, auth=self.auth)

        self.Lineage = dmdl_base.DomoLineage.from_parent(auth=self.auth, parent=self)

    @classmethod
    def from_dict(cls, auth, obj, version_id=None, version_number=None):
        actual_cls = MagicETL_Dataflow if MagicETL_Dataflow._is_magic_etl(obj) else cls

        domo_dataflow = actual_cls(
            auth=auth,
            id=obj.get("id"),
            raw=obj,
            name=obj.get("name"),
            description=obj.get("description"),
            owner=obj.get("owner") or obj.get("responsibleUserId"),
            tags=obj.get("tags"),
            version_id=version_id,
            version_number=version_number,
        )

        return domo_dataflow  # noqa: RET504

    @property
    def display_url(self):
        return f"https://{self.auth.domo_instance}.domo.com/datacenter/dataflows/{self.id}/details"

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataflow_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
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

        res = await dataflow_routes_core.get_dataflow_by_id(
            auth=auth,
            dataflow_id=dataflow_id,
            context=context,
        )

        if return_raw:
            return res

        if not res.is_success:
            return None

        return cls.from_dict(auth=auth, obj=res.response)

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        return await cls.get_by_id(
            auth=auth,
            dataflow_id=entity_id,
            return_raw=False,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

    async def get_jupyter_config(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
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

        res = await dataflow_routes_jupyter.search_dataflows_to_jupyter_workspaces(
            auth=self.auth,
            dataflow_id=self.id,
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return res

        self.jupyter_workspace = await dmdj.DomoJupyterWorkspace.get_by_id(
            auth=self.auth, workspace_id=res.response["workspaceId"]
        )

        self.jupyter_workspace_config = res.response
        if self.jupyter_workspace and self.jupyter_workspace_config:
            self.jupyter_workspace_config["workspace_name"] = (
                self.jupyter_workspace.name
            )

        return self.jupyter_workspace

    async def execute(
        self,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
    ):
        context = RouteContext.build_context(
            context=context,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
        )

        return await dataflow_routes_core.execute_dataflow(
            auth=self.auth,
            dataflow_id=self.id,
            context=context,
        )

    @classmethod
    async def get_by_version_id(
        cls,
        auth: DomoAuth,
        dataflow_id: str,
        version_id: int,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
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

        res = await dataflow_routes_core.get_dataflow_by_id_and_version(
            auth=auth,
            dataflow_id=dataflow_id,
            version_id=version_id,
            context=context,
        )

        if return_raw:
            return res

        domo_dataflow = cls.from_dict(
            auth=auth,
            obj=res.response["dataFlow"],
            version_id=res.response["id"],
            version_number=res.response["versionNumber"],
        )

        return domo_dataflow  # noqa: RET504

    async def optimize_canvas(
        self,
        save: bool = True,
        add_sections: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Fetch definition, optimize canvas layout, and optionally save.

        Convenience method that ensures the definition is loaded, runs
        the layout optimizer, and optionally saves the result back to
        the Domo API.

        Args:
            save: Whether to save after optimizing (default True).
            add_sections: Whether to create auto-sections (default True).
            debug_api: Enable debug logging for API calls.
            session: Optional httpx client session.
            context: Optional RouteContext for the request.
            **context_kwargs: Additional context parameters.

        Returns:
            The modified CanvasElements instance.

        Example::

            canvas = await dataflow.optimize_canvas(save=True, add_sections=True)
        """
        if self.Definition is None:
            raise RuntimeError("Cannot optimize canvas: Definition not initialized")

        # Ensure definition is loaded
        await self.Definition.get(
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

        # Run optimizer
        canvas = _optimize(self.Definition, add_sections=add_sections)

        # Optionally save
        if save:
            await self.Definition.save(
                debug_api=debug_api,
                session=session,
                version_note="Optimized canvas layout",
                context=context,
                **context_kwargs,
            )

        return canvas

    async def get_versions(
        self,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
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

        res = await dataflow_routes_core.get_dataflow_versions(
            auth=self.auth,
            dataflow_id=self.id,
            context=context,
        )

        if return_raw:
            return res

        version_ids = [df_obj["id"] for df_obj in res.response]

        self.versions = await dmce.gather_with_concurrency(
            *[
                DomoDataflow.get_by_version_id(
                    dataflow_id=self.id,
                    version_id=version_id,
                    auth=self.auth,
                    session=session,
                    debug_api=debug_api,
                    debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                    context=context,
                )
                for version_id in version_ids
            ],
            n=10,
        )

        return self.versions


@dataclass
class MagicETL_Dataflow(DomoDataflow):
    """DomoDataflow subclass for Magic ETL (databaseType == "MAGIC") dataflows.

    Adds Magic ETL-specific functionality, most notably `instructions` which
    fetches the full tile/function reference from the Domo expression-docs API.
    """

    @staticmethod
    def _is_magic_etl(obj: dict) -> bool:
        """Return True when the raw dataflow API response represents a Magic ETL dataflow.

        The discriminator is the ``databaseType`` field returned by
        ``GET /api/dataprocessing/v1/dataflows/{id}``.  Magic ETL dataflows
        carry a value of ``"MAGIC"`` (case-insensitive).
        """
        return obj.get("databaseType", "").upper() == "MAGIC"

    async def instructions(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        pin_version: str | None = None,  # 'v2', 'v1', or None for auto
        **context_kwargs,
    ):
        """Retrieve the Magic ETL tile/function reference for this instance's Domo instance.

        Calls v2 endpoint by default, falls back to v1 if unavailable (non-auth errors).
        Logs a warning if fallback is used. Raises if both fail.

        Args:
            return_raw: Return the raw ``ResponseGetData`` object instead of the
                parsed response body.
            debug_api: Enable API debugging output.
            debug_num_stacks_to_drop: Stack frames to drop in debug logging.
            session: Optional ``httpx.AsyncClient`` to reuse.
            context: ``RouteContext`` for request configuration.
            pin_version: 'v2', 'v1', or None for auto-fallback.
            **context_kwargs: Additional context parameters.

        Returns:
            Parsed tile documentation (list / dict) when ``return_raw=False``,
            or the ``ResponseGetData`` object when ``return_raw=True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        # Allow pinning version for explicit calls
        if pin_version == "v1":
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation_v1(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response
        if pin_version == "v2":
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response

        # Default: try v2, fallback to v1 if non-auth error
        try:
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response
        except DomoError as e:
            # Only fallback if not auth error
            if e.status in {401, 403}:
                raise
            await logger.warning(
                f"Falling back to v1 expression-docs endpoint due to: {e}"
            )
            try:
                res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation_v1(
                    auth=self.auth,
                    context=context,
                )
                if return_raw:
                    return res
                return res.response
            except DomoError as e2:
                raise RuntimeError(  # noqa: B904
                    f"Both v2 and v1 expression-docs endpoints failed: v2 error: {e}, v1 error: {e2}"
                )
