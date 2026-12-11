"""Tests for DomoEntity dispatch registry (__init_subclass__, dispatch_get_by_id)."""

import pytest
from dataclasses import dataclass
from typing import ClassVar

from domolibrary.base.entities import DomoEntity, DomoEntity_w_Lineage


# ---------------------------------------------------------------------------
# Test fixtures: lightweight subclasses that don't require real auth/API
# ---------------------------------------------------------------------------


@dataclass
class _FakeEntity(DomoEntity):
    """Concrete entity for testing dispatch registration."""

    entity_type: ClassVar[str] = "FAKE_ENTITY"
    has_lineage: ClassVar[bool] = False

    @classmethod
    def from_dict(cls, auth, obj):
        return cls(auth=auth, id=obj.get("id", ""), raw=obj)

    @classmethod
    async def get_by_id(cls, auth, id, **kwargs):
        return cls(auth=auth, id=id, raw={})

    @classmethod
    async def get_entity_by_id(cls, auth, entity_id, **kwargs):
        return await cls.get_by_id(auth=auth, id=entity_id)

    @property
    def display_url(self):
        return f"https://test.domo.com/fake/{self.id}"


@dataclass
class _FakeLineageEntity(DomoEntity_w_Lineage):
    """Concrete entity with lineage for testing dispatch registration."""

    entity_type: ClassVar[str] = "FAKE_LINEAGE_ENTITY"
    name: str = "test"

    @classmethod
    def from_dict(cls, auth, obj):
        return cls(auth=auth, id=obj.get("id", ""), raw=obj, name=obj.get("name", ""))

    @classmethod
    async def get_by_id(cls, auth, id, **kwargs):
        return cls(auth=auth, id=id, raw={}, name="fetched")

    @classmethod
    async def get_entity_by_id(cls, auth, entity_id, **kwargs):
        return await cls.get_by_id(auth=auth, id=entity_id)

    @property
    def display_url(self):
        return f"https://test.domo.com/lineage-fake/{self.id}"


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestDispatchRegistry:
    """Tests for the entity dispatch registry populated by __init_subclass__."""

    def test_subclass_with_entity_type_registered(self):
        """Subclass with entity_type set is auto-registered in dispatch registry."""
        assert "FAKE_ENTITY" in DomoEntity._entity_dispatch_registry
        assert DomoEntity._entity_dispatch_registry["FAKE_ENTITY"] is _FakeEntity

    def test_subclass_with_lineage_registered(self):
        """Subclass with has_lineage=True is also registered in dispatch registry."""
        assert "FAKE_LINEAGE_ENTITY" in DomoEntity._entity_dispatch_registry
        assert (
            DomoEntity._entity_dispatch_registry["FAKE_LINEAGE_ENTITY"]
            is _FakeLineageEntity
        )

    def test_entity_type_accessible_on_instance(self):
        """ClassVar entity_type is accessible on instances (not just the class)."""
        fake_auth = type("FakeAuth", (), {"domo_instance": "test"})()
        entity = _FakeEntity(auth=fake_auth, id="123", raw={})
        assert entity.entity_type == "FAKE_ENTITY"

    def test_lineage_entity_type_accessible_on_instance(self):
        """ClassVar entity_type is accessible on lineage entity instances."""
        fake_auth = type("FakeAuth", (), {"domo_instance": "test"})()
        entity = _FakeLineageEntity(auth=fake_auth, id="456", raw={}, name="test")
        assert entity.entity_type == "FAKE_LINEAGE_ENTITY"

    def test_domoentity_itself_not_registered(self):
        """DomoEntity base class (empty entity_type) is NOT in the dispatch registry."""
        assert "" not in DomoEntity._entity_dispatch_registry

    def test_intermediate_base_skipped(self):
        """Intermediate base that doesn't override entity_type is skipped."""

        @dataclass
        class _IntermediateBase(_FakeEntity):
            """Overrides nothing — should be skipped by __init_subclass__."""

        # _IntermediateBase has the same entity_type as _FakeEntity
        # so it should NOT create a new registry entry
        assert DomoEntity._entity_dispatch_registry["FAKE_ENTITY"] is _FakeEntity

    def test_first_wins_registration(self):
        """First class with a given entity_type wins; subsequent classes are skipped."""

        @dataclass
        class _DuplicateEntity(DomoEntity):
            """Tries to register FAKE_ENTITY again — should be skipped."""

            entity_type: ClassVar[str] = "FAKE_ENTITY"
            has_lineage: ClassVar[bool] = False

            @classmethod
            def from_dict(cls, auth, obj):
                return cls(auth=auth, id=obj.get("id", ""), raw=obj)

            @classmethod
            async def get_by_id(cls, auth, id, **kwargs):
                return cls(auth=auth, id=id, raw={})

            @classmethod
            async def get_entity_by_id(cls, auth, entity_id, **kwargs):
                return await cls.get_by_id(auth=auth, id=entity_id)

            @property
            def display_url(self):
                return ""

        # Original _FakeEntity should still be the registered class
        assert DomoEntity._entity_dispatch_registry["FAKE_ENTITY"] is _FakeEntity

    @pytest.mark.asyncio
    async def test_dispatch_get_by_id_routes_correctly(self):
        """dispatch_get_by_id routes to the correct subclass."""
        fake_auth = type("FakeAuth", (), {"domo_instance": "test"})()

        result = await DomoEntity.dispatch_get_by_id(
            auth=fake_auth,
            entity_type="FAKE_ENTITY",
            entity_id="test-123",
        )
        assert isinstance(result, _FakeEntity)
        assert result.id == "test-123"

    @pytest.mark.asyncio
    async def test_dispatch_get_by_id_unknown_type_raises(self):
        """dispatch_get_by_id raises ValueError for unknown entity_type."""
        fake_auth = type("FakeAuth", (), {"domo_instance": "test"})()

        with pytest.raises(
            ValueError, match="No class registered for entity_type='UNKNOWN_TYPE'"
        ):
            await DomoEntity.dispatch_get_by_id(
                auth=fake_auth,
                entity_type="UNKNOWN_TYPE",
                entity_id="test-123",
            )

    @pytest.mark.asyncio
    async def test_dispatch_get_by_id_error_lists_registered_types(self):
        """Error message from dispatch_get_by_id lists all registered types."""
        fake_auth = type("FakeAuth", (), {"domo_instance": "test"})()

        with pytest.raises(ValueError, match="Registered types:") as exc_info:
            await DomoEntity.dispatch_get_by_id(
                auth=fake_auth,
                entity_type="NONEXISTENT",
                entity_id="test",
            )

        # The error should contain at least the types we registered
        error_msg = str(exc_info.value)
        assert "FAKE_ENTITY" in error_msg

    def test_has_lineage_false_on_domoentity(self):
        """DomoEntity has has_lineage=False by default."""
        assert DomoEntity.has_lineage is False

    def test_has_lineage_true_on_lineage_entity(self):
        """DomoEntity_w_Lineage has has_lineage=True."""
        assert DomoEntity_w_Lineage.has_lineage is True

    def test_has_lineage_inherited_by_subclass(self):
        """Subclass inherits has_lineage from its parent."""
        assert _FakeEntity.has_lineage is False
        assert _FakeLineageEntity.has_lineage is True

    def test_registry_is_inspectable(self):
        """_entity_dispatch_registry is a dict and can be inspected."""
        registry = DomoEntity._entity_dispatch_registry
        assert isinstance(registry, dict)
        # Should contain at least our test entities plus real ones
        assert len(registry) > 0
