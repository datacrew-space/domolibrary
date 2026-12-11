"""Pydantic models for GET /api/data/v1/accounts responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class AccountResponse(BaseModel):
    """Response model for GET /api/data/v1/accounts responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    account_id: int | None = Field(default=None, alias="accountId")
    account_template_authorization_id: str | None = Field(
        default=None, alias="accountTemplateAuthorizationId"
    )
    account_template_id: str | None = Field(default=None, alias="accountTemplateId")
    allow_external_use: bool = Field(default=False, alias="allowExternalUse")
    configurations: dict = Field(default_factory=dict)
    created_at: int | None = Field(default=None, alias="createdAt")
    created_by: int | None = Field(default=None, alias="createdBy")
    credentials_type: str | None = Field(default=None, alias="credentialsType")
    data_provider_type: str | None = Field(default=None, alias="dataProviderType")
    display_name: str | None = Field(default=None, alias="displayName")
    id: int | None = None
    modified_at: int | None = Field(default=None, alias="modifiedAt")
    modified_by: int | None = Field(default=None, alias="modifiedBy")
    name: str | None = None
    secret_id: str | None = Field(default=None, alias="secretId")
    secret_manager_account_id: str | None = Field(
        default=None, alias="secretManagerAccountId"
    )
    type: str | None = None
    user_id: int | None = Field(default=None, alias="userId")
    valid: bool = False
    validation_reason: str | None = Field(default=None, alias="validationReason")
    validation_status: str | None = Field(default=None, alias="validationStatus")
    validation_status_changed_at: int | None = Field(
        default=None, alias="validationStatusChangedAt"
    )


__all__ = ["AccountResponse"]
