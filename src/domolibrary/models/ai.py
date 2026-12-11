"""Pydantic models for GET /api/ai/v1/settings responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class AiSettingsResponse(BaseModel):
    """Response model for GET /api/ai/v1/settings responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    connectors: dict = Field(default_factory=dict)
    general_settings: dict = Field(default_factory=dict, alias="generalSettings")
    providers: dict = Field(default_factory=dict)
    services: dict = Field(default_factory=dict)


__all__ = ["AiSettingsResponse"]
