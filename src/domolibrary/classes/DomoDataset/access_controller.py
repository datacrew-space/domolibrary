"""Dataset access control using the relationship system."""

from __future__ import annotations

__all__ = [
    "DomoDatasetAccessController",
    "ShareDataset_UnsupportedAccessLevel",
]

from typing import Any

from ...auth.base import DomoAuth
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...routes.dataset import sharing as dataset_routes_sharing
from ...routes.dataset.sharing import ShareDataset_AccessLevelEnum
from ..subentity.Relationships import (
    DomoAccessRelationshipController,
    EntityType,
    Relationship,
    RelationshipType,
)


class ShareDataset_UnsupportedAccessLevel(ClassError):
    """Raised when a caller asks for a dataset access level Domo cannot grant.

    Domo's dataset share API has exactly three levels — CO_OWNER, CAN_EDIT and
    CAN_SHARE (`routes/dataset/sharing.py:ShareDataset_AccessLevelEnum`). There
    is no read-only dataset share.

    Refusing here is deliberate. This mapping used to resolve the read-only
    relationship types (and its fallback) UP to CAN_SHARE, so asking for
    "viewer" silently granted the recipient the right to re-share the dataset to
    anyone. `RelationshipType.default` is HAS_ACCESS_VIEWER, so the default path
    escalated too. Verified live against a test instance on 2026-08-31: a
    HAS_ACCESS_VIEWER grant landed as `"accessLevel": "CAN_SHARE"`.

    A privilege grant must never be quietly widened to fit the API. Name the
    levels the entity actually supports and let the caller choose.
    """

    def __init__(
        self,
        relationship_type: RelationshipType,
        supported: list[str] | None = None,
        cls_instance: Any = None,
    ):
        self.relationship_type = relationship_type
        self.supported = supported or []
        message = (
            f"cannot grant dataset access for relationship_type "
            f"{relationship_type.name}: Domo datasets have no equivalent level. "
            f"Supported levels are {', '.join(self.supported)} — pass one "
            f"explicitly (Domo has no read-only dataset share). Widening the "
            f"request to CAN_SHARE would grant re-share rights."
        )
        super().__init__(cls_instance=cls_instance, message=message)


class DomoDatasetAccessController(DomoAccessRelationshipController):
    """Access controller for Domo datasets."""

    def __init__(self, auth: DomoAuth, parent):
        super().__init__(auth=auth, parent_object=parent)
        self.parent = parent
        self.relationships: list[Relationship] = []

    @classmethod
    def from_parent(cls, parent):
        return cls(auth=parent.auth, parent=parent)

    async def get_direct_relationships(self) -> list[Relationship]:
        """Get direct relationships for the dataset."""
        return await self.get_accesslist()

    async def create_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Create an access relationship for the dataset."""
        access_level = self._map_relationship_to_dataset_access(relationship_type)
        return await self.share(
            user_ids=(
                [target_entity_id] if target_entity_type == EntityType.USER else None
            ),
            group_ids=(
                [target_entity_id] if target_entity_type == EntityType.GROUP else None
            ),
            access_level=access_level,
            **kwargs,
        )

    async def remove_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Remove an access relationship for the dataset."""
        raise NotImplementedError(
            "Removing dataset share relationships is not supported by current routes."
        )

    async def get_accesslist(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Relationship]:
        """Get access list for the dataset as relationships."""
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await dataset_routes_sharing.get_permissions(
            auth=self.auth,
            dataset_id=self.parent_id,
            context=context,
        )

        if return_raw:
            return res

        relationships: list[Relationship] = []
        permissions: list[dict[str, Any]] = []

        if isinstance(res.response, dict):
            if isinstance(res.response.get("permissions"), list):
                permissions = res.response.get("permissions", [])
            elif isinstance(res.response.get("accessList"), list):
                permissions = res.response.get("accessList", [])
            elif isinstance(res.response.get("accessList"), dict):
                permissions = res.response.get("accessList", {}).get("permissions", [])
        elif isinstance(res.response, list):
            permissions = res.response

        for perm in permissions:
            entity_id = perm.get("id") or perm.get("entityId")
            entity_type = perm.get("type") or perm.get("entityType")
            access_level = perm.get("accessLevel") or perm.get("access")
            if not entity_id or not entity_type:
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
                    to_entity_type=EntityType.DATASET,
                    relationship_type=self._map_access_level(access_level),
                    metadata=perm,
                )
            )

        owner = getattr(self.parent, "owner", None)
        if isinstance(owner, dict) and owner.get("id"):
            relationships.append(
                Relationship(
                    from_entity_id=str(owner.get("id")),
                    from_entity_type=EntityType.USER,
                    to_entity_id=str(self.parent_id),
                    to_entity_type=EntityType.DATASET,
                    relationship_type=RelationshipType.HAS_ACCESS_OWNER,
                    metadata={"is_owner": True, **owner},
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
        """Get owner relationships for the dataset."""
        if not self.relationships:
            await self.get_accesslist(context=context, **context_kwargs)

        return [
            rel
            for rel in self.relationships
            if rel.relationship_type == RelationshipType.HAS_ACCESS_OWNER
        ]

    async def add_owners(
        self,
        domo_users: list[Any] | None = None,
        domo_groups: list[Any] | None = None,
        user_ids: list[str | int] | None = None,
        group_ids: list[str | int] | None = None,
        is_send_email: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Add owners to the dataset."""
        return await self.share(
            domo_users=domo_users,
            domo_groups=domo_groups,
            user_ids=user_ids,
            group_ids=group_ids,
            access_level=ShareDataset_AccessLevelEnum.CO_OWNER,
            is_send_email=is_send_email,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def remove_owners(
        self,
        domo_users: list[Any] | None = None,
        domo_groups: list[Any] | None = None,
        user_ids: list[str | int] | None = None,
        group_ids: list[str | int] | None = None,
        **_kwargs,
    ) -> bool:
        """Remove owners from the dataset."""
        raise NotImplementedError(
            "Removing dataset owners is not supported by current routes."
        )

    async def share(
        self,
        domo_users: list[Any] | None = None,
        domo_groups: list[Any] | None = None,
        user_ids: list[str | int] | None = None,
        group_ids: list[str | int] | None = None,
        access_level: ShareDataset_AccessLevelEnum = ShareDataset_AccessLevelEnum.CAN_SHARE,
        is_send_email: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Share the dataset with users or groups."""
        context = RouteContext.build_context(context=context, **context_kwargs)

        user_ids = self._collect_ids(domo_users, user_ids)
        group_ids = self._collect_ids(domo_groups, group_ids)

        permissions = [
            {"type": "USER", "id": str(uid), "accessLevel": access_level.value}
            for uid in user_ids
        ] + [
            {"type": "GROUP", "id": str(gid), "accessLevel": access_level.value}
            for gid in group_ids
        ]

        if not permissions:
            raise ValueError("Must provide user or group identifiers to share dataset")

        body = {"permissions": permissions, "sendEmail": is_send_email}

        res = await dataset_routes_sharing.share_dataset(
            auth=self.auth,
            dataset_id=self.parent_id,
            body=body,
            context=context,
        )

        return res if return_raw else res.is_success

    @staticmethod
    def _collect_ids(
        entities: list[Any] | None, ids: list[str | int] | None
    ) -> list[str]:
        ids = list(ids or [])
        if entities:
            for entity in entities:
                entity_id = getattr(entity, "id", None)
                if entity_id is None and isinstance(entity, dict):
                    entity_id = entity.get("id")
                if entity_id is not None:
                    ids.append(str(entity_id))
        return [str(entity_id) for entity_id in ids]

    @staticmethod
    def _map_access_level(access_level: str | None) -> RelationshipType:
        if not access_level:
            return RelationshipType.HAS_ACCESS_VIEWER

        normalized = access_level.upper()
        mapping = {
            "CO_OWNER": RelationshipType.HAS_ACCESS_OWNER,
            "OWNER": RelationshipType.HAS_ACCESS_OWNER,
            "CAN_EDIT": RelationshipType.HAS_ACCESS_EDITOR,
            "CAN_SHARE": RelationshipType.HAS_ACCESS_ADMIN,
            "CAN_VIEW": RelationshipType.HAS_ACCESS_VIEWER,
            "VIEWER": RelationshipType.HAS_ACCESS_VIEWER,
            "READ": RelationshipType.HAS_ACCESS_VIEWER,
            "WRITE": RelationshipType.HAS_ACCESS_EDITOR,
        }
        return mapping.get(normalized, RelationshipType.HAS_ACCESS_VIEWER)

    @staticmethod
    def _map_relationship_to_dataset_access(
        relationship_type: RelationshipType,
    ) -> ShareDataset_AccessLevelEnum:
        """Map a RelationshipType to a Domo dataset access level, or refuse.

        Domo datasets support exactly three share levels: CO_OWNER, CAN_EDIT and
        CAN_SHARE. Relationship types with no honest equivalent raise
        `ShareDataset_UnsupportedAccessLevel` rather than being upgraded.

        Previously HAS_ACCESS_VIEWER, HAS_ACCESS_CONTRIBUTOR and the fallback
        all resolved to CAN_SHARE, so a read-only request granted re-share
        rights.
        """
        mapping = {
            RelationshipType.HAS_ACCESS_OWNER: ShareDataset_AccessLevelEnum.CO_OWNER,
            RelationshipType.HAS_ACCESS_ADMIN: ShareDataset_AccessLevelEnum.CAN_SHARE,
            RelationshipType.HAS_ACCESS_EDITOR: ShareDataset_AccessLevelEnum.CAN_EDIT,
        }

        access_level = mapping.get(relationship_type)
        if access_level is None:
            raise ShareDataset_UnsupportedAccessLevel(
                relationship_type=relationship_type,
                supported=[level.value for level in ShareDataset_AccessLevelEnum],
            )

        return access_level
