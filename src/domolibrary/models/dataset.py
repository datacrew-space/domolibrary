"""Pydantic models for Dataset API responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetColumnResponse(BaseModel):
    """Response model for a column in a dataset schema."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    name: str | None = None
    id: str | None = None
    type: str | None = None
    visible: bool = True
    order: int = 0


class DatasetTableResponse(BaseModel):
    """Response model for a table in a dataset schema."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    columns: list[dict[str, Any]] = Field(default_factory=list)


class DatasetSchemaResponse(BaseModel):
    """Response model for GET /api/data/v2/datasources/{id}/schemas."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    name: str | None = None
    tables: list[dict[str, Any]] = Field(default_factory=list)
    objects: list[dict[str, Any]] = Field(default_factory=list)
    data_source_id: str | None = Field(default=None, alias="dataSourceId")
    version_id: str | None = Field(default=None, alias="versionId")


class DatasetPermissionEntryResponse(BaseModel):
    """Response model for a single permission entry."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    type: str | None = None
    id: str | None = None
    access_level: str | None = Field(default=None, alias="accessLevel")
    name: str | None = None


class DatasetPermissionsResponse(BaseModel):
    """Response model for GET /api/data/v2/datasources/{id}/permissions."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    permissions: list[dict[str, Any]] = Field(default_factory=list, alias="list")
    total_user_count: int = Field(default=0, alias="totalUserCount")
    total_group_count: int = Field(default=0, alias="totalGroupCount")


__all__ = [
    "DatasetColumnResponse",
    "DatasetPermissionEntryResponse",
    "DatasetPermissionsResponse",
    "DatasetSchemaResponse",
    "DatasetTableResponse",
]
