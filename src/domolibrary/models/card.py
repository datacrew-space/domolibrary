"""Pydantic models for GET /api/content/v1/cards/{id} responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class CardResponse(BaseModel):
    """Response model for GET /api/content/v1/cards/{id} responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    active: bool = False
    allow_table_drill: bool = Field(default=False, alias="allowTableDrill")
    badge_updated: int | None = Field(default=None, alias="badgeUpdated")
    certification: dict = Field(default_factory=dict)
    created: int | None = None
    creator_id: int | None = Field(default=None, alias="creatorId")
    datasources: list[dict] = Field(default_factory=list)
    domoapp: dict = Field(default_factory=dict)
    drill_path: dict = Field(default_factory=dict, alias="drillPath")
    id: int | None = None
    is_current_user_owner: bool = Field(default=False, alias="isCurrentUserOwner")
    locked: bool = False
    owner_id: int | None = Field(default=None, alias="ownerId")
    owners: list[dict] = Field(default_factory=list)
    pages: list = Field(default_factory=list)
    title: str | None = None
    type: str | None = None
    urn: str | None = None


__all__ = ["CardResponse"]
