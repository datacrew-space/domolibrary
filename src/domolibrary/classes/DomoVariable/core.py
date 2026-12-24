"""DomoVariable — a Domo dashboard variable (a function template with variable=True).

Variables share Domo's Functions API with beast modes (folder "Functions
(Beast Modes and Variables)"). A variable IS a function template whose
``variable`` flag is true; it carries a name, a data type, and links to the
cards/datasets it is used on. On a page, a variable is surfaced through a
``VARIABLE`` layout slot that references a *variable control* (see
``DomoVariableControl``) — the control is the on-page widget, this is the
underlying definition.
"""

from __future__ import annotations

__all__ = ["DomoVariable", "DomoVariables"]

from dataclasses import dataclass
from typing import Any, ClassVar

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity, DomoManager
from ...client.context import RouteContext
from ...routes import beastmode as beastmode_routes


@dataclass
class DomoVariable(DomoEntity):
    """A Domo variable (function template with ``variable=True``).

    Usage:
        variables = await DomoVariables(auth=auth).search()
        v = await DomoVariable.get_by_id(auth=auth, id="100")
        print(v.name, v.data_type)
    """

    entity_type: ClassVar[str] = "VARIABLE"

    name: str = ""
    data_type: str = "STRING"
    is_global: bool = False
    locked: bool = False
    legacy_id: str = ""

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/datacenter/beastmodes"

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoVariable:
        """Build a DomoVariable from a functions/search or functions/template response."""
        return cls(
            auth=auth,
            id=str(obj.get("id", "")),
            raw=obj,
            name=obj.get("name", ""),
            data_type=obj.get("dataType", "STRING"),
            is_global=obj.get("global", False),
            locked=obj.get("locked", False),
            legacy_id=str(obj.get("legacyId", "")),
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoVariable:
        """Retrieve a single variable (function template) by id."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await beastmode_routes.get_beastmode_by_id(
            auth=auth, beastmode_id=str(id), context=context
        )
        return cls.from_dict(auth=auth, obj=res.response)

    @classmethod
    async def get_entity_by_id(
        cls, entity_id: str, auth: DomoAuth, **kwargs: Any
    ) -> DomoVariable:
        """Internal wrapper used by the base refresh() machinery."""
        return await cls.get_by_id(auth=auth, id=entity_id, **kwargs)


@dataclass
class DomoVariables(DomoManager):
    """Manager for searching and listing Domo variables.

    Usage:
        variables = await DomoVariables(auth=auth).get()
        named = await DomoVariables(auth=auth).search(name="Choose metric")
    """

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoVariable]:
        """Get every variable in the instance.

        To narrow the list by name or filters, use ``search``.

        Args:
            context: Optional RouteContext for request configuration.

        Returns:
            List of DomoVariable instances.
        """
        return await self.search(
            name=None, filters=None, context=context, **context_kwargs
        )

    async def search(
        self,
        name: str | None = None,
        filters: list[dict] | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoVariable]:
        """Search for variables across the instance.

        Args:
            name: Optional variable name to filter by.
            filters: Optional extra filter dictionaries.
            context: Optional RouteContext for request configuration.

        Returns:
            List of DomoVariable instances.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.search_variables(
            auth=self.auth,
            name=name,
            filters=filters,
            context=context,
        )

        if not res.is_success:
            return []

        return [DomoVariable.from_dict(auth=self.auth, obj=v) for v in res.response]
