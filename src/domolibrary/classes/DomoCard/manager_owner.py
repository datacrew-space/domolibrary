"""Owner manager for DomoCard."""

from __future__ import annotations

__all__ = ["DomoCard_OwnerManager"]

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import httpx

from ...auth import DomoAuth
from ...client.context import RouteContext
from ...routes import card as card_routes
from ..subentity.Relationships import (
    DomoRelationshipController,
    EntityType,
    Relationship,
    RelationshipType,
)

if TYPE_CHECKING:
    from .card_default import DomoCard_Default


@dataclass
class DomoCard_OwnerManager(DomoRelationshipController):
    """Manager for owners associated with a DomoCard."""

    auth: DomoAuth | None = field(repr=False, default=None)
    parent: DomoCard_Default | None = field(repr=False, default=None)
    owners: list[Any] = field(default_factory=list)

    @classmethod
    def from_parent(cls, auth: DomoAuth, parent: DomoCard_Default):
        return cls(auth=auth, parent=parent)

    async def get_direct_relationships(self) -> list[Relationship]:
        """Get owner relationships for this card."""
        if not self.parent.Access:
            from .access_controller import DomoCardAccessController

            self.parent.Access = DomoCardAccessController.from_parent(
                parent=self.parent
            )

        return await self.parent.Access.get_owners()

    async def create_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Create an owner relationship for this card."""
        if relationship_type != RelationshipType.HAS_ACCESS_OWNER:
            raise ValueError(
                "Only owner relationships are supported by DomoCard_OwnerManager"
            )

        if target_entity_type == EntityType.USER:
            await self.add_owners([{"id": target_entity_id, "type": "USER"}], **kwargs)
            return True

        if target_entity_type == EntityType.GROUP:
            await self.add_owners([{"id": target_entity_id, "type": "GROUP"}], **kwargs)
            return True

        raise ValueError(f"Unsupported owner entity type: {target_entity_type}")

    async def remove_relationship(
        self,
        target_entity_id: str,
        target_entity_type: EntityType,
        relationship_type: RelationshipType,
        **kwargs,
    ) -> bool:
        """Remove an owner relationship for this card."""
        if relationship_type != RelationshipType.HAS_ACCESS_OWNER:
            raise ValueError(
                "Only owner relationships are supported by DomoCard_OwnerManager"
            )

        if target_entity_type == EntityType.USER:
            await self.remove_owners(
                [{"id": target_entity_id, "type": "USER"}], **kwargs
            )
            return True

        if target_entity_type == EntityType.GROUP:
            await self.remove_owners(
                [{"id": target_entity_id, "type": "GROUP"}], **kwargs
            )
            return True

        raise ValueError(f"Unsupported owner entity type: {target_entity_type}")

    def _normalize_owner(self, owner: Any) -> dict[str, str] | None:
        if owner is None:
            return None
        if isinstance(owner, dict):
            owner_id = owner.get("id") or owner.get("userId") or owner.get("groupId")
            owner_type = owner.get("type")
            if owner_id and owner_type:
                return {"id": str(owner_id), "type": owner_type}
            return None

        owner_id = getattr(owner, "id", None)
        owner_type = getattr(owner, "entity_type", None)
        if owner_id and owner_type:
            owner_type = str(owner_type).upper()
            if owner_type in {"USER", "GROUP"}:
                return {"id": str(owner_id), "type": owner_type}

        return None

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:  # Returns list[DomoUser|DomoGroup]
        """Get owners for this card."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        if not self.parent.Access:
            from .access_controller import DomoCardAccessController

            self.parent.Access = DomoCardAccessController.from_parent(
                parent=self.parent
            )

        owners = await self.parent.Access.get_owner_entities(
            is_suppress_errors=True,
            context=context,
        )

        self.owners = owners
        self.parent.owners = owners

        return owners

    async def add_owners(
        self,
        owners: list[Any],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Add owners (users or groups) to this card."""
        if not owners:
            raise ValueError("owners must be a non-empty list")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        existing_owners = await self.get(context=context)
        existing = [self._normalize_owner(owner) for owner in existing_owners]
        existing = [owner for owner in existing if owner]

        additions = [self._normalize_owner(owner) for owner in owners]
        additions = [owner for owner in additions if owner]

        if not additions:
            raise ValueError("owners did not contain valid user or group entries")

        combined = {f"{o['type']}:{o['id']}": o for o in existing}
        combined.update({f"{o['type']}:{o['id']}": o for o in additions})

        await card_routes.replace_card_owners(
            auth=self.auth,
            card_id=self.parent.id,
            owners=list(combined.values()),
            context=context,
        )

        return await self.get(context=context)

    async def remove_owners(
        self,
        owners: list[Any],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Remove owners (users or groups) from this card."""
        if not owners:
            raise ValueError("owners must be a non-empty list")

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        existing_owners = await self.get(context=context)
        existing = [self._normalize_owner(owner) for owner in existing_owners]
        existing = [owner for owner in existing if owner]

        removals = [self._normalize_owner(owner) for owner in owners]
        removals = [owner for owner in removals if owner]

        if not removals:
            raise ValueError("owners did not contain valid user or group entries")

        remove_keys = {f"{o['type']}:{o['id']}" for o in removals}
        updated = [
            owner
            for owner in existing
            if f"{owner['type']}:{owner['id']}" not in remove_keys
        ]

        if not updated:
            raise ValueError("Cannot remove all owners; owners would be empty")

        await card_routes.replace_card_owners(
            auth=self.auth,
            card_id=self.parent.id,
            owners=updated,
            context=context,
        )

        return await self.get(context=context)
