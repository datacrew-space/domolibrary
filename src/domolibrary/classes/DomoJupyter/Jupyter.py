from __future__ import annotations

from ...base import exceptions as dmde

__all__ = [
    "DJW_InvalidClass",
    "DJW_Search_Error",
    "DomoJupyterWorkspace",
    "DomoJupyterWorkspaces",
]

import asyncio
import datetime as dt
import json as _json
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...auth.full import DomoFullAuth
from ...auth.jupyter import DomoJupyterAuth, DomoJupyterFullAuth, DomoJupyterTokenAuth
from ...auth.token import DomoTokenAuth
from ...base.entities import DomoEntity, DomoManager
from ...base.exceptions import DomoError
from ...client import response as rgd
from ...client.context import RouteContext
from ...routes.account.exceptions import AccountNoMatchError
from ...routes.dataset import exceptions as dataset_route_exceptions
from ...routes.jupyter import config as jupyter_routes_config
from ...routes.jupyter import content as jupyter_routes_content
from ...routes.jupyter import core as jupyter_routes_core
from ...routes.jupyter.exceptions import JupyterWorkspace_Error
from ...utils import (
    chunk_execution as dmce,
)
from ...utils import (
    files as defi,
)
from ...utils.logging.colored_logger import get_colored_logger
from .. import DomoUser as dmdu
from ..DomoAccount import core as domo_account_classes_core
from ..DomoAccount.account_default import DomoAccount_Default
from ..DomoDataset import core as dmds_core
from .Account import DomoJupyter_Account
from .Content import DomoJupyter_Content, JupyterNotebook
from .DataSource import DomoJupyter_DataSource

logger = get_colored_logger()


def _prepare_folder(dest: str, replace_folder: bool) -> None:
    # Trailing sep so upsert_folder replaces ``dest`` itself, not its parent (see utils/files upsert_folder).
    defi.upsert_folder(
        f"{os.path.normpath(dest)}{os.sep}", replace_folder=replace_folder
    )


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _collect_local_files(
    target_folder: str,
    prefix_norm: str,
    ignore_folders: list[str],
    included_filetypes: list[str],
    exclude_hidden: bool,
) -> tuple[list[tuple[str, str]], set[str]]:
    """The (remote path, local path) of each file to upload, and the remote folders."""
    file_entries: list[tuple[str, str]] = []
    dirs_set: set[str] = set()
    src = os.path.abspath(target_folder)
    for root, dirs, files in os.walk(src):
        if exclude_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel_root = os.path.relpath(root, src)
        if rel_root == ".":
            rel_root = ""
        for name in files:
            if exclude_hidden and name.startswith("."):
                continue
            if ignore_folders and any(
                ig in os.path.normpath(os.path.join(rel_root, name)).split(os.sep)
                for ig in ignore_folders
            ):
                continue
            if included_filetypes and not any(
                name.endswith(ext) for ext in included_filetypes
            ):
                continue
            rel_path = os.path.join(rel_root, name)
            rel_posix = rel_path.replace(os.sep, "/")
            remote_path = _join_remote_path(prefix_norm, rel_posix)
            file_entries.append((remote_path, os.path.join(root, name)))
            parts = remote_path.split("/")[:-1]
            for i in range(len(parts)):
                dirs_set.add("/".join(parts[: i + 1]))
    return file_entries, dirs_set


def _normalize_remote_folder(remote_folder: str) -> str:
    return (remote_folder or "").strip().replace("\\", "/").strip("/")


def _jupyter_item_remote_path(content: DomoJupyter_Content) -> str:
    folder = (content.folder or "").strip().strip("/")
    if folder:
        return f"{folder}/{content.name}".replace("//", "/")
    return content.name


def _disk_relative_under_remote(full_remote: str, remote_prefix: str) -> str:
    full = (full_remote or "").strip().replace("\\", "/").strip("/")
    prefix_norm = _normalize_remote_folder(remote_prefix)
    if not prefix_norm:
        return full
    prefix = prefix_norm + "/"
    if full == prefix_norm:
        return ""
    if full.startswith(prefix):
        return full[len(prefix) :].strip("/")
    return full


def _join_remote_path(remote_folder: str, relative_path: str) -> str:
    r = _normalize_remote_folder(remote_folder)
    rel = (relative_path or "").strip().replace("\\", "/").strip("/")
    if not r:
        return rel
    if not rel:
        return r
    return f"{r}/{rel}".replace("//", "/")


class DJW_Search_Error(dmde.ClassError):
    def __init__(
        self,
        cls=None,
        cls_instance=None,
        search_name=None,
        message=None,
        domo_instance=None,
    ):
        super().__init__(
            cls=cls,
            cls_instance=cls_instance,
            message=message or f"unable to find {search_name}",
            entity_id=domo_instance
            or (cls_instance and cls_instance.auth.domo_instance),
        )


class DJW_InvalidClass(dmde.ClassError):
    def __init__(self, cls_instance, message):
        super().__init__(cls_instance=cls_instance, message=message)


@dataclass(eq=False)
class DomoJupyterWorkspace(DomoEntity):
    entity_type: ClassVar[str] = "JUPYTER_WORKSPACE"
    has_lineage: ClassVar[bool] = False

    auth: DomoJupyterAuth = field(repr=False)
    id: str

    name: str
    description: str

    created_dt: dt.datetime
    updated_dt: dt.datetime

    owner: dict
    cpu: str
    memory: int

    # Not returned as a discrete field by the workspace API — resolved from
    # cpu/memory (and, when available, the workspace's own ``instanceTypes``
    # echo) via ``resolve_compute_tier``. See issue #1497 investigation notes.
    compute_tier: str | None = None
    # Parsed from the workspace's ``jupyterKernel`` code (e.g. "PYTHON_3_12")
    # via ``resolve_python_version``. ``None`` for non-Python kernels (e.g. R).
    python_version: str | None = None

    last_run_dt: dt.datetime = None
    instances: list[dict] = None

    input_configuration: list[DomoJupyter_DataSource] = field(default_factory=list)
    output_configuration: list[DomoJupyter_DataSource] = field(default_factory=list)
    account_configuration: list[DomoJupyter_Account] = field(default_factory=list)
    content: list[DomoJupyter_Content] = field(default_factory=list)

    fileshare_configuration: list[dict] = None

    service_location: str = None
    service_prefix: str = None
    raw: dict

    def __post_init__(self):
        self._update_auth_params()

        self.account_configuration.sort()
        self.output_configuration.sort()
        self.input_configuration.sort()

    def __eq__(self, other) -> bool:
        """Check equality based on workspace ID.

        Args:
            other: Object to compare with

        Returns:
            bool: True if both are DomoJupyterWorkspace instances with the same ID
        """
        if not isinstance(other, DomoJupyterWorkspace):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        """Hash by workspace ID, matching ``__eq__``."""
        return hash(self.id)

    def _update_auth_params(self):
        """extracts service location and prefix from "instance" object"""

        if self.instances:
            res = jupyter_routes_core.parse_instance_service_location_and_prefix(
                self.instances[0], self.auth.domo_instance
            )
            self.service_location = res["service_location"]
            self.service_prefix = res["service_prefix"]

    @property
    def display_url(self):
        return f"https://{self.auth.domo_instance}.domo.com/ai-services/jupyter"

    def update_auth_to_jupyter_auth(self, jupyter_token: str):
        """
        interacting with jupyter notebook content requires an additional authentication against the jupyter server (jupyter_token)
        currently we must manually scrape the token from the browser
        """

        self._update_auth_params()

        if isinstance(self.auth, DomoJupyterAuth):
            pass

        elif isinstance(self.auth, DomoFullAuth):
            self.auth = DomoJupyterFullAuth.convert_auth(
                auth=self.auth,
                service_location=self.service_location,
                jupyter_token=jupyter_token,
                service_prefix=self.service_prefix,
            )

        elif isinstance(self.auth, DomoTokenAuth):
            self.auth = DomoJupyterTokenAuth.convert_auth(
                auth=self.auth,
                service_location=self.service_location,
                jupyter_token=jupyter_token,
                service_prefix=self.service_prefix,
            )
        return self.auth

    @classmethod
    def from_dict(
        cls,
        obj,
        auth,
        jupyter_token: str | None = None,
    ):
        dj_workspace = cls(
            auth=auth,
            id=obj["id"],
            name=obj["name"],
            description=obj["description"],
            created_dt=obj["created"],
            updated_dt=obj["updated"],
            last_run_dt=obj.get("lastRun"),
            instances=obj["instances"],
            owner=obj["owner"],
            memory=obj["memory"],
            cpu=obj["cpu"],
            compute_tier=jupyter_routes_config.resolve_compute_tier(
                cpu=obj.get("cpu"),
                memory=obj.get("memory"),
                instance_types=obj.get("instanceTypes"),
            ),
            python_version=jupyter_routes_config.resolve_python_version(
                obj.get("jupyterKernel")
            ),
            fileshare_configuration=obj["collectionConfiguration"],
            raw=obj,
        )

        if jupyter_token:
            dj_workspace.update_auth_to_jupyter_auth(jupyter_token=jupyter_token)

        return dj_workspace

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "memory": int(self.memory),
            "cpu": self.cpu,
            "inputConfiguration": [
                confg.to_dict() for confg in self.input_configuration or []
            ],
            "outputConfiguration": [
                confg.to_dict() for confg in self.output_configuration or []
            ],
            "accountConfiguration": [
                confg.to_api() for confg in self.account_configuration or []
            ],
            "fileshareConfiguration": self.fileshare_configuration or [],
        }

    @classmethod
    async def get_by_id(
        cls,
        workspace_id,
        auth: DomoAuth,  # this API does not require the jupyter_token, but activities inside the workspace will require additional authentication
        jupyter_token=None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        is_get_config_entities: bool = True,
        is_use_default_account_class: bool = False,
        is_suppress_errors: bool = False,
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

        res = await jupyter_routes_core.get_jupyter_workspace_by_id(
            workspace_id=workspace_id,
            auth=auth,
            context=context,
        )

        if return_raw:
            return res

        djw = cls.from_dict(
            auth=auth,
            obj=res.response,
            jupyter_token=jupyter_token,
        )

        if not is_get_config_entities:
            return djw

        # Load configurations asynchronously
        await djw.get_output_configuration(
            context=context,
            is_suppress_errors=is_suppress_errors,
            is_use_default_account_class=is_use_default_account_class,
        )
        await djw.get_input_configuration(
            context=context,
            is_suppress_errors=is_suppress_errors,
        )
        await djw.get_account_configuration(
            context=context,
            is_suppress_errors=is_suppress_errors,
            is_use_default_account_class=is_use_default_account_class,
        )

        return djw

    async def get_entity_by_id(
        self, entity_id: str, context: RouteContext, **context_kwargs
    ) -> DomoJupyterWorkspace:
        context = RouteContext.build_context(
            context=context,
            session=None,
            debug_api=False,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )
        return await self.get_by_id(
            workspace_id=entity_id, auth=self.auth, context=context
        )

    @classmethod
    async def get_current_workspace(
        cls,
        auth: DomoJupyterAuth,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
        )

        workspace_id = os.getenv("DOMO_WORKSPACE_ID")

        if not workspace_id:
            raise DJW_Search_Error(
                cls=cls,
                message=f"workspace id {workspace_id} not found.  This only works in Domo's Jupyter Workspaces environment",
            )

        return await cls.get_by_id(
            workspace_id=workspace_id, auth=auth, context=context
        )

    async def get_account_configuration(
        self: DomoJupyterWorkspace,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        is_suppress_errors: bool = False,
        is_use_default_account_class: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Load account configuration from raw data."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )

        if self.raw.get("accountConfiguration"):
            # Fetch accounts first
            async def fetch_account(ac, context):
                try:
                    return await domo_account_classes_core.DomoAccount.get_by_id(
                        auth=self.auth,
                        account_id=ac["account_id"],
                        is_use_default_account_class=is_use_default_account_class,
                        is_suppress_no_config=is_suppress_errors,
                        context=context,
                        debug_api=debug_api,
                    )
                except (AccountNoMatchError, DomoError):
                    return None

            accounts = await dmce.gather_with_concurrency(
                *[
                    fetch_account(ac, context=context)
                    for ac in self.raw["accountConfiguration"]
                ],
                n=10,
            )

            # Create DomoJupyter_Account instances with fetched accounts
            self.account_configuration = [
                DomoJupyter_Account.from_dict(
                    obj=ac,
                    dj_workspace=self,
                    domo_account=account,
                )
                for ac, account in zip(self.raw["accountConfiguration"], accounts)  # noqa: B905
            ]
        return self.account_configuration

    async def get_input_configuration(
        self: DomoJupyterWorkspace,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        is_suppress_errors: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Load input configuration from raw data."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )

        if self.raw.get("inputConfiguration"):
            # Fetch datasets first
            async def fetch_dataset(ic, context):
                try:
                    return await dmds_core.DomoDataset.get_by_id(
                        auth=self.auth,
                        dataset_id=ic["dataSourceId"],
                        is_suppress_no_config=is_suppress_errors,
                        context=context,
                        debug_api=debug_api,
                    )
                except dataset_route_exceptions.DatasetNotFoundError:
                    return None

            datasets = await dmce.gather_with_concurrency(
                *[
                    fetch_dataset(ic, context=context)
                    for ic in self.raw["inputConfiguration"]
                ],
                n=10,
            )

            # Create DomoJupyter_DataSource instances with fetched datasets
            self.input_configuration = [
                DomoJupyter_DataSource.from_dict(
                    obj=ic,
                    dj_workspace=self,
                    domo_dataset=dataset,
                )
                for ic, dataset in zip(self.raw["inputConfiguration"], datasets)  # noqa: B905
            ]
        return self.input_configuration

    async def get_output_configuration(
        self: DomoJupyterWorkspace,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        is_suppress_errors: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Load output configuration from raw data."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )

        if self.raw.get("outputConfiguration"):
            # Fetch datasets first
            async def fetch_dataset(oc, context):
                try:
                    return await dmds_core.DomoDataset.get_by_id(
                        auth=self.auth,
                        dataset_id=oc["dataSourceId"],
                        is_suppress_no_config=is_suppress_errors,
                        session=session,
                        debug_api=debug_api,
                        context=context,
                    )
                except dataset_route_exceptions.DatasetNotFoundError:
                    return None

            datasets = await dmce.gather_with_concurrency(
                *[
                    fetch_dataset(oc, context=context)
                    for oc in self.raw["outputConfiguration"]
                ],
                n=10,
            )

            # Create DomoJupyter_DataSource instances with fetched datasets
            self.output_configuration = [
                DomoJupyter_DataSource.from_dict(
                    obj=oc,
                    dj_workspace=self,
                    domo_dataset=dataset,
                )
                for oc, dataset in zip(self.raw["outputConfiguration"], datasets)  # noqa: B905
            ]
        return self.output_configuration

    def _add_config(self, config, attribute):
        # print(config.alias)
        config_ls = getattr(self, attribute)

        if config in config_ls:
            for i, ex in enumerate(config_ls):
                if ex == config:
                    config_ls[i] = config

        else:
            config_ls.append(config)

        config_ls.sort()

    async def _retry_config_after_share(
        self,
        context: RouteContext,
        share_fn: Callable[[], Awaitable[None]],
        operation_name: str,
    ):
        """Try update_config; on JupyterWorkspace_Error run share_fn() then retry once."""
        try:
            return await self.update_config(context=context)
        except JupyterWorkspace_Error as e:
            await share_fn()
            try:
                return await self.update_config(context=context)
            except JupyterWorkspace_Error as e2:
                raise e2 from e

    def add_config_input_datasource(self, dja_datasource: DomoJupyter_DataSource):
        if not isinstance(dja_datasource, DomoJupyter_DataSource):
            raise DJW_InvalidClass(
                message="must pass instance of DomoJupyter_DataSource",
                cls_instance=self,
            )

        return self._add_config(dja_datasource, attribute="input_configuration")

    def add_config_output_datasource(self, dja_datasource: DomoJupyter_DataSource):
        if not isinstance(dja_datasource, DomoJupyter_DataSource):
            raise DJW_InvalidClass(
                message="must pass instance of DomoJupyter_DataSource",
                cls_instance=self,
            )
        return self._add_config(dja_datasource, attribute="output_configuration")

    def add_config_account(self, dja_account: DomoJupyter_Account):
        if not isinstance(dja_account, DomoJupyter_Account):
            raise DJW_InvalidClass(
                message="must pass instance of DomoJupyter_Account", cls_instance=self
            )
        return self._add_config(dja_account, attribute="account_configuration")

    def _remove_config(
        self,
        attribute: str,
        predicate: Callable[[Any], bool],
    ) -> bool:
        """Remove first item matching predicate from the config list. Returns True if removed."""
        config_ls = getattr(self, attribute)
        if not config_ls:
            return False
        for i, item in enumerate(config_ls):
            if predicate(item):
                config_ls.pop(i)
                config_ls.sort()
                return True
        return False

    async def remove_config_account(
        self,
        alias_or_id: str | int,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Remove an account from workspace config by alias or account_id. Persists via update_config."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        key = str(alias_or_id)
        removed = self._remove_config(
            "account_configuration",
            lambda a: a.alias == key or str(a.account_id) == key,
        )
        if removed:
            await self.update_config(context=context)
        return removed

    async def remove_config_input_datasource(
        self,
        alias_or_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Remove an input datasource from workspace config by alias or dataset_id. Persists via update_config."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        removed = self._remove_config(
            "input_configuration",
            lambda d: d.alias == alias_or_id or d.dataset_id == alias_or_id,
        )
        if removed:
            await self.update_config(context=context)
        return removed

    async def remove_config_output_datasource(
        self,
        alias_or_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Remove an output datasource from workspace config by alias or dataset_id. Persists via update_config."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        removed = self._remove_config(
            "output_configuration",
            lambda d: d.alias == alias_or_id or d.dataset_id == alias_or_id,
        )
        if removed:
            await self.update_config(context=context)
        return removed

    async def prune_vestigial_accounts(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoJupyter_Account]:
        """Remove accounts that no longer exist (deleted in Domo but still in workspace config). Returns removed items."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        removed: list[DomoJupyter_Account] = []
        for account in list(self.account_configuration):
            await account.get_account(
                is_suppress_errors=True,
                session=context.session,
                debug_api=context.debug_api if context else False,
            )
            if not account.is_exists:
                self._remove_config(
                    "account_configuration",
                    lambda a: a.account_id == account.account_id,  # noqa: B023
                )
                removed.append(account)
        if removed:
            await self.update_config(context=context)
        return removed

    async def get_notebook_dataflow(
        self,
        notebook_id: str,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Get dataflow (scheduling) config for a notebook. notebook_id is the UUID used by the dataflow API (e.g. from browser network tab or Domo)."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        return await jupyter_routes_content.get_notebook_dataflow(
            auth=self.auth,
            workspace_id=self.id,
            notebook_id=notebook_id,
            return_raw=return_raw,
            context=context,
        )

    async def update_notebook_dataflow(
        self,
        notebook_id: str,
        body: dict[str, Any],
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """Update dataflow (scheduling) config for a notebook.

        notebook_id is the UUID used by the dataflow API (e.g. from browser network tab
        or Domo when available). body is the API-defined payload.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)
        return await jupyter_routes_content.update_notebook_dataflow(
            auth=self.auth,
            workspace_id=self.id,
            notebook_id=notebook_id,
            body=body,
            return_raw=return_raw,
            context=context,
        )

    async def get_content(
        self,
        debug_api: bool = False,
        return_raw: bool = False,
        is_recursive: bool = True,
        remote_folder: str = "",
        ignore_folders: list[str] | None = None,
        included_filetypes: list[str] | None = None,
        exclude_hidden: bool = True,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )

        res = await jupyter_routes_content.get_content(
            auth=self.auth,
            content_path=remote_folder,
            ignore_folders=ignore_folders,
            included_filetypes=included_filetypes,
            is_recursive=is_recursive,
            exclude_hidden=exclude_hidden,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.content = [
            DomoJupyter_Content.from_dict(obj, auth=self.auth, dj_workspace=self)
            for obj in res.response
        ]
        return self.content

    async def get_notebooks(
        self,
        remote_folder: str = "",
        ignore_folders: list[str] | None = None,
        included_filetypes: list[str] | None = None,
        exclude_hidden: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[JupyterNotebook]:
        """Return only notebook content items as JupyterNotebook instances. Fetches content if needed."""
        if not self.content or remote_folder or ignore_folders is not None:
            await self.get_content(
                remote_folder=remote_folder,
                ignore_folders=ignore_folders,
                included_filetypes=included_filetypes or [".ipynb"],
                exclude_hidden=exclude_hidden,
                context=context,
                **context_kwargs,
            )
        return [
            JupyterNotebook.from_content(c)
            for c in self.content
            if c.file_type == "notebook" or c.name.endswith(".ipynb")
        ]

    async def download_folder(
        self,
        target_folder: str | None = None,
        remote_folder: str = "",
        replace_target_folder: bool = True,
        ignore_folders: list[str] | None = None,
        included_filetypes: list[str] | None = None,
        exclude_hidden: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
    ) -> list[str]:
        """Download workspace files under ``remote_folder`` into a local ``target_folder``.

        Paths under ``target_folder`` mirror the workspace relative to ``remote_folder``
        (the remote prefix is stripped from on-disk layout).

        Args:
            target_folder: Local directory root for written files. Default:
                ``{domo_instance}/{workspace_name}``.
            remote_folder: Workspace-relative Jupyter path (empty string = entire tree).
            replace_target_folder: If True, replace ``target_folder`` before writing.
            ignore_folders: Path segments to exclude.
            included_filetypes: Extensions to include (e.g. ``['.ipynb', '.py']``); None = all.
            exclude_hidden: Skip remote files/folders whose Jupyter name starts with ``.``.
            debug_api: Enable API request debugging.
            session: Optional httpx client session.
            context: Optional RouteContext.

        Returns:
            List of local file paths written.
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
        )

        dest = target_folder or f"{self.auth.domo_instance}/{self.name}"
        prefix_norm = _normalize_remote_folder(remote_folder)

        all_content = await self.get_content(
            remote_folder=remote_folder,
            ignore_folders=ignore_folders,
            included_filetypes=included_filetypes,
            exclude_hidden=exclude_hidden,
            debug_api=debug_api,
            context=context,
        )
        all_content = [
            content for content in all_content if content.file_type != "directory"
        ]
        await asyncio.to_thread(_prepare_folder, dest, replace_target_folder)

        written: list[str] = []
        for content in all_content:
            full_remote = _jupyter_item_remote_path(content)
            rel_disk = _disk_relative_under_remote(full_remote, prefix_norm)
            if not rel_disk:
                continue
            written.append(
                content.write_under_target(target_folder=dest, relative_path=rel_disk)
            )
        return written

    async def upload_folder(
        self,
        target_folder: str,
        remote_folder: str = "",
        ignore_folders: list[str] | None = None,
        included_filetypes: list[str] | None = None,
        exclude_hidden: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[str]:
        """Upload files from a local ``target_folder`` into the workspace under ``remote_folder``.

        Each file's path relative to ``target_folder`` is joined with ``remote_folder`` on the server.

        Args:
            target_folder: Local directory to read from.
            remote_folder: Workspace-relative prefix (empty = workspace root).
            ignore_folders: Path segments to skip under ``target_folder``.
            included_filetypes: Extensions to include; None = all.
            exclude_hidden: Skip local files and directories whose name starts with ``.``.
            debug_api: Enable API debugging.
            session: Optional httpx session.
            context: Optional RouteContext.

        Returns:
            List of remote content paths that were created or updated.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )
        ignore_folders = ignore_folders or []
        included_filetypes = included_filetypes or []
        prefix_norm = _normalize_remote_folder(remote_folder)

        file_entries, dirs_set = await asyncio.to_thread(
            _collect_local_files,
            target_folder,
            prefix_norm,
            ignore_folders,
            included_filetypes,
            exclude_hidden,
        )

        for dir_path in sorted(dirs_set, key=lambda p: (p.count("/"), p)):
            try:
                res = await jupyter_routes_content.get_jupyter_content(
                    auth=self.auth,
                    content_path=dir_path,
                    include_content=False,
                    return_raw=True,
                    context=context,
                )
            except dmde.DomoError as e:
                await logger.warning(
                    f"folder {dir_path} not read, creating it: {type(e).__name__}: {e}"
                )
                res = None
            if not res or not res.is_success:
                await jupyter_routes_content.create_folder(
                    auth=self.auth,
                    folder_path=dir_path,
                    context=context,
                )

        updated: list[str] = []
        for remote_path, full_path in file_entries:
            raw = await asyncio.to_thread(_read_text, full_path)
            new_content = _json.loads(raw) if remote_path.endswith(".ipynb") else raw

            try:
                res = await jupyter_routes_content.get_jupyter_content(
                    auth=self.auth,
                    content_path=remote_path,
                    include_content=False,
                    return_raw=True,
                    context=context,
                )
            except dmde.DomoError as e:
                await logger.warning(
                    f"file {remote_path} not read, creating it: {type(e).__name__}: {e}"
                )
                res = None
            if res and res.is_success:
                await jupyter_routes_content.update_jupyter_file(
                    auth=self.auth,
                    content_path=remote_path,
                    new_content=new_content,
                    context=context,
                )
            else:
                await jupyter_routes_content.create_jupyter_obj(
                    auth=self.auth,
                    content_path=remote_path,
                    new_content=new_content,
                    context=context,
                )
            updated.append(remote_path)
        return updated

    async def sync_content(
        self,
        target_folder: str,
        remote_folder: str = "",
        direction: str = "pull",
        ignore_folders: list[str] | None = None,
        included_filetypes: list[str] | None = None,
        exclude_hidden: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[str] | tuple[list[str], list[str]]:
        """Sync workspace content with a local folder.

        Args:
            target_folder: Local directory path.
            remote_folder: Workspace-relative Jupyter prefix for both pull and push.
            direction: "pull" (download from workspace), "push" (upload to workspace), or "both" (pull then push).
            ignore_folders: Folder names to exclude.
            included_filetypes: File extensions to include; None = all.
            exclude_hidden: Skip dot-prefixed names on pull and push.
            debug_api: Enable API debugging.
            session: Optional httpx session.
            context: Optional RouteContext.

        Returns:
            For "pull", list of local file paths written; for "push", list of content paths updated; for "both", (pull_paths, push_paths).
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )
        if direction == "pull":
            return await self.download_folder(
                target_folder=target_folder,
                remote_folder=remote_folder,
                ignore_folders=ignore_folders,
                included_filetypes=included_filetypes,
                exclude_hidden=exclude_hidden,
                debug_api=debug_api,
                session=session,
                context=context,
                **context_kwargs,
            )
        if direction == "push":
            return await self.upload_folder(
                target_folder=target_folder,
                remote_folder=remote_folder,
                ignore_folders=ignore_folders,
                included_filetypes=included_filetypes,
                exclude_hidden=exclude_hidden,
                debug_api=debug_api,
                session=session,
                context=context,
                **context_kwargs,
            )
        if direction == "both":
            pull_paths = await self.download_folder(
                target_folder=target_folder,
                remote_folder=remote_folder,
                ignore_folders=ignore_folders,
                included_filetypes=included_filetypes,
                exclude_hidden=exclude_hidden,
                debug_api=debug_api,
                session=session,
                context=context,
                **context_kwargs,
            )
            push_paths = await self.upload_folder(
                target_folder=target_folder,
                remote_folder=remote_folder,
                ignore_folders=ignore_folders,
                included_filetypes=included_filetypes,
                exclude_hidden=exclude_hidden,
                debug_api=debug_api,
                session=session,
                context=context,
                **context_kwargs,
            )
            return (pull_paths, push_paths)
        raise ValueError(
            f'direction must be "pull", "push", or "both"; got {direction!r}'
        )

    def _test_config_duplicates(self, config_name):
        configuration = getattr(self, config_name)

        if len({cfg.alias.lower() for cfg in configuration}) == len(configuration):
            return None

        return f"aliases are not unique for {config_name}"

    async def update_config(
        self,
        config: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        debug_num_stacks_to_drop=2,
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

        config = config or self.to_dict()
        try:
            return await jupyter_routes_config.update_jupyter_workspace_config(
                auth=self.auth,
                workspace_id=self.id,
                config=config,
                context=context,
            )

        except dmde.DomoError:
            for config_name in (
                "account_configuration",
                "output_configuration",
                "input_configuration",
            ):
                dup_msg = self._test_config_duplicates(config_name)
                if dup_msg:
                    await logger.warning(dup_msg)
            raise

    async def add_account(
        self,
        domo_account: domo_account_classes_core.DomoAccount,
        dja_account: Any = None,
        domo_user: dmdu.DomoUser = None,
        is_update_config: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        return_raw: bool = False,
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

        if not dja_account and not isinstance(domo_account, DomoAccount_Default):
            raise DJW_InvalidClass(
                message="must pass domo_account as class DomoAccount", cls_instance=self
            )

        dja_account = dja_account or DomoJupyter_Account(
            alias=domo_account.name, account_id=domo_account.id, dj_workspace=self
        )

        self.add_config_account(dja_account)

        if not is_update_config:
            return self.account_configuration

        async def do_share() -> None:
            share_user_id = (domo_user and domo_user.id) or (
                (await self.auth.who_am_i()).response["id"]
            )
            await domo_account.share(
                user_id=share_user_id,
                debug_api=debug_api,
                session=context.session,
                context=context,
            )

        res = await self._retry_config_after_share(context, do_share, "add_account")

        if return_raw:
            return res

        account_obj = next(
            obj
            for obj in res.response["accountConfiguration"]
            if obj["alias"] == domo_account.name
        )
        return DomoJupyter_Account(
            account_id=account_obj["account_id"],
            alias=account_obj["alias"],
            dj_workspace=self,
            domo_account=domo_account,
        )

    async def add_input_dataset(
        self,
        domo_dataset: dmds_core.DomoDataset,
        domojupyter_ds: DomoJupyter_DataSource = None,
        domo_user: dmdu.DomoUser = None,
        is_update_config: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Add a domo_dataset or domojupyter_dataset to workspace and conditionally update config."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not domojupyter_ds and not isinstance(domo_dataset, dmds_core.DomoDataset):
            raise DJW_InvalidClass(
                message="must pass domo_dataset as class DomoDataset", cls_instance=self
            )

        if not domojupyter_ds:
            domojupyter_ds = DomoJupyter_DataSource(
                alias=domo_dataset.name, dataset_id=domo_dataset.id, dj_workspace=self
            )

        self.add_config_input_datasource(domojupyter_ds)

        if not is_update_config:
            return self.input_configuration

        async def do_share() -> None:
            nonlocal domo_user
            domo_user = domo_user or await dmdu.DomoUser.get_by_id(
                auth=self.auth,
                user_id=(await self.auth.who_am_i()).response["id"],
                debug_api=debug_api,
                session=context.session,
                context=context,
            )
            await domo_dataset.share(
                member=domo_user,
                auth=self.auth,
                debug_api=debug_api,
                session=context.session,
                context=context,
            )

        return await self._retry_config_after_share(
            context, do_share, "add_input_dataset"
        )

    async def add_output_dataset(
        self,
        domo_dataset: dmds_core.DomoDataset,
        domojupyter_ds: DomoJupyter_DataSource = None,
        domo_user: dmdu.DomoUser = None,
        is_update_config: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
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

        if not domojupyter_ds and not isinstance(domo_dataset, dmds_core.DomoDataset):
            raise DJW_InvalidClass(
                message="must pass domo_dataset as class DomoDataset", cls_instance=self
            )

        domojupyter_ds = domojupyter_ds or DomoJupyter_DataSource(
            alias=domo_dataset.name, dataset_id=domo_dataset.id, dj_workspace=self
        )

        self.add_config_output_datasource(domojupyter_ds)

        if not is_update_config:
            return self.output_configuration

        async def do_share() -> None:
            nonlocal domo_user
            domo_user = domo_user or await dmdu.DomoUser.get_by_id(
                auth=self.auth,
                user_id=(await self.auth.who_am_i()).response["id"],
                debug_api=debug_api,
                session=context.session,
                context=context,
            )
            await domo_dataset.share(
                member=domo_user,
                auth=self.auth,
                debug_api=debug_api,
                session=context.session,
                context=context,
            )

        return await self._retry_config_after_share(
            context, do_share, "add_output_dataset"
        )


@dataclass
class DomoJupyterWorkspaces(DomoManager):
    auth: DomoAuth
    workspaces: list[DomoJupyterWorkspace] = None

    parent: Any = None

    @classmethod
    def from_parent(cls, parent):
        return cls(parent=parent, auth=parent.auth)

    async def get(
        self,
        is_use_default_account_class: bool = False,
        is_suppress_errors: bool = False,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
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

        res = await jupyter_routes_core.get_jupyter_workspaces(
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        self.workspaces = await dmce.gather_with_concurrency(
            *[
                DomoJupyterWorkspace.get_by_id(
                    auth=self.auth,
                    workspace_id=workspace["id"],
                    context=context,
                    is_use_default_account_class=is_use_default_account_class,
                    is_suppress_errors=is_suppress_errors,
                )
                for workspace in res.response
            ],
            n=10,
        )

        return self.workspaces

    async def search_workspace_by_name(
        self,
        workspace_name: str,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
        return_raw: bool = False,
        is_use_default_account_class: bool = False,
        is_suppress_errors: bool = False,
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

        res = await self.get(
            context=context,
            return_raw=True,
            is_suppress_errors=is_suppress_errors,
        )

        workspace = next(
            (
                workspace
                for workspace in res.response
                if workspace["name"].lower() == workspace_name.lower()
            ),
            None,
        )

        if not workspace:
            raise DJW_Search_Error(cls_instance=self, search_name=workspace_name)

        if return_raw:
            res.response = workspace
            return res

        return await DomoJupyterWorkspace.get_by_id(
            workspace_id=workspace["id"],
            auth=self.auth,
            context=context,
            is_use_default_account_class=is_use_default_account_class,
            is_suppress_errors=is_suppress_errors,
        )
