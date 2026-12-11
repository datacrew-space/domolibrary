"""Pydantic models for GET /query/v1/data-control/{datasetId}/filter-groups responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class PdpPolicyResponse(BaseModel):
    """Response model for GET /query/v1/data-control/{datasetId}/filter-groups responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    data_source_id: str | None = Field(default=None, alias="dataSourceId")
    data_source_permissions: bool = Field(default=False, alias="dataSourcePermissions")
    filter_group_id: int | None = Field(default=None, alias="filterGroupId")
    name: str | None = None
    order: int | None = None
    type: str | None = None


__all__ = ["PdpPolicyResponse"]
