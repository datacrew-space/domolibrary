from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "DomoWorkflow_Tile",
    "DomoWorkflow_Tile_Unknown",
    "register_tile_type",
]

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_TILE_TYPE_REGISTRY: dict[str, type[DomoWorkflow_Tile]] = {}


def register_tile_type(tile_type: str):
    """Decorator that registers a DomoWorkflow_Tile subclass for a tile type string."""

    def decorator(cls: type[DomoWorkflow_Tile]) -> type[DomoWorkflow_Tile]:
        _TILE_TYPE_REGISTRY[tile_type] = cls
        return cls

    return decorator


# ---------------------------------------------------------------------------
# Base tile
# ---------------------------------------------------------------------------


@dataclass
class DomoWorkflow_Tile:
    """Base class for all workflow designElement tiles."""

    id: str
    tile_type: str
    index: int
    x: float = 0.0
    y: float = 0.0
    title: str | None = None
    dimensions: dict | None = field(default=None, repr=False)
    data: dict = field(default_factory=dict, repr=False)
    raw: dict = field(default_factory=dict, repr=False)

    # -----------------------------------------------------------------------
    # Factory
    # -----------------------------------------------------------------------

    @classmethod
    def from_dict(cls, obj: dict[str, Any], index: int = 0) -> DomoWorkflow_Tile:
        """Dispatch to the registered subclass by `type` field."""
        tile_type = obj.get("type", "EMPTY")

        if cls is DomoWorkflow_Tile:
            target_cls = _TILE_TYPE_REGISTRY.get(tile_type, DomoWorkflow_Tile_Unknown)
            return target_cls.from_dict(obj, index=index)

        data = obj.get("data") or {}
        position = obj.get("position") or {}

        instance = cls(
            id=obj.get("id", ""),
            tile_type=tile_type,
            index=index,
            x=position.get("x", 0.0),
            y=position.get("y", 0.0),
            title=data.get("title"),
            dimensions=data.get("dimensions"),
            data=data,
            raw=obj,
        )
        instance._extract_fields(data)
        return instance

    def _extract_fields(self, data: dict) -> None:
        """Override in subclasses to pull tile-specific fields from the data dict."""

    # -----------------------------------------------------------------------
    # Serialisation
    # -----------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialize back to the designElement wire shape."""
        data = dict(self.data)
        data["title"] = self.title
        data.pop("position", None)  # position lives at top-level, not inside data
        data["dimensions"] = self.dimensions or {"width": 200, "height": 60}
        out: dict[str, Any] = {
            "id": self.id,
            "type": self.tile_type,
            "position": {"x": self.x, "y": self.y},
            "data": data,
        }
        # Preserve cosmetic top-level fields from the original wire payload
        for key in ("style", "index"):
            if key in self.raw:
                out[key] = self.raw[key]
        return out


@dataclass
class DomoWorkflow_Tile_Unknown(DomoWorkflow_Tile):
    """Fallback for tile types not yet registered."""

    def __post_init__(self):
        if self.tile_type:
            warnings.warn(
                f"Unknown workflow tile type '{self.tile_type}'. "
                f"Consider registering it with @register_tile_type('{self.tile_type}')",
                stacklevel=2,
            )
