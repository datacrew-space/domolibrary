"""Pydantic models for GET /api/appdb/v1/datastores responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class AppDbDatastoreResponse(BaseModel):
    """Response model for GET /api/appdb/v1/datastores responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    created_on: str | None = Field(default=None, alias="createdOn")
    customer: str | None = None
    datastore_id: int | None = None
    id: str | None = None
    name: str | None = None
    owner: int | None = None
    temporary: bool = False
    updated_by: int | None = Field(default=None, alias="updatedBy")
    updated_on: str | None = Field(default=None, alias="updatedOn")


__all__ = ["AppDbDatastoreResponse"]
