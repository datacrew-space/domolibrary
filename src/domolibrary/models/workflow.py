"""Pydantic models for GET /api/workflow/v1/models responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class WorkflowResponse(BaseModel):
    """Response model for GET /api/workflow/v1/models responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    created_by: str | None = Field(default=None, alias="createdBy")
    created_on: str | None = Field(default=None, alias="createdOn")
    id: str | None = None
    last_version_updated_by: str | None = Field(
        default=None, alias="lastVersionUpdatedBy"
    )
    last_version_updated_on: str | None = Field(
        default=None, alias="lastVersionUpdatedOn"
    )
    name: str | None = None
    owner: str | None = None
    updated_by: str | None = Field(default=None, alias="updatedBy")
    updated_on: str | None = Field(default=None, alias="updatedOn")
    user_permissions: list = Field(default_factory=list, alias="userPermissions")


__all__ = ["WorkflowResponse"]
