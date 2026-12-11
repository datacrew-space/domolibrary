"""Dataflow route module - re-exports all dataflow functionality."""

from .core import (
    execute_dataflow,
    get_dataflow_by_id,
    get_dataflow_by_id_and_version,
    get_dataflow_execution_by_id,
    get_dataflow_execution_history,
    get_dataflow_versions,
    get_dataflows,
    update_dataflow_definition,
)
from .exceptions import (
    CRUD_Dataflow_Error,
    GET_Dataflow_Error,
    MagicETLTileDocumentation_GET_Error,
)
from .jupyter import (
    generate_search_dataflows_to_jupyter_workspaces_body,
    search_dataflows_to_jupyter_workspaces,
)
from .magic_etl_tile_documentation import (
    get_magic_etl_tile_documentation,
    get_magic_etl_tile_documentation_v1,
)
from .tags import (
    generate_tag_body,
    get_dataflow_tags_by_id,
    put_dataflow_tags_by_id,
)

__all__ = [
    "CRUD_Dataflow_Error",
    # Exceptions
    "GET_Dataflow_Error",
    "MagicETLTileDocumentation_GET_Error",
    "execute_dataflow",
    # Jupyter
    "generate_search_dataflows_to_jupyter_workspaces_body",
    "generate_tag_body",
    "get_dataflow_by_id",
    "get_dataflow_by_id_and_version",
    "get_dataflow_execution_by_id",
    "get_dataflow_execution_history",
    # Tags
    "get_dataflow_tags_by_id",
    "get_dataflow_versions",
    # Core
    "get_dataflows",
    # Magic ETL tile documentation (versioned routes)
    "get_magic_etl_tile_documentation",
    "get_magic_etl_tile_documentation_v1",
    "put_dataflow_tags_by_id",
    "search_dataflows_to_jupyter_workspaces",
    "update_dataflow_definition",
]
