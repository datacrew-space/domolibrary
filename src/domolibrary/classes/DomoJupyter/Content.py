__all__ = ["DomoJupyter_Content", "JupyterNotebook"]


import asyncio
import datetime as dt
import json
import os
from dataclasses import dataclass, field
from typing import Any

import httpx
from dateutil.parser import parse

from ...auth import jupyter as dmda_jupyter
from ...auth import utils as dmda_utils
from ...base.base import DomoBase
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...routes.jupyter import content as jupyter_routes_content
from ...utils import DictDot as util_dd
from ...utils.logging.colored_logger import get_colored_logger

logger = get_colored_logger()


def _to_remote_path(path: str) -> str:
    return "/".join(os.path.normpath(path).split(os.sep))


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


class JupyterNotebook_DataflowError(ClassError):
    """Raised when dataflow methods are called without required notebook_id or dj_workspace."""


@dataclass
class DomoJupyter_Content(DomoBase):
    name: str
    folder: str
    last_modified: dt.datetime
    file_type: str
    content: str

    auth: dmda_jupyter.DomoJupyterAuth = field(repr=False)
    dj_workspace: Any = field(repr=False, default=None)

    target_folder: str = "export"

    def __eq__(self, other):
        if not isinstance(other, DomoJupyter_Content):
            return NotImplemented
        return self.folder == other.folder and self.name == other.name

    def __post_init__(self):
        dmda_utils.test_is_jupyter_auth(self.auth)

        if self.folder.endswith(self.name):
            self.folder = self.folder.replace(self.name, "")

    @classmethod
    def from_dict(
        cls,
        obj: dict[str, Any],
        auth: dmda_jupyter.DomoJupyterAuth,
        dj_workspace: Any = None,
    ):
        dd = util_dd.DictDot(obj) if not isinstance(obj, util_dd.DictDot) else obj

        dc = cls(
            name=dd.name,
            folder=dd.path,
            last_modified=parse(dd.last_modified),
            file_type=dd.type,
            auth=auth,
            content=obj.get("content"),
            dj_workspace=dj_workspace,
        )

        return dc  # noqa: RET504

    def export(
        self,
        *,
        target_parent: str | None = None,
        file_name: str | None = None,
        target_folder: str | None = None,
    ) -> str:
        """Write this item's content under a local path.

        Args:
            target_parent: Full path to the directory that will contain the file
                (if set, ``self.folder`` is ignored for layout).
            file_name: Output file name (default: ``self.name``).
            target_folder: If set, updates instance ``target_folder`` then uses
                ``os.path.join(self.target_folder, self.folder)`` as the parent
                directory (unless ``target_parent`` is set).
        """
        if target_folder is not None:
            self.target_folder = target_folder

        parent_dir = target_parent or os.path.join(self.target_folder, self.folder)

        out_name = file_name or self.name

        if not os.path.exists(parent_dir):
            logger.debug_sync(f"Creating output folder: {parent_dir}")
            os.makedirs(parent_dir)

        content_str = self.content
        if isinstance(self.content, dict):
            content_str = json.dumps(self.content)

        output_path = os.path.join(parent_dir, out_name)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content_str)

        return output_path

    def write_under_target(self, *, target_folder: str, relative_path: str) -> str:
        """Write content to ``target_folder`` / ``relative_path`` (POSIX segments). Creates parents."""
        rel = (relative_path or "").strip().replace("\\", "/").strip("/")
        if not rel:
            segments: list[str] = [self.name]
        else:
            segments = [p for p in rel.split("/") if p]
        out_path = os.path.join(target_folder, *segments)
        parent = os.path.dirname(out_path)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

        content_str = self.content
        if isinstance(self.content, dict):
            content_str = json.dumps(self.content)

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content_str)

        return out_path

    @classmethod
    async def create_content(
        cls,
        auth: dmda_jupyter.DomoJupyterAuth,
        new_content=None,
        remote_folder: str = "",
        debug_api: bool = False,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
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

        res = await jupyter_routes_content.create_jupyter_obj(
            auth=auth,
            new_content=new_content,
            content_path=remote_folder,
            context=context,
        )

        if return_raw:
            return res

        dj_content = cls.from_dict(auth=auth, obj=res.response)

        if new_content:
            dj_content.content = new_content
            await dj_content.update(context=context)

        return dj_content

    async def update(
        self,
        remote_folder: str | None = None,
        remote_file: str | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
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

        if remote_folder and remote_file:
            content_path = f"{remote_folder}/{remote_file}"
        elif len(self.folder) > 0:
            content_path = f"{self.folder}/{self.name}"
        else:
            content_path = self.name
            if content_path.lower().startswith(self.target_folder.lower()):
                content_path = content_path.replace(self.target_folder, "")

        content_path = _to_remote_path(content_path)

        return await jupyter_routes_content.update_jupyter_file(
            auth=self.auth,
            content_path=content_path,
            new_content=self.content,
            context=context,
        )

    async def delete(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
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

        content_path = self.folder + "/" if self.folder else ""
        content_path += self.name

        return await jupyter_routes_content.delete_jupyter_content(
            auth=self.auth,
            content_path=content_path,
            context=context,
        )


@dataclass
class JupyterNotebook(DomoJupyter_Content):
    """Notebook-specific content with export, update from string/file, and dataflow (schedule) support.

    Use JupyterNotebook.from_content(content, notebook_id=...) to wrap a DomoJupyter_Content
    when file_type == "notebook". notebook_id is required for get_dataflow/update_dataflow;
    it is the UUID used by the dataflow API (e.g. from Domo UI or browser network tab).
    """

    notebook_id: str | None = None

    def __post_init__(self):
        super().__post_init__()
        if self.file_type != "notebook" and not self.name.endswith(".ipynb"):
            raise ValueError(
                "JupyterNotebook requires file_type=='notebook' or name ending in .ipynb"
            )

    @classmethod
    def from_content(
        cls,
        content: DomoJupyter_Content,
        notebook_id: str | None = None,
    ) -> "JupyterNotebook":
        """Wrap a content item as JupyterNotebook. Raises if content is not a notebook."""
        if content.file_type != "notebook" and not content.name.endswith(".ipynb"):
            raise ValueError(
                f"Content is not a notebook (file_type={content.file_type!r}, name={content.name!r})"
            )
        return cls(
            name=content.name,
            folder=content.folder,
            last_modified=content.last_modified,
            file_type=content.file_type,
            content=content.content,
            auth=content.auth,
            dj_workspace=content.dj_workspace,
            target_folder=content.target_folder,
            notebook_id=notebook_id,
        )

    async def update_from_string(
        self,
        s: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Set content from a string (JSON for .ipynb, plain text otherwise) and call update."""
        if self.name.endswith(".ipynb"):
            self.content = json.loads(s)
        else:
            self.content = s
        return await self.update(context=context, **context_kwargs)

    async def update_from_file(
        self,
        path: str | os.PathLike,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Read file and update notebook content. .ipynb loaded as JSON, else text."""
        path = os.fspath(path)
        raw = await asyncio.to_thread(_read_text, path)
        if path.endswith(".ipynb"):
            self.content = json.loads(raw)
        else:
            self.content = raw
        return await self.update(context=context, **context_kwargs)

    def _require_dataflow_context(self) -> Any:
        if not self.dj_workspace:
            raise JupyterNotebook_DataflowError(
                cls_instance=self,
                message="dj_workspace is required for dataflow; load content via workspace.get_content() so dj_workspace is set, or use workspace.get_notebook_dataflow(notebook_id, ...) directly.",
            )
        if not self.notebook_id:
            raise JupyterNotebook_DataflowError(
                cls_instance=self,
                message="notebook_id is required for dataflow; set it when creating the JupyterNotebook (e.g. from Domo UI or browser network tab).",
            )
        return self.dj_workspace

    async def get_dataflow(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get dataflow (scheduling) config for this notebook.

        Requires dj_workspace and notebook_id. The Contents API does not expose
        notebook_id; it can be obtained from the Domo UI or browser network tab
        until the API provides it.
        """
        ws = self._require_dataflow_context()
        return await ws.get_notebook_dataflow(
            self.notebook_id,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def update_dataflow(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update dataflow (scheduling) config for this notebook.

        Requires dj_workspace and notebook_id. notebook_id can be obtained from
        the Domo UI or browser (e.g. network tab) until the API exposes it.
        """
        ws = self._require_dataflow_context()
        return await ws.update_notebook_dataflow(
            self.notebook_id,
            body=body,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def schedule_dataflow(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Alias for update_dataflow (set schedule / dataflow config)."""
        return await self.update_dataflow(
            body=body,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )
