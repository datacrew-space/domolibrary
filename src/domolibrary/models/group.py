"""Pydantic models for GET /api/content/v1/groups responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class GroupResponse(BaseModel):
    """Response model for GET /api/content/v1/groups responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    created: str | None = None
    description: str | None = None
    group_id: int | None = Field(default=None, alias="groupId")
    group_type: str | None = Field(default=None, alias="groupType")
    member_count: int | None = Field(default=None, alias="memberCount")
    name: str | None = None
    owners: list[dict] = Field(default_factory=list)


__all__ = ["GroupResponse"]
