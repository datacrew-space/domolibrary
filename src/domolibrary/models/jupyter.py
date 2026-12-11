"""Pydantic models for GET /api/jupyter/v1/settings responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class JupyterSettingsResponse(BaseModel):
    """Response model for GET /api/jupyter/v1/settings responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    current_user_instance_types: list[dict] = Field(
        default_factory=list, alias="currentUserInstanceTypes"
    )
    feature_flags: list[str] = Field(default_factory=list, alias="featureFlags")
    instance_types: list[dict] = Field(default_factory=list, alias="instanceTypes")
    is_enabled: bool = Field(default=False, alias="isEnabled")
    jupyter_kernels: list[dict] = Field(default_factory=list, alias="jupyterKernels")
    limits: list[dict] = Field(default_factory=list)
    locale: str | None = None
    maintenance: str | None = None
    time_zone: str | None = Field(default=None, alias="timeZone")
    user_access: str | None = Field(default=None, alias="userAccess")


__all__ = ["JupyterSettingsResponse"]
