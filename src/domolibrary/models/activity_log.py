"""Pydantic models for GET /api/audit/v1/activity-log/types responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict


class ActivityLogTypeResponse(BaseModel):
    """Response model for GET /api/audit/v1/activity-log/types responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    translation: str | None = None
    type: str | None = None


__all__ = ["ActivityLogTypeResponse"]
