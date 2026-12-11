from __future__ import annotations

import contextlib
import datetime as dt
import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoManager
from ...client import response as rgd
from ...client.context import RouteContext
from ...routes import workflows as workflow_routes
from ...utils.convert import convert_string_to_datetime
from .design import DomoWorkflow_Design

__all__ = ["DomoWorkflow_Version", "DomoWorkflow_Versions"]


@dataclass(kw_only=True)
class DomoWorkflow_Version(DomoWorkflow_Design):
    """A workflow version that merges semver metadata with design behavior.

    Attributes:
        model_id: Parent workflow model UUID.
        version: Semver string, e.g. "1.0.0".
        owner_id: User ID of the version owner.
        created_by: User ID who created this version.
        created_dt: Creation timestamp.
        updated_by: User ID who last updated this version.
        updated_dt: Last-update timestamp.
        parent: Optional parent DomoWorkflow reference.
        raw: Raw version API response dict.
    """

    model_id: str = ""
    version: str = ""
    owner_id: str | None = None
    created_by: str | None = None
    created_dt: dt.datetime | None = None
    updated_by: str | None = None
    updated_dt: dt.datetime | None = None
    active: bool | None = None
    deployed_on: dt.datetime | None = None
    saved_json: str | None = None
    parent: Any | None = field(default=None, repr=False)
    raw: dict = field(default_factory=dict, repr=False)  # v1/v2 version payload

    # -----------------------------------------------------------------------
    # Factory
    # -----------------------------------------------------------------------

    @classmethod
    def from_dict(
        cls,
        obj: dict[str, Any],
        parent: Any | None = None,  # DomoWorkflow — avoid circular import
    ) -> DomoWorkflow_Version:
        """Build a version from a workflow version API payload.

        Args:
            obj: Raw version dict (``savedJson`` is parsed when well-formed).
            parent: Optional parent ``DomoWorkflow``.

        Returns:
            The populated version; the design is empty when ``savedJson`` is
            missing or malformed.
        """
        saved_json_str = obj.get("savedJson")
        design = DomoWorkflow_Design.empty()
        if saved_json_str:
            # Malformed savedJson — keep definition as None
            with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError):
                design = DomoWorkflow_Design.from_raw(json.loads(saved_json_str))

        return cls(
            schema_version=design.schema_version,
            tiles=design.tiles,
            edges=design.edges,
            layouts=design.layouts,
            inputs=design.inputs,
            outputs=design.outputs,
            model_id=obj.get("modelId", ""),
            version=obj.get("version", ""),
            owner_id=obj.get("owner"),
            created_by=obj.get("createdBy"),
            created_dt=convert_string_to_datetime(obj.get("createdOn")),
            updated_by=obj.get("updatedBy"),
            updated_dt=convert_string_to_datetime(obj.get("updatedOn")),
            active=obj.get("active"),
            deployed_on=convert_string_to_datetime(obj.get("deployedOn")),
            saved_json=saved_json_str,
            parent=parent,
            raw=obj,
        )

    @property
    def is_deployed(self) -> bool:
        """Return True when the workflow version appears to be deployed/active."""
        return bool(self.active) or self.deployed_on is not None

    def validate_definition(
        self,
        *,
        require_true_false_labels: bool = True,
        logic_tile_types: tuple[str, ...] = ("conditionalGatewayNode",),
        allow_dangling_tile_types: tuple[str, ...] = ("endNode",),
    ) -> tuple[bool, list[str]]:
        """Validate this version's design topology and branching rules."""
        if not self.tiles:
            return False, [f"missing definition for workflow version '{self.version}'"]

        errors: list[str] = []
        if require_true_false_labels:
            try:
                self.validate_boolean_conditionals(required_labels=("True", "False"))
            except ValueError as exc:
                errors.append(str(exc))

        errors.extend(
            self.get_connection_validation_errors(
                logic_tile_types=logic_tile_types,
                allow_dangling_tile_types=allow_dangling_tile_types,
                required_logic_outputs=2,
            )
        )
        return len(errors) == 0, errors

    async def validate_with_domo(
        self,
        *,
        auth: DomoAuth | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Validate this version's design with Domo's official validator API."""
        if not self.tiles:
            raise ValueError(f"missing design for workflow version '{self.version}'")

        resolved_auth = auth or getattr(self.parent, "auth", None)
        if resolved_auth is None:
            raise ValueError("auth is required when version parent has no auth")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await workflow_routes.validate_workflow_model(
            auth=resolved_auth,
            body=DomoWorkflow_Design.to_dict(self),
            context=context,
        )

    async def release(
        self,
        *,
        auth: DomoAuth | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Release (deploy/activate) this specific workflow version."""
        resolved_auth = auth or getattr(self.parent, "auth", None)
        if resolved_auth is None:
            raise ValueError("auth is required when version parent has no auth")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await workflow_routes.release_workflow_version(
            auth=resolved_auth,
            model_id=self.model_id,
            version=self.version,
            context=context,
        )

    async def get_trigger_form(
        self,
        *,
        auth: DomoAuth | None = None,
        trigger_id: str | None = None,
        deployment_id: str | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the trigger form of this workflow version.

        Args:
            auth: Session to use; defaults to the parent workflow's auth.
            trigger_id: Optional trigger to render the form for.
            deployment_id: Optional deployment to render the form for.
            return_raw: If True, return the response without raising on failure.
            debug_api: If True, enable API debug output.
            session: Optional shared HTTP client.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.

        Raises:
            ValueError: If no auth is given and the version has no parent auth.
            Workflow_GET_Error: If the response is not successful and
                ``return_raw`` is False.
        """
        resolved_auth = auth or getattr(self.parent, "auth", None)
        if resolved_auth is None:
            raise ValueError("auth is required when version parent has no auth")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await workflow_routes.get_workflow_trigger_form(
            auth=resolved_auth,
            model_id=self.model_id,
            version=self.version,
            trigger_id=trigger_id,
            deployment_id=deployment_id,
            return_raw=return_raw,
            context=context,
        )

    async def get_definition(
        self,
        *,
        auth: DomoAuth | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the v2 definition of this workflow version.

        Args:
            auth: Session to use; defaults to the parent workflow's auth.
            return_raw: If True, return the response without raising on failure.
            debug_api: If True, enable API debug output.
            session: Optional shared HTTP client.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.

        Raises:
            ValueError: If no auth is given and the version has no parent auth.
            Workflow_GET_Error: If the response is not successful and
                ``return_raw`` is False.
        """
        resolved_auth = auth or getattr(self.parent, "auth", None)
        if resolved_auth is None:
            raise ValueError("auth is required when version parent has no auth")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await workflow_routes.get_workflow_version_definition(
            auth=resolved_auth,
            workflow_id=self.model_id,
            version_number=self.version,
            return_raw=return_raw,
            context=context,
        )

    # -----------------------------------------------------------------------
    # Serialisation
    # -----------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the API shape (suitable for PUT /versions/{version})."""
        payload: dict[str, Any] = {
            "modelId": self.model_id,
            "version": self.version,
            "owner": self.owner_id,
            "createdBy": self.created_by,
            "createdOn": self.created_dt.isoformat() if self.created_dt else None,
            "updatedBy": self.updated_by,
            "updatedOn": self.updated_dt.isoformat() if self.updated_dt else None,
            "active": self.active,
            "deployedOn": self.deployed_on.isoformat() if self.deployed_on else None,
        }
        payload["savedJson"] = json.dumps(super().to_dict())
        return payload


@dataclass
class DomoWorkflow_Versions(DomoManager):
    """Manager for loading workflow versions where each version is a design object."""

    model_id: str
    parent: Any | None = field(default=None, repr=False)
    items: list[DomoWorkflow_Version] | None = None
    current_version: DomoWorkflow_Version | None = None

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoWorkflow_Version]:
        """List all versions for a workflow model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await workflow_routes.list_workflow_versions(
            auth=self.auth,
            model_id=self.model_id,
            context=context,
        )

        versions_raw = res.response if res.is_success else []
        self.items = [
            DomoWorkflow_Version.from_dict(v, parent=self.parent)
            for v in (versions_raw or [])
        ]
        return self.items

    async def get_by_version(
        self,
        version: str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoWorkflow_Version | None:
        """Fetch one specific version for this workflow model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await workflow_routes.get_workflow(
            auth=self.auth,
            model_id=self.model_id,
            version_id=version,
            context=context,
        )

        if not res.is_success:
            return None

        self.current_version = DomoWorkflow_Version.from_dict(
            res.response,
            parent=self.parent,
        )
        return self.current_version
