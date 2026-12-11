"""Pydantic models for GET /api/publish/v1/publications responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class PublicationResponse(BaseModel):
    """Response model for GET /api/publish/v1/publications responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    cards: int | None = None
    data_app_views: int | None = Field(default=None, alias="dataAppViews")
    data_apps: int | None = Field(default=None, alias="dataApps")
    data_sets: int | None = Field(default=None, alias="dataSets")
    description: str | None = None
    embed_data_apps: int | None = Field(default=None, alias="embedDataApps")
    embed_pages: int | None = Field(default=None, alias="embedPages")
    execution_end_time: int | None = Field(default=None, alias="executionEndTime")
    execution_estimated_completion_time: int | None = Field(
        default=None, alias="executionEstimatedCompletionTime"
    )
    execution_start_time: int | None = Field(default=None, alias="executionStartTime")
    execution_status_description: str | None = Field(
        default=None, alias="executionStatusDescription"
    )
    execution_type: str | None = Field(default=None, alias="executionType")
    has_duplicate: bool = Field(default=False, alias="hasDuplicate")
    id: str | None = None
    invalid_card_subscribers: int | None = Field(
        default=None, alias="invalidCardSubscribers"
    )
    invalid_data_app_subscribers: int | None = Field(
        default=None, alias="invalidDataAppSubscribers"
    )
    invalid_data_app_view_subscribers: int | None = Field(
        default=None, alias="invalidDataAppViewSubscribers"
    )
    invalid_dataset_subscribers: int | None = Field(
        default=None, alias="invalidDatasetSubscribers"
    )
    invalid_page_subscribers: int | None = Field(
        default=None, alias="invalidPageSubscribers"
    )
    invalid_subscribers: int | None = Field(default=None, alias="invalidSubscribers")
    is_v2: bool = Field(default=False, alias="isV2")
    name: str | None = None
    pages: int | None = None
    refreshing: bool = False
    subscribers: int | None = None
    total_subscribers: int | None = Field(default=None, alias="totalSubscribers")


__all__ = ["PublicationResponse"]
