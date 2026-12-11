"""Pydantic models for GET /api/content/v1/pages/{id} responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class PageResponse(BaseModel):
    """Response model for GET /api/content/v1/pages/{id} responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    cards: list[dict] = Field(default_factory=list)
    collections: list = Field(default_factory=list)
    id: str | None = None
    is_favorite: bool = Field(default=False, alias="isFavorite")
    locked: bool = False
    page: dict = Field(default_factory=dict)
    page_analyzer_settings: dict = Field(
        default_factory=dict, alias="pageAnalyzerSettings"
    )
    sizes: list[dict] = Field(default_factory=list)
    title: str | None = None
    type: str | None = None


__all__ = ["PageResponse"]
