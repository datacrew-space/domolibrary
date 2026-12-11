"""
Jupyter Route Functions

CRUD operations for Domo Jupyter workspaces and their content.

The module is organized into functional areas:

- **core** — Workspace retrieval, start, and auth-token helpers
  (``domo.com`` API, standard ``DomoAuth``).
- **config** — Workspace configuration updates and instance settings
  (``domo.com`` API, standard ``DomoAuth``).
- **content** — File / notebook / directory CRUD and checkpoints
  (Jupyter server API, requires ``DomoJupyterAuth`` with ``jupyter_token``).
- **exceptions** — All Jupyter-related exception classes.
"""

# --- config (Domo API) ---------------------------------------------------
from .config import (
    get_jupyter_settings,
    get_jupyter_user_namespace,
    resolve_compute_tier,
    resolve_python_version,
    update_jupyter_workspace_config,
)

# --- content (Jupyter server API) -----------------------------------------
from .content import (
    JupyterCheckpoint,
    JupyterContentItem,
    JupyterCreateBody,
    JupyterRenameBody,
    JupyterUpdateBody,
    create_checkpoint,
    create_folder,
    create_jupyter_obj,
    delete_jupyter_content,
    generate_update_jupyter_body,
    get_checkpoints,
    get_content,
    get_content_recursive,
    get_jupyter_content,
    get_notebook_dataflow,
    rename_jupyter_content,
    update_jupyter_file,
    update_notebook_dataflow,
)

# --- core (Domo API) -----------------------------------------------------
from .core import (
    get_jupyter_workspace_by_id,
    get_jupyter_workspaces,
    get_workspace_auth_token_params,
    parse_instance_service_location_and_prefix,
    start_jupyter_workspace,
)

# --- exceptions -----------------------------------------------------------
from .exceptions import (
    Jupyter_CRUD_Error,
    Jupyter_GET_Error,
    JupyterWorkspace_Error,
    SearchJupyterNotFoundError,
)

__all__ = [
    "JupyterCheckpoint",
    # TypedDicts
    "JupyterContentItem",
    "JupyterCreateBody",
    "JupyterRenameBody",
    "JupyterUpdateBody",
    "JupyterWorkspace_Error",
    "Jupyter_CRUD_Error",
    # Exceptions
    "Jupyter_GET_Error",
    "SearchJupyterNotFoundError",
    "create_checkpoint",
    "create_folder",
    "create_jupyter_obj",
    "delete_jupyter_content",
    # Utility
    "generate_update_jupyter_body",
    "get_checkpoints",
    "get_content",
    "get_content_recursive",
    # Content (Jupyter server)
    "get_jupyter_content",
    "get_jupyter_settings",
    "get_jupyter_user_namespace",
    "get_jupyter_workspace_by_id",
    # Core (Domo API)
    "get_jupyter_workspaces",
    "get_notebook_dataflow",
    "get_workspace_auth_token_params",
    "parse_instance_service_location_and_prefix",
    "rename_jupyter_content",
    "resolve_compute_tier",
    "resolve_python_version",
    "start_jupyter_workspace",
    "update_jupyter_file",
    # Config (Domo API)
    "update_jupyter_workspace_config",
    "update_notebook_dataflow",
]
