"""Dataset route module - re-exports all dataset functionality."""

from .convenience import generate_schema_from_dataframe, upload_dataframe
from .core import (
    create,
    create_dataset_enterprise_tookit,
    delete,
    delete_partition_stage_1,
    delete_partition_stage_2,
    generate_create_dataset_body,
    generate_enterprise_toolkit_body,
    generate_remote_domostats_body,
    get_dataset_by_id,
    get_datasets_by_ids,
    search_datasets,
    update_dataset_properties,
)
from .dataset_views import (
    create_semantic_model,
    get_dataset_view_schema_indexed,
    update_semantic_model,
    update_view,
)
from .exceptions import (
    Dataset_CRUD_Error,
    Dataset_GET_Error,
    DatasetNotFoundError,
    QueryRequestError,
    ShareDataset_Error,
    UploadDataError,
)
from .query import query_dataset_private, query_dataset_public
from .schema import (
    alter_schema,
    alter_schema_descriptions,
    get_schema,
    set_dataset_tags,
)
from .sharing import (
    ShareDataset_AccessLevelEnum,
    generate_share_dataset_payload,
    get_permissions,
    share_dataset,
)
from .upload import (
    delete_data_version,
    generate_list_partitions_body,
    index_dataset,
    index_status,
    list_data_versions,
    list_partitions,
    upload_dataset_stage_1,
    upload_dataset_stage_2_df,
    upload_dataset_stage_2_file,
    upload_dataset_stage_3,
)

__all__ = [
    # Exceptions
    "DatasetNotFoundError",
    "Dataset_CRUD_Error",
    "Dataset_GET_Error",
    "QueryRequestError",
    # Sharing
    "ShareDataset_AccessLevelEnum",
    "ShareDataset_Error",
    "UploadDataError",
    "alter_schema",
    "alter_schema_descriptions",
    "create",
    "create_dataset_enterprise_tookit",
    # Dataset Views
    "create_semantic_model",
    "delete",
    "delete_data_version",
    "delete_partition_stage_1",
    "delete_partition_stage_2",
    "generate_create_dataset_body",
    "generate_enterprise_toolkit_body",
    "generate_list_partitions_body",
    "generate_remote_domostats_body",
    # Convenience
    "generate_schema_from_dataframe",
    "generate_share_dataset_payload",
    # Core
    "get_dataset_by_id",
    "get_dataset_view_schema_indexed",
    "get_datasets_by_ids",
    "get_permissions",
    # Schema
    "get_schema",
    "index_dataset",
    "index_status",
    "list_data_versions",
    "list_partitions",
    "query_dataset_private",
    # Query
    "query_dataset_public",
    "search_datasets",
    "set_dataset_tags",
    "share_dataset",
    "update_dataset_properties",
    "update_semantic_model",
    "update_view",
    "upload_dataframe",
    # Upload
    "upload_dataset_stage_1",
    "upload_dataset_stage_2_df",
    "upload_dataset_stage_2_file",
    "upload_dataset_stage_3",
]
