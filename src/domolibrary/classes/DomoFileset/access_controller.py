"""Fileset access control using the relationship system."""

from __future__ import annotations

__all__ = ["DomoFilesetAccessController"]

import warnings
from typing import Any

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from ...routes import filesets as fileset_routes
from ..subentity.Relationships import (
    DomoAccessRelationshipController,
    EntityType,
    Relationship,
    RelationshipType,
)


class DomoFilesetAccessController(DomoAccessRelationshipController):
    """Access controller for Domo filesets."""

    def __init__(self, auth: DomoAuth, parent):
        super().__init__(auth=auth, parent_object=parent)
        self.parent = parent
        self.relationships: list[Relationship] = []

    @classmethod
    def from_parent(cls, parent):
        return cls(auth=parent.auth, parent=parent)

    async def get_direct_relationships(self) -> list[Relationship]:
        """Get direct relationships for the fileset."""
        return await self.get_accesslist()

    async def create_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Create an access relationship for the fileset."""
        return await self.share(
            user_ids=(
                [int(target_entity_id)]
                if target_entity_type == EntityType.USER
                else None
            ),
            group_ids=(
                [int(target_entity_id)]
                if target_entity_type == EntityType.GROUP
                else None
            ),
            **kwargs,
        )

    async def remove_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Remove an access relationship for the fileset."""
        raise NotImplementedError(
            "Removing fileset access entries is not supported by the Domo API."
        )

    async def get_accesslist(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Relationship]:
        """Get access list for the fileset as relationships."""
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await fileset_routes.get_fileset_access(
            auth=self.auth,
            fileset_id=self.parent_id,
            context=context,
        )

        if return_raw:
            return res

        relationships: list[Relationship] = []
        access_entries: list[dict[str, Any]] = []

        if isinstance(res.response, dict):
            access_entries = res.response.get("fileSetAccess", [])

        for entry in access_entries:
            entity_id = entry.get("entityId")
            entity_type = entry.get("entityType")
            permission = entry.get("permission")
            if entity_id is None or not entity_type:
                continue
            relationships.append(
                Relationship(
                    from_entity_id=str(entity_id),
                    from_entity_type=(
                        EntityType.GROUP
                        if str(entity_type).upper() == "GROUP"
                        else EntityType.USER
                    ),
                    to_entity_id=str(self.parent_id),
                    to_entity_type=EntityType.DATASET,  # FILESET not in EntityType enum
                    relationship_type=self._map_permission(permission),
                    metadata=entry,
                )
            )

        self.relationships = relationships
        self.invalidate_cache()
        return relationships

    async def get_owners(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Relationship]:
        """Get owner relationships for the fileset."""
        if not self.relationships:
            await self.get_accesslist(context=context, **context_kwargs)

        return [
            rel
            for rel in self.relationships
            if rel.relationship_type == RelationshipType.HAS_ACCESS_OWNER
        ]

    async def transfer_owner(
        self,
        user_id: int,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """TRANSFER ownership of the fileset to `user_id`.

        This is not an "add". It calls `transfer_fileset_ownership`, which moves
        the fileset's `owner` — and `remove_owners` raises NotImplementedError,
        so there is no undo through this library.

        ⚠️ **The access list will not show you that this happened.** Verified on
        a test instance 2026-08-31 with a throwaway fileset: after the call the
        fileset's scalar `owner` had moved from the caller to `user_id`, but
        `get_fileset_access` listed BOTH principals with permission OWNER. Read
        back `get_fileset_by_id(...).response["owner"]`, not the access list, to
        see who owns it now — checking the ACL makes a transfer look additive.

        Named `add_owners` until it was renamed; `add_owners` remains as a
        deprecated alias. The old name shared a spelling with
        `DomoCardAccessController.add_owners` and
        `DomoPageAccessController.add_owners`, which really are additive, so the
        same call read as safe on three controllers and was destructive on one.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await fileset_routes.transfer_fileset_ownership(
            auth=self.auth,
            fileset_id=self.parent_id,
            user_id=user_id,
            context=context,
        )

        # Invalidate cache so next access fetches fresh data
        self.invalidate_cache()
        return res.is_success

    async def add_owners(
        self,
        user_id: int,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Deprecated alias for `transfer_owner` — which TRANSFERS, not adds."""
        warnings.warn(
            "DomoFilesetAccessController.add_owners is deprecated; use "
            "transfer_owner instead. It TRANSFERS ownership — the current owner "
            "is displaced and there is no undo (remove_owners raises "
            "NotImplementedError).",
            DeprecationWarning,
            stacklevel=2,
        )
        return await self.transfer_owner(
            user_id=user_id, context=context, **context_kwargs
        )

    async def remove_owners(
        self,
        **_kwargs,
    ) -> bool:
        """Remove owners from the fileset."""
        raise NotImplementedError(
            "Removing fileset owners is not supported by the Domo API."
        )

    async def share(
        self,
        user_ids: list[int] | None = None,
        group_ids: list[int] | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Share the fileset with users or groups (READ access only).

        Note: The Domo fileset API only supports 'READ' as a non-owner permission.
        Owner permission cannot be modified via the access endpoint.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        access_entries = []
        for uid in user_ids or []:
            access_entries.append(
                {"entityId": uid, "entityType": "USER", "permission": "READ"}
            )
        for gid in group_ids or []:
            access_entries.append(
                {"entityId": gid, "entityType": "GROUP", "permission": "READ"}
            )

        if not access_entries:
            raise ValueError("Must provide user_ids or group_ids to share fileset")

        body = {"fileSetAccess": access_entries}

        res = await fileset_routes.share_fileset(
            auth=self.auth,
            fileset_id=self.parent_id,
            body=body,
            context=context,
        )

        # Invalidate cache so next access fetches fresh data
        self.invalidate_cache()
        return res.is_success

    async def get_stats(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict | Any:
        """Get file type counts and index status for the fileset."""
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await fileset_routes.get_fileset_stats(
            auth=self.auth,
            fileset_id=self.parent_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @staticmethod
    def _map_permission(permission: str | None) -> RelationshipType:
        if not permission:
            return RelationshipType.HAS_ACCESS_VIEWER

        normalized = permission.upper()
        mapping = {
            "OWNER": RelationshipType.HAS_ACCESS_OWNER,
            "READ": RelationshipType.HAS_ACCESS_VIEWER,
        }
        return mapping.get(normalized, RelationshipType.HAS_ACCESS_VIEWER)
