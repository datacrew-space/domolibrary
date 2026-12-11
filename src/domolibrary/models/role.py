"""Pydantic models for GET /api/content/v1/roles responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class RoleResponse(BaseModel):
    """Response model for GET /api/content/v1/roles responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    authority_count: int | None = Field(default=None, alias="authorityCount")
    created: int | None = None
    description: str | None = None
    id: int | None = None
    modified: int | None = None
    name: str | None = None
    user_count: int | None = Field(default=None, alias="userCount")


__all__ = ["RoleResponse"]
