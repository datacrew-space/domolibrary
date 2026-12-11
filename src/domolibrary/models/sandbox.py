"""Pydantic models for Domo Sandbox (version/v1) requests and responses.

``SandboxConfigResponse`` is based on actual API responses from a test instance
(2026-05-10). The request models mirror the Postman "Sandbox" folder examples; their field shapes rest on those
examples and are not verified against a live instance.
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class SandboxConfigResponse(BaseModel):
    """Response model for GET /api/instance/v1/sandbox/config responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    is_enabled: bool = False
    name: str | None = None


class SandboxRequestModel(BaseModel):
    """Base for sandbox request bodies: snake_case fields, camelCase on the wire."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_body(self) -> dict[str, Any]:
        """Serialize to the camelCase JSON body Domo expects."""
        return self.model_dump(by_alias=True, mode="json")


def _new_pusher_event_id() -> str:
    return str(uuid.uuid4())


class CommitCreate(SandboxRequestModel):
    """Body for POST /repositories/{id}/commitRequests."""

    summary: str
    hidden: bool = False
    pusher_event_id: str = Field(default_factory=_new_pusher_event_id)


class ContentMapping(SandboxRequestModel):
    """One entry of a promoteAndSeed ``mapping`` list."""

    mapping_id: str
    deploy_object_id: str
    repository_object_id: str
    content_type: str
    link: bool = False


class PromoteAndSeedRequest(SandboxRequestModel):
    """Body for POST /repositories/{id}/deployments/{deploymentId}/promoteAndSeed."""

    commit_id: str
    mapping: list[ContentMapping] = Field(default_factory=list)
    pusher_event_id: str = Field(default_factory=_new_pusher_event_id)
    approval_id: str = ""
    seeding_repo_name: str = ""


class RepositoryPermissionUpdate(SandboxRequestModel):
    """One permission change; the unused principal ID is sent as ``''``.

    ``update_repo_permissions`` wraps a list of these in
    ``{"repositoryPermissionUpdates": [...]}``.
    """

    user_id: str = ""
    group_id: str = ""
    permission: str


class InstanceAliasUpdate(SandboxRequestModel):
    """Body for POST /authorizations/aliases."""

    aliased_domain: str
    alias: str


__all__ = [
    "CommitCreate",
    "ContentMapping",
    "InstanceAliasUpdate",
    "PromoteAndSeedRequest",
    "RepositoryPermissionUpdate",
    "SandboxConfigResponse",
    "SandboxRequestModel",
]
