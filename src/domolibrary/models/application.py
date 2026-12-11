"""Pydantic models for GET /api/executor/v1/applications responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class ApplicationResponse(BaseModel):
    """Response model for GET /api/executor/v1/applications responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    application_id: str | None = Field(default=None, alias="applicationId")
    authorities: list[str] = Field(default_factory=list)
    created: int | None = None
    customer_id: str | None = Field(default=None, alias="customerId")
    description: str | None = None
    execution_class: str | None = Field(default=None, alias="executionClass")
    image_location: str | None = Field(default=None, alias="imageLocation")
    internal_authorities: list[str] = Field(
        default_factory=list, alias="internalAuthorities"
    )
    k8s: bool = False
    name: str | None = None
    resources: dict = Field(default_factory=dict)
    strict_validation: bool = Field(default=False, alias="strictValidation")
    updated: int | None = None
    verify_ownership: bool = Field(default=False, alias="verifyOwnership")
    version: str | None = None


__all__ = ["ApplicationResponse"]
