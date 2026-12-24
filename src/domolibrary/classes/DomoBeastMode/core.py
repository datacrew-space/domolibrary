"""DomoBeastMode entity class.

A typed class for beast mode (calculated field) templates,
providing access to the formula definition, column references,
and metadata via the composition pattern (bm.Template.get()).
"""

from __future__ import annotations

__all__ = ["DomoBeastMode"]

import re
from dataclasses import dataclass, field
from typing import Any, ClassVar

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity, DomoSubEntity
from ...client.context import RouteContext
from ...client.response import ResponseGetData
from ...routes import beastmode as beastmode_routes
from ...routes.beastmode import BeastMode_CRUD_Error, BeastMode_Locked_Error
from .template_definition import BeastModeTemplate


@dataclass
class DomoBeastMode_TemplateManager(DomoSubEntity):
    """Subentity holding a beast mode's template definition.

    Built from its parent beast mode (``from_parent``); ``auth`` and ``parent_id``
    come from the parent. The ``Manager`` suffix is historical: ``get()`` returns
    this one facet's data, not a list of entities.

    Provides typed access to the beast mode's formula, column references,
    and metadata via the template API.

    Usage:
        await bm.Template.get(include_hidden=True)
        bm.Template.template              # BeastModeTemplate
        bm.Template.referenced_columns    # set[str]
    """

    template: BeastModeTemplate | None = field(default=None, repr=False)

    async def get(
        self,
        include_hidden: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> BeastModeTemplate:
        """Fetch the template definition for this beast mode.

        Args:
            include_hidden: Include hidden/internal calculations
            context: Optional RouteContext for request configuration

        Returns:
            BeastModeTemplate instance with typed access to all definition data.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.get_beastmode_by_id(
            auth=self.auth,
            beastmode_id=self.parent_id,
            include_hidden=include_hidden,
            context=context,
        )

        if res.is_success:
            self.template = BeastModeTemplate.from_dict(res.response)

        return self.template

    @property
    def referenced_columns(self) -> set[str]:
        """Columns referenced by this beast mode. Empty if template not loaded."""
        if not self.template:
            return set()
        return self.template.referenced_columns


@dataclass(eq=False)
class DomoBeastMode(DomoEntity):
    """A Domo dataset-level beast mode (reusable calculated field / template).

    This is the *governed, reusable* counterpart to a card-level inline formula
    (``kpi_builder.build_formula`` / ``DomoCard.create(measure_formula=...)``):
    a beast mode created here is persisted on the dataset, appears in Domo's
    beast-mode catalog, and can be referenced by name from many cards.

    Usage:
        bm = await DomoBeastMode.create(
            auth=auth, name="Net Income",
            expression="SUM(CASE WHEN `AccountType`='Revenue' THEN `Amount` "
                       "WHEN `AccountType`='Expenditures' THEN -`Amount` ELSE 0 END)",
            dataset_id=dataset_id, data_type="DECIMAL", aggregated=True,
        )
        await bm.Template.get(include_hidden=True)   # load full formula
        await bm.delete()
    """

    entity_type: ClassVar[str] = "BEASTMODE"

    name: str = ""
    locked: bool = False
    legacy_id: str = ""
    Template: DomoBeastMode_TemplateManager | None = field(default=None, repr=False)

    def __post_init__(self):
        if self.Template is None:
            self.Template = DomoBeastMode_TemplateManager.from_parent(self)

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/datacenter/beastmodes"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoBeastMode:
        """Create a DomoBeastMode from a search result or template API response."""
        bm = cls(
            auth=auth,
            id=str(obj.get("id", "")),
            raw=obj,
            name=obj.get("name", ""),
            locked=obj.get("locked", False),
            legacy_id=obj.get("legacyId", ""),
        )
        # If the response includes full template data, populate it
        if "expression" in obj:
            bm.Template.template = BeastModeTemplate.from_dict(obj)
        return bm

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoBeastMode:
        """Retrieve a beast mode template by id."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await beastmode_routes.get_beastmode_by_id(
            auth=auth, beastmode_id=str(id), context=context
        )
        return cls.from_dict(auth=auth, obj=res.response)

    @classmethod
    async def get_entity_by_id(
        cls, entity_id: str, auth: DomoAuth, **kwargs: Any
    ) -> DomoBeastMode:
        """Internal wrapper used by the base refresh() method."""
        return await cls.get_by_id(auth=auth, id=entity_id, **kwargs)

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        name: str,
        expression: str,
        dataset_id: str,
        *,
        data_type: str = "STRING",
        aggregated: bool = False,
        return_raw: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoBeastMode:
        """Create a reusable dataset-level beast mode and return it.

        Args:
            auth: DomoAuth instance.
            name: Display name of the beast mode.
            expression: Beast Mode SQL (columns in backticks).
            dataset_id: Dataset the beast mode is associated with.
            data_type: Result data type (e.g. ``"DECIMAL"``, ``"STRING"``).
            aggregated: Whether the expression aggregates (SUM/AVG/...).
            return_raw: Return the raw create response instead of a DomoBeastMode.
            context: Optional RouteContext.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await beastmode_routes.create_beastmode(
            auth=auth,
            name=name,
            expression=expression,
            dataset_id=dataset_id,
            data_type=data_type,
            aggregated=aggregated,
            return_raw=True,
            context=context,
        )
        if not res.is_success:
            raise BeastMode_CRUD_Error(operation="create", res=res)
        if return_raw:
            return res
        return cls.from_dict(auth=auth, obj=res.response)

    _LOCK_REJECTION_STATUSES: ClassVar[frozenset[int]] = frozenset({403, 409})
    _LOCKED_WORD: ClassVar[re.Pattern[str]] = re.compile(r"\blocked\b", re.IGNORECASE)

    @classmethod
    def _is_lock_rejection(cls, res: ResponseGetData) -> bool:
        """True when the server rejected a write because the beast mode is locked."""
        if res.status not in cls._LOCK_REJECTION_STATUSES:
            return False
        body = res.response
        message = body.get("message") if isinstance(body, dict) else body
        return bool(cls._LOCKED_WORD.search(str(message or "")))

    async def update(
        self,
        name: str | None = None,
        expression: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoBeastMode | ResponseGetData:
        """Update this beast mode's name and/or expression.

        Only fields that are not None are sent. After a successful PUT the beast
        mode is re-fetched, so the instance reflects server state even when the
        PUT response is sparse or empty.

        Raises:
            BeastMode_Locked_Error: This beast mode is locked (known locally, or
                the server rejected the update as locked).
            BeastMode_CRUD_Error: The update was rejected or no field was given.
        """
        entity_id = str(self.id)
        if self.locked:
            raise BeastMode_Locked_Error(operation="update", entity_id=entity_id)

        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await beastmode_routes.update_beastmode(
            auth=self.auth,
            beastmode_id=entity_id,
            name=name,
            expression=expression,
            return_raw=True,
            context=context,
        )

        if not res.is_success:
            if self._is_lock_rejection(res):
                raise BeastMode_Locked_Error(
                    operation="update", entity_id=entity_id, res=res
                )
            raise BeastMode_CRUD_Error(operation="update", entity_id=entity_id, res=res)

        if return_raw:
            return res

        fresh = await type(self).get_by_id(
            auth=self.auth, id=entity_id, context=context
        )
        self.name = fresh.name
        self.locked = fresh.locked
        self.legacy_id = fresh.legacy_id
        self.raw = fresh.raw
        self.Template.template = fresh.Template.template
        return self

    async def delete(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> Any:
        """Delete this beast mode."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        return await beastmode_routes.delete_beastmode(
            auth=self.auth, beastmode_id=str(self.id), context=context
        )

    async def set_locked(
        self,
        is_locked: bool,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Lock or unlock this beast mode."""
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.lock_beastmode(
            auth=self.auth,
            beastmode_id=str(self.id),
            is_locked=is_locked,
            context=context,
        )

        if return_raw:
            return res

        self.locked = is_locked
        return self

    async def lock(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Lock this beast mode."""
        return await self.set_locked(
            is_locked=True,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def unlock(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Unlock this beast mode."""
        return await self.set_locked(
            is_locked=False,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    def to_measure_ref(self, data_type: str = "DECIMAL") -> dict[str, Any]:
        """Return a card-builder ``measure_beastmode`` reference for this beast mode.

        Reference is by ``legacyId`` (not display name), so renaming the beast
        mode does not break the cards that use it. Pass the result to
        ``DomoCard.create(measure_beastmode=...)``.

        Requires ``legacy_id`` and the expression: create() populates both, or
        call ``await bm.Template.get()`` first to load the expression.
        """
        expression = ""
        if self.Template and self.Template.template:
            expression = self.Template.template.expression or ""
        elif isinstance(self.raw, dict):
            expression = self.raw.get("expression", "")
        return {
            "legacy_id": self.legacy_id,
            "template_id": int(self.id),
            "name": self.name,
            "expression": expression,
            "data_type": data_type,
        }
