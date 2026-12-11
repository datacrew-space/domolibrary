"""Pydantic models for GET /api/codeengine/v2/packages responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class CodeEnginePackageResponse(BaseModel):
    """Response model for GET /api/codeengine/v2/packages responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    availability: str | None = None
    created_on: str | None = Field(default=None, alias="createdOn")
    description: str | None = None
    environment: str | None = None
    id: str | None = None
    language: str | None = None
    name: str | None = None
    owner: str | None = None
    package_source: str | None = Field(default=None, alias="packageSource")
    thumbnail: str | None = None
    updated_on: str | None = Field(default=None, alias="updatedOn")
    users: list = Field(default_factory=list)
    versions: list[dict] = Field(default_factory=list)


__all__ = ["CodeEnginePackageResponse"]
