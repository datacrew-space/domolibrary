"""Pydantic models for GET /api/content/v1/users responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class UserResponse(BaseModel):
    """Response model for GET /api/content/v1/users responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    accepted: bool = False
    active: bool = False
    anonymous: bool = False
    created: int | None = None
    display_name: str | None = Field(default=None, alias="displayName")
    email_address: str | None = Field(default=None, alias="emailAddress")
    id: int | None = None
    invitor_user_id: int | None = Field(default=None, alias="invitorUserId")
    modified: int | None = None
    pending: bool = False
    rights: int | None = None
    role: str | None = None
    role_id: int | None = Field(default=None, alias="roleId")
    system_user: bool = Field(default=False, alias="systemUser")
    time_zone: str | None = Field(default=None, alias="timeZone")
    user_name: str | None = Field(default=None, alias="userName")
    user_type: str | None = Field(default=None, alias="userType")


__all__ = ["UserResponse"]
