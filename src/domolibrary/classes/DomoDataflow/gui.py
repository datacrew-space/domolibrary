"""
Domo Magic ETL Canvas GUI Elements

Typed classes for the three element types stored in the dataflow gui dict:
  - CanvasTile     — a positioned action node on the canvas
  - CanvasComment  — a sticky-note annotation
  - CanvasSection  — a named group box

Factory:
  canvas_element_from_dict(obj) → CanvasTile | CanvasComment | CanvasSection | CanvasElement

Manager:
  CanvasElements.from_dict(gui)  — parses the full gui dict, owns the element list
  CanvasElements.to_dict()       — round-trips back to API format
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "TILE_H",
    "TILE_W",
    "CanvasComment",
    "CanvasElement",
    "CanvasElements",
    "CanvasSection",
    "CanvasTile",
]

TILE_W = 160
TILE_H = 64


# ── Base ─────────────────────────────────────────────────────────────────────


@dataclass
class CanvasElement:
    """Base class for all canvas elements.

    Subclasses implement from_dict() and to_dict().
    Unknown element types fall back to this class (raw preserved).
    """

    id: str
    element_type: str  # "Tile" | "Comment" | "Section" | unknown
    x: int = 0
    y: int = 0
    width: int = TILE_W
    height: int = TILE_H
    parent_id: str | None = None
    raw: dict = field(default=None, repr=False)

    @classmethod
    def from_dict(cls, obj: dict) -> CanvasElement:
        """Create a typed element from a raw dict.

        When called on CanvasElement directly, dispatches to the registered
        subclass for the element's 'type' field (polymorphic factory).
        When called on a concrete subclass, creates that subclass directly.
        """
        if cls is CanvasElement:
            concrete_cls = _ELEMENT_REGISTRY.get(obj.get("type", ""))
            if concrete_cls is not None:
                return concrete_cls.from_dict(obj)
        return cls(
            id=obj.get("id", ""),
            element_type=obj.get("type", "Unknown"),
            x=obj.get("x", 0),
            y=obj.get("y", 0),
            width=obj.get("width", TILE_W),
            height=obj.get("height", TILE_H),
            parent_id=obj.get("parentId"),
            raw=obj,
        )

    def to_dict(self) -> dict:
        """Serialize back to API format. Subclasses extend this."""
        return (
            dict(self.raw)
            if self.raw
            else {
                "id": self.id,
                "type": self.element_type,
                "x": self.x,
                "y": self.y,
                "parentId": self.parent_id,
            }
        )

    @property
    def label(self) -> str:
        """Human-readable label for this element. Subclasses override."""
        return self.id[:16]

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def right(self) -> int:
        return self.x + self.width


# ── Tile ─────────────────────────────────────────────────────────────────────


@dataclass
class CanvasTile(CanvasElement):
    """Positioned action node on the Magic ETL canvas.

    The id matches the action id in the definition actions list:
    "{ActionType}-{uuid}"
    """

    color: str | None = None
    color_source: str | None = None

    element_type: str = field(default="Tile", init=False)
    width: int = field(default=TILE_W, init=False)
    height: int = field(default=TILE_H, init=False)

    @classmethod
    def from_dict(cls, obj: dict) -> CanvasTile:
        return cls(
            id=obj.get("id", ""),
            x=obj.get("x", 0),
            y=obj.get("y", 0),
            color=obj.get("color"),
            color_source=obj.get("colorSource"),
            parent_id=obj.get("parentId"),
            raw=obj,
        )

    @classmethod
    def from_action(
        cls,
        action_id: str,
        x: int,
        y: int,
        *,
        color: str | None = None,
        color_source: str | None = None,
        parent_id: str | None = None,
    ) -> CanvasTile:
        """Create a new canvas tile from an action id + position."""
        return cls(
            id=action_id,
            x=x,
            y=y,
            color=color,
            color_source=color_source,
            parent_id=parent_id,
            raw=None,
        )

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "id": self.id,
            "type": "Tile",
            "x": self.x,
            "y": self.y,
            "color": self.color,
            "colorSource": self.color_source,
        }
        if self.parent_id is not None:
            d["parentId"] = self.parent_id
        return d

    @property
    def action_type(self) -> str:
        """Extract action type from id prefix (e.g. 'LoadFromVault')."""
        return self.id.split("-")[0] if "-" in self.id else self.id

    @property
    def label(self) -> str:
        return self.id


# ── Comment ───────────────────────────────────────────────────────────────────


@dataclass
class CanvasComment(CanvasElement):
    """Sticky-note annotation on the canvas."""

    text_blocks: list[dict] = field(default_factory=list)
    background_color: str = "var(--colorBackground1)"
    version: str = "1.0"

    element_type: str = field(default="Comment", init=False)

    @classmethod
    def from_dict(cls, obj: dict) -> CanvasComment:
        return cls(
            id=obj.get("id", ""),
            x=obj.get("x", 0),
            y=obj.get("y", 0),
            width=obj.get("width", 224),
            height=obj.get("height", 96),
            text_blocks=obj.get("text") or [],
            background_color=obj.get("backgroundColor", "var(--colorBackground1)"),
            version=obj.get("version", "1.0"),
            parent_id=obj.get("parentId"),
            raw=obj,
        )

    @classmethod
    def create(
        cls,
        text: str,
        x: int,
        y: int,
        *,
        width: int = 320,
        height: int = 80,
        background_color: str = "var(--colorBackground1)",
        parent_id: str | None = None,
    ) -> CanvasComment:
        """Create a new comment with plain text content."""
        return cls(
            id=str(uuid.uuid4()),
            x=x,
            y=y,
            width=width,
            height=height,
            text_blocks=[{"type": "paragraph", "children": [{"text": text}]}],
            background_color=background_color,
            parent_id=parent_id,
            raw=None,
        )

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "id": self.id,
            "type": "Comment",
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "text": self.text_blocks,
            "version": self.version,
            "backgroundColor": self.background_color,
        }
        if self.parent_id is not None:
            d["parentId"] = self.parent_id
        return d

    @property
    def plain_text(self) -> str:
        """Extract flat text from the first paragraph block."""
        try:
            return self.text_blocks[0]["children"][0]["text"]
        except (IndexError, KeyError):
            return ""

    @property
    def label(self) -> str:
        return self.plain_text


# ── Section ───────────────────────────────────────────────────────────────────


@dataclass
class CanvasSection(CanvasElement):
    """Named group box that tiles can be placed inside."""

    name: str = ""
    background_color: str = "var(--colorChartBlue6)"

    element_type: str = field(default="Section", init=False)

    @classmethod
    def from_dict(cls, obj: dict) -> CanvasSection:
        return cls(
            id=obj.get("id", ""),
            x=obj.get("x", 0),
            y=obj.get("y", 0),
            width=obj.get("width", 480),
            height=obj.get("height", 288),
            name=obj.get("name", ""),
            background_color=obj.get("backgroundColor", "var(--colorChartBlue6)"),
            parent_id=obj.get("parentId"),
            raw=obj,
        )

    @classmethod
    def create(
        cls,
        name: str,
        x: int,
        y: int,
        *,
        width: int = 480,
        height: int = 288,
        background_color: str = "var(--colorChartBlue6)",
    ) -> CanvasSection:
        """Create a new section."""
        return cls(
            id=str(uuid.uuid4()),
            x=x,
            y=y,
            width=width,
            height=height,
            name=name,
            background_color=background_color,
            raw=None,
        )

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "id": self.id,
            "type": "Section",
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "name": self.name,
            "backgroundColor": self.background_color,
        }
        if self.parent_id is not None:
            d["parentId"] = self.parent_id
        return d

    @property
    def label(self) -> str:
        return self.name


# ── Factory ───────────────────────────────────────────────────────────────────

_ELEMENT_REGISTRY: dict[str, type[CanvasElement]] = {
    "Tile": CanvasTile,
    "Comment": CanvasComment,
    "Section": CanvasSection,
}


def canvas_element_from_dict(obj: dict) -> CanvasElement:
    """Dispatch a raw element dict to the appropriate typed class."""
    cls = _ELEMENT_REGISTRY.get(obj.get("type", ""), CanvasElement)
    return cls.from_dict(obj)


# ── Manager ───────────────────────────────────────────────────────────────────


@dataclass
class CanvasElements:
    """Manager for the full canvas element collection.

    Owns the ordered list of all elements (Tiles, Comments, Sections) and
    provides spatial helpers used for safe element placement.

    Example:
        >>> canvas = CanvasElements.from_dict(defn.raw.get("gui"))
        >>> for tile in canvas.tiles:
        ...     print(tile.id, tile.x, tile.y)
        >>> x, y = canvas.next_free_position()
        >>> comment = CanvasComment.create("My note", x, y)
        >>> canvas.add(comment)
        >>> new_def["gui"] = canvas.to_dict()
    """

    elements: list[CanvasElement] = field(default_factory=list)
    canvas_settings: dict = field(default_factory=dict)
    # Canvas-level array of disabled action IDs from the API payload.
    # Preserved for round-trip fidelity only — read action.disabled on the
    # action object for authoritative disabled state.
    disabled_action_ids: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, gui: dict | None) -> CanvasElements:
        """Parse the full gui dict from the Domo API response.

        Args:
            gui: The 'gui' key from the dataflow definition response.
                 May be None for dataflows with no canvas data.
        """
        if not gui:
            return cls()

        default_canvas = gui.get("canvases", {}).get("default", {})
        raw_elements = default_canvas.get("elements") or []

        return cls(
            elements=[CanvasElement.from_dict(el) for el in raw_elements],
            canvas_settings=default_canvas.get("canvasSettings") or {},
            disabled_action_ids=default_canvas.get("disabledActions") or [],
        )

    def to_dict(self) -> dict:
        """Serialize back to the API gui dict format."""
        return {
            "version": "1.0",
            "canvases": {
                "default": {
                    "canvasSettings": self.canvas_settings,
                    "elements": [el.to_dict() for el in self.elements],
                    "disabledActions": self.disabled_action_ids,
                }
            },
            "useGraphUI": True,
        }

    # ── Typed accessors ──────────────────────────────────────────────────────

    @property
    def tiles(self) -> list[CanvasTile]:
        return [e for e in self.elements if isinstance(e, CanvasTile)]

    @property
    def comments(self) -> list[CanvasComment]:
        return [e for e in self.elements if isinstance(e, CanvasComment)]

    @property
    def sections(self) -> list[CanvasSection]:
        return [e for e in self.elements if isinstance(e, CanvasSection)]

    def get(self, element_id: str) -> CanvasElement | None:
        return next((e for e in self.elements if e.id == element_id), None)

    # ── Mutation ─────────────────────────────────────────────────────────────

    def add(self, element: CanvasElement) -> None:
        """Append an element to the canvas."""
        self.elements.append(element)

    def remove(self, element_id: str) -> bool:
        """Remove element by id. Returns True if found and removed."""
        before = len(self.elements)
        self.elements = [e for e in self.elements if e.id != element_id]
        return len(self.elements) < before

    # ── Spatial helpers ───────────────────────────────────────────────────────

    def abs_pos(self, el: CanvasElement) -> tuple[int, int]:
        """Return absolute (x, y) for an element.

        Tiles/comments/sections inside another section store their x, y
        RELATIVE to the parent section's top-left corner.  Resolve here so
        callers always work in absolute canvas coordinates.
        """
        if el.parent_id:
            sec = self.get(el.parent_id)
            if sec:
                return el.x + sec.x, el.y + sec.y
        return el.x, el.y

    def layout(self) -> list[dict]:
        """Return all elements as normalised dicts with ABSOLUTE coordinates.

        Compatible with the original canvas_layout() output format so
        the SVG renderer and runbook scripts don't need changes.
        """
        result = []
        for el in self.elements:
            abs_x, abs_y = self.abs_pos(el)
            result.append(
                {
                    "id": el.id,
                    "type": el.element_type,
                    "x": abs_x,
                    "y": abs_y,
                    "w": el.width,
                    "h": el.height,
                    "label": el.label,
                    "parentId": el.parent_id,
                }
            )
        return result

    def next_free_position(
        self, width: int = 224, height: int = 96, padding: int = 32
    ) -> tuple[int, int]:
        """Return (x, y) guaranteed not to overlap any existing element.

        Uses absolute positions so section-relative child elements are
        correctly accounted for.
        """
        if not self.elements:
            return (32, 32)
        max_bottom = max(self.abs_pos(el)[1] + el.height for el in self.elements)
        return (32, max_bottom + padding)

    # ── Convenience mutation helpers ────────────────────────────────────────

    def place_tile(
        self,
        action_id: str,
        x: int,
        y: int,
        *,
        section: CanvasSection | None = None,
        actions: list | None = None,
    ) -> CanvasTile:
        """Create a canvas tile for an action and add it to the canvas.

        If *section* is provided, x/y are treated as **relative** to the
        section's top-left corner and the tile's ``parent_id`` is set
        automatically.

        If *actions* (a list of DomoDataflow_Action_Base) is provided,
        the corresponding action's ``raw["gui"]["x"]`` and
        ``raw["gui"]["y"]`` are synced to the tile's **absolute** position
        so the Domo API payload stays consistent.

        Args:
            action_id: The action ID to create a tile for.
            x: Horizontal position (relative to section if provided).
            y: Vertical position (relative to section if provided).
            section: Optional parent section for relative positioning.
            actions: Optional action list for GUI coordinate sync.

        Returns:
            The newly created CanvasTile (already added to elements).

        Example::

            sec = canvas.add_section("Stream A", x=32, y=160, width=800, height=192)
            canvas.place_tile("LoadFromVault-abc", 32, 64, section=sec, actions=defn.Actions.actions)
        """
        parent_id = section.id if section else None
        tile = CanvasTile.from_action(
            action_id=action_id, x=x, y=y, parent_id=parent_id
        )
        self.add(tile)

        # Sync action GUI coords to absolute position
        if actions is not None:
            abs_x, abs_y = self.abs_pos(tile)
            for action in actions:
                if action.id == action_id and action.raw and action.raw.get("gui"):
                    action.raw["gui"]["x"] = abs_x
                    action.raw["gui"]["y"] = abs_y
                    break

        return tile

    def add_section(
        self,
        name: str,
        x: int,
        y: int,
        *,
        width: int = 480,
        height: int = 288,
        background_color: str = "var(--colorChartBlue6)",
    ) -> CanvasSection:
        """Create a new canvas section and add it to the canvas.

        Args:
            name: Section label text.
            x: Horizontal position.
            y: Vertical position.
            width: Section width in pixels.
            height: Section height in pixels.
            background_color: CSS color or Domo variable for the section background.

        Returns:
            The newly created CanvasSection (already added to elements).

        Example::

            sec = canvas.add_section("Stream A", x=32, y=160, width=800, height=192,
                                     background_color="var(--colorChartRed6)")
        """
        section = CanvasSection.create(
            name=name,
            x=x,
            y=y,
            width=width,
            height=height,
            background_color=background_color,
        )
        self.add(section)
        return section

    def add_comment(
        self,
        text: str,
        x: int,
        y: int,
        *,
        width: int = 320,
        height: int = 80,
        background_color: str = "var(--colorBackground1)",
        parent_id: str | None = None,
    ) -> CanvasComment:
        """Create a new canvas comment and add it to the canvas.

        Args:
            text: Comment text content.
            x: Horizontal position.
            y: Vertical position.
            width: Comment width in pixels.
            height: Comment height in pixels.
            background_color: CSS color or Domo variable for the comment background.
            parent_id: Optional parent section ID for relative positioning.

        Returns:
            The newly created CanvasComment (already added to elements).

        Example::

            canvas.add_comment("This stream handles X", 32, 144, width=600, parent_id=sec.id)
        """
        comment = CanvasComment.create(
            text=text,
            x=x,
            y=y,
            width=width,
            height=height,
            background_color=background_color,
            parent_id=parent_id,
        )
        self.add(comment)
        return comment

    def keep_only_tiles(self, tile_ids: set[str] | list[str]) -> None:
        """Strip canvas down to only the specified tile IDs.

        Removes all sections, comments, and tiles whose IDs are not in
        *tile_ids*.  Useful before a full canvas rebuild to ensure a clean
        slate.

        Args:
            tile_ids: Set or list of action IDs to retain as tiles.

        Example::

            canvas.keep_only_tiles({"LoadFromVault-abc", "SQL-def", "PublishToVault-ghi"})
        """
        ids = set(tile_ids)
        self.elements = [
            e for e in self.elements if isinstance(e, CanvasTile) and e.id in ids
        ]

    def remove_elements_where(self, predicate) -> list[CanvasElement]:
        """Remove all canvas elements matching a predicate.

        Args:
            predicate: Callable accepting a CanvasElement and returning
                True for elements to remove.

        Returns:
            List of removed elements.

        Example::

            removed = canvas.remove_elements_where(
                lambda e: isinstance(e, CanvasComment) and "Claude" in e.plain_text
            )
        """
        keep, removed = [], []
        for el in self.elements:
            (removed if predicate(el) else keep).append(el)
        self.elements = keep
        return removed
