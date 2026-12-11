"""Pydantic models for Fileset API responses.

Based on actual API responses from a test instance.
"""

from pydantic import BaseModel, ConfigDict, Field


class FilesetResponse(BaseModel):
    """Response model for GET /api/files/v1/filesets/{id}.

    Tested against a test instance API on 2026-05-10.

    Note: API may return null for some string fields (description, connectorContext, etc.)
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: str
    name: str
    description: str | None = None  # API returns null sometimes
    ai_enabled: bool = Field(default=False, alias="aiEnabled")
    index_status: str | None = Field(default=None, alias="indexStatus")
    connector: str = "DOMO"
    created: str | None = None
    created_by: int | None = Field(default=None, alias="createdBy")
    updated: str | None = None
    updated_by: int | None = Field(default=None, alias="updatedBy")
    owner: str | None = None
    account_id: int | None = Field(default=None, alias="accountId")
    connector_context: str | None = Field(default=None, alias="connectorContext")
    permission: str | None = None
    size: int = 0
    file_count: int = Field(default=0, alias="fileCount")


__all__ = ["FilesetResponse"]
