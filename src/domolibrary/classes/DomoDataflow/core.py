from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity_w_Lineage
from ...client.context import RouteContext
from ...routes.dataflow import core as dataflow_routes_core
from ...routes.dataflow import jupyter as dataflow_routes_jupyter
from ...utils import chunk_execution as dmce
from ..DomoJupyter import Jupyter as dmdj
from ..subentity.lineage import base as dmdl_base
from .definition import DomoDataflow_Definition
from .history import DomoDataflow_History
from .layout_optimizer import optimize_canvas as _optimize

__all__ = [
    "DomoDataflow",
]


@dataclass
class DomoDataflow(DomoEntity_w_Lineage):
    """A Domo dataflow.

    `from_dict` returns a `MagicETL_Dataflow` when the definition is Magic ETL.
    """

    entity_type: ClassVar[str] = "DATAFLOW"

    # databaseType (upper-cased) -> subclass built by `from_dict`. Subclasses register
    # themselves with `class X(DomoDataflow, database_type="MAGIC")`.
    _database_type_classes: ClassVar[dict[str, type[DomoDataflow]]] = {}

    def __init_subclass__(cls, database_type: str | None = None, **kwargs):
        """Register subclasses that handle one `databaseType` of dataflow."""
        super().__init_subclass__(**kwargs)
        if database_type:
            DomoDataflow._database_type_classes[database_type.upper()] = cls

    @classmethod
    def _subclass_for(cls, obj: dict) -> type[DomoDataflow]:
        """Return the class registered for the raw dataflow's `databaseType`, else `cls`."""
        database_type = (obj.get("databaseType") or "").upper()
        return DomoDataflow._database_type_classes.get(database_type, cls)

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
        actual_cls = cls._subclass_for(obj)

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
