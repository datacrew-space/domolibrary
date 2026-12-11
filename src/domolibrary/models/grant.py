"""Pydantic models for GET /api/authorization/v1/authorities responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class GrantResponse(BaseModel):
    """Response model for GET /api/authorization/v1/authorities responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    admin_level: bool = Field(default=False, alias="adminLevel")
    assignable_by_customer: bool = Field(default=False, alias="assignableByCustomer")
    authority: str | None = None
    authority_ui_group: str | None = Field(default=None, alias="authorityUIGroup")
    depends_on_authorities: list[str] = Field(
        default_factory=list, alias="dependsOnAuthorities"
    )
    depends_on_feature: list = Field(default_factory=list, alias="dependsOnFeature")
    description: str | None = None
    implicit_authorities: list[str] = Field(
        default_factory=list, alias="implicitAuthorities"
    )
    role_ids: list[int] = Field(default_factory=list, alias="roleIds")
    system_group: bool = Field(default=False, alias="systemGroup")
    title: str | None = None
    user_count: int | None = Field(default=None, alias="userCount")


__all__ = ["GrantResponse"]
