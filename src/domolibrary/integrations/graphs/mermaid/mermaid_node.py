"""MermaidNode — represents a node in a Mermaid diagram."""

from __future__ import annotations

__all__ = ["MermaidNode", "_resolve_entity_name"]

from dataclasses import dataclass
from typing import Any, ClassVar

from ....classes.subentity.lineage.graph import LineageNode
from ....classes.subentity.lineage.publish_models import Origin


def _resolve_entity_name(entity: Any) -> str:  # DomoEntity
    """Resolve a display name from a DomoEntity or fallback fields.

    Args:
        entity: A DomoEntity instance

    Returns:
        Display name for the entity, or entity ID as fallback
    """
    if hasattr(entity, "entity_name"):
        return entity.entity_name

    return (
        getattr(entity, "name", None)
        or getattr(entity, "title", None)
        or getattr(entity, "display_name", None)
        or entity.id
    )


def _resolve_entity_class(entity: Any) -> str | None:
    """Resolve a display class from a DomoEntity — strips 'Domo' prefix.

    Returns the entity's Python class name minus the 'Domo' prefix,
    falling back to entity_type.title() if no class is available.
    """
    cls_name = entity.__class__.__name__
    if cls_name.startswith("Domo"):
        return cls_name[4:]
    # Fallback: format entity_type as title case
    entity_type = getattr(entity, "entity_type", None)
    if entity_type:
        return entity_type.replace("_", " ").title()
    return cls_name


def _resolve_subtitle(entity: Any) -> str | None:
    """Resolve the subtitle for an entity based on its type.

    Priority:
    - CARD: chart_type / badge_type, then fall back to class name
    - DATA_SOURCE: data_provider_type (or 'view' / 'federated'), then class name
    - Others: DomoEntity class name minus 'Domo' prefix
    """
    entity_type = getattr(entity, "entity_type", None)

    if entity_type == "CARD":
        badge_type = getattr(entity, "badge_type", None) or getattr(
            entity, "chart_type", None
        )
        if badge_type:
            return badge_type
        # Fall back to class name
        return _resolve_entity_class(entity)

    if entity_type == "DATA_SOURCE":
        is_view = getattr(entity, "is_view", False)
        origin = getattr(entity, "origin", None)
        provider = getattr(entity, "data_provider_type", None) or getattr(
            entity, "display_type", None
        )
        if is_view:
            return "view"
        if origin in (Origin.PUBLISHED, Origin.FEDERATED):
            return provider or origin.value
        if provider:
            return provider
        # Fall back to class name
        return _resolve_entity_class(entity)

    # All other entity types: class name
    return _resolve_entity_class(entity)


def _resolve_domo_instance(entity: Any) -> str | None:
    """Resolve the Domo instance from an entity's auth."""
    auth = getattr(entity, "auth", None)
    if auth and hasattr(auth, "domo_instance"):
        return auth.domo_instance
    return None


@dataclass
class MermaidNode:
    """Represents a node in a Mermaid diagram.

    Structured label (rendered at to_string time):
        Line 1: name (entity title)
        Line 2: subtitle (chart_type, data_provider_type, or class name)
        Line 3: domo_instance (if show_instance=True)
        Line 4: id (if show_entity_id=True)

    Attributes:
        id: Unique identifier for the node
        name: Display name for the entity (title only — no metadata baked in)
        type: Entity type (e.g., PAGE, CARD, DATA_SOURCE)
        subtitle: Second line — chart_type, data_provider_type, or class name
        domo_instance: Domo instance name (for federated/multi-instance diagrams)
        alias: Short alias for the node (e.g., "A", "B", "C") - auto-generated
        css_class: Optional CSS class for styling (e.g., "FederatedDataset")
        shape: Mermaid shape name (e.g., "cyl", "notch-rect", "fr-rect")
        url: Optional URL for click directive linking to the entity in Domo
    """

    # Maps Domo entity types to Mermaid v11.3.0+ shape short names.
    # See https://mermaid.ai/open-source/syntax/flowchart.html#complete-list-of-new-shapes
    ENTITY_TYPE_SHAPES: ClassVar[dict[str, str]] = {
        "DATA_SOURCE": "cyl",  # Cylinder — classic database shape
        "CARD": "notch-rect",  # Notched rectangle — Mermaid's "Card" shape
        "DATAFLOW": "fr-rect",  # Framed rectangle — subprocess / ETL
        "PAGE": "div-rect",  # Divided rectangle — container/portal
        "DATA_APP": "rect",  # Rectangle — app process
        "PUBLICATION": "doc",  # Document — published content
        "SUBSCRIPTION": "doc",  # Document — subscription
        "USER": "circle",  # Circle — identity node
        "GROUP": "circle",  # Circle — group identity
        "REPOSITORY": "h-cyl",  # Horizontal cylinder — code storage
        "ACCOUNT": "win-pane",  # Window pane — credential storage
        "ROLE": "diam",  # Diamond — access control decision
        "FILE_SHARE": "doc",  # Document — shared file
        "CODEENGINE_PACKAGE": "bow-rect",  # Bow tie — packaged code
        "APPLICATION_JOB": "rect",  # Rectangle — job execution
        "JUPYTER_WORKSPACE": "lin-rect",  # Lined rectangle — notebook env
    }

    id: str
    name: str
    type: str
    subtitle: str | None = None
    domo_instance: str | None = None
    alias: str | None = None
    css_class: str | None = None
    shape: str | None = None
    url: str | None = None

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, MermaidNode):
            return False
        return self.id == other.id and self.type == other.type

    def __hash__(self) -> int:
        return hash((self.id, self.type))

    @property
    def mermaid_id(self) -> str:
        """Generate a Mermaid-safe node ID."""
        if self.alias:
            return self.alias
        return f"{self.type}_{self.id}".replace("-", "_").replace(" ", "_")[:50]

    def _build_label(
        self,
        *,
        show_instance: bool = False,
        show_entity_id: bool = False,
    ) -> str:
        """Build the multi-line label from structured fields.

        Format:
            <b>Title</b><br/><hr/>
            subtitle<br/>
            domo_instance (if show_instance=True)<br/>
            id (if show_entity_id=True)

        The <hr/> creates a visual separator between the title and metadata.
        """
        # Title line — bold
        title_line = f"<b>{self.name}</b>"

        # Metadata lines
        meta_parts = []
        if self.subtitle:
            meta_parts.append(self.subtitle)
        if show_instance and self.domo_instance:
            meta_parts.append(self.domo_instance)
        if show_entity_id:
            meta_parts.append(str(self.id))

        if not meta_parts:
            return title_line

        # <hr/> separator between title and metadata
        return f"{title_line}<br/><hr/>{'<br/>'.join(meta_parts)}"

    def to_string(
        self,
        use_alias: bool = False,
        indentation: int = 4,
        *,
        show_instance: bool = False,
        show_entity_id: bool = False,
    ) -> str:
        """Render the node as a Mermaid node definition.

        Uses the v11.3.0+ ``@{ shape: <name> }`` syntax when a shape is set,
        falling back to the bracket syntax (``["name"]``) otherwise.

        Args:
            use_alias: If True, use the alias instead of full ID
            indentation: Number of spaces to indent
            show_instance: If True, include domo_instance on line 3
            show_entity_id: If True, include entity ID on line 4
        """
        label = self._build_label(
            show_instance=show_instance,
            show_entity_id=show_entity_id,
        )
        safe_label = label.replace('"', "'").replace("\n", " ")

        if use_alias and self.alias:
            node_id = self.alias
        else:
            node_id = f"{self.type}_{self.id}".replace("-", "_").replace(" ", "_")[:50]

        # Resolve shape: explicit > entity-type mapping > default (rect)
        shape = self.shape or self.ENTITY_TYPE_SHAPES.get(self.type)

        if shape:
            return f'{" " * indentation}{node_id}@{{ shape: {shape}, label: "{safe_label}" }}'

        return f'{" " * indentation}{node_id}["{safe_label}"]'

    @classmethod
    def from_domo_entity(cls, entity: Any) -> MermaidNode:
        """Create a MermaidNode from a Domo entity (DomoPage, DomoDataset, etc.)."""
        name = _resolve_entity_name(entity)
        url = getattr(entity, "display_url", None)
        subtitle = _resolve_subtitle(entity)
        domo_instance = _resolve_domo_instance(entity)

        return cls(
            id=str(entity.id),
            name=name,
            type=entity.entity_type,
            subtitle=subtitle,
            domo_instance=domo_instance,
            url=url,
        )

    @classmethod
    def from_lineage_link(cls, lineage_link: Any) -> MermaidNode:
        """Create a MermaidNode from a lineage link item.

        Structured label:
        - Line 1: entity name
        - Line 2: chart_type / data_provider_type / class name
        - Line 3: domo_instance (stored but only shown if flag is set)
        """
        if lineage_link.entity:
            entity = lineage_link.entity
            name = _resolve_entity_name(entity)
            url = getattr(entity, "display_url", None)
            subtitle = _resolve_subtitle(entity)
            domo_instance = _resolve_domo_instance(entity)

            return cls(
                id=str(entity.id),
                name=name,
                type=entity.entity_type,
                subtitle=subtitle,
                domo_instance=domo_instance,
                url=url,
            )

        return cls(
            id=str(lineage_link.id),
            name=str(lineage_link.id),
            type=lineage_link.type,
        )

    @classmethod
    def from_lineage_node(
        cls,
        node: LineageNode,
    ) -> MermaidNode:
        """Create a MermaidNode from a LineageNode with formatted display."""
        entity_name = node.name or str(node.id)

        subtitle = None
        domo_instance = None

        if node.entity:
            domo_instance = _resolve_domo_instance(node.entity)
            subtitle = _resolve_subtitle(node.entity)

        if not subtitle:
            # Fallback: entity_type as title case
            subtitle = node.entity_type.replace("_", " ").title()

        css_class = None
        origin = getattr(node.entity, "origin", None)
        if origin in (Origin.PUBLISHED, Origin.FEDERATED):
            clean_type = node.entity_type.replace("_", "").title()
            css_class = f"{origin.value.title()}{clean_type}"
        elif node.entity_type in ("SUBSCRIPTION", "PUBLICATION"):
            css_class = node.entity_type.title()

        return cls(
            id=str(node.id),
            name=entity_name,
            type=node.entity_type,
            subtitle=subtitle,
            domo_instance=domo_instance,
            css_class=css_class,
        )
