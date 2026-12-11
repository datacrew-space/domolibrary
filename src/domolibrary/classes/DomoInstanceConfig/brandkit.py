"""
DomoInstanceConfig Brand Kit Management

This module provides a unified interface for managing brand kit configurations
in Domo, including custom color palettes and active palette settings.
"""

__all__ = [
    "BrandKit_InstantiationError",
    "ColorPalette",
    "ColorPaletteSettings",
    "ColorRange",
    "ColorRule",
    "DomoBrandKit",
    "Gradient",
    "KeyColor",
]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.base import DomoBase
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...routes import brandkit as brandkit_routes
from ...utils.logging.colored_logger import get_colored_logger

logger = get_colored_logger()


class BrandKit_InstantiationError(ClassError):
    """Exception raised when brand kit instantiation fails."""

    def __init__(self, auth: DomoAuth, message: str, cls=None):
        super().__init__(
            domo_instance=auth.domo_instance,
            message=message,
            cls=cls or self.__class__,
        )


@dataclass
class KeyColor(DomoBase):
    """Represents a key color in a color range.

    Attributes:
        color: Hex color code (e.g., "#E7F3FB")
        step_value: Step value for the color (e.g., 50, 500)
        locked: Whether the color is locked
        base: Whether this is a base color
        index: Index in the color range
    """

    color: str
    step_value: int | None = None
    locked: bool = False
    base: bool = False
    index: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {
            "color": self.color,
            "stepValue": self.step_value,
            "locked": str(self.locked).lower(),
            "base": str(self.base).lower(),
            "index": self.index,
        }

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "KeyColor":
        """Create KeyColor from dictionary."""
        return cls(
            color=obj.get("color", ""),
            step_value=obj.get("stepValue"),
            locked=obj.get("locked", "false").lower() == "true",
            base=obj.get("base", "false").lower() == "true",
            index=obj.get("index", 0),
        )


@dataclass
class ColorRange(DomoBase):
    """Represents a color range in the palette.

    Attributes:
        name: Name of the color range (e.g., "AcmeBlue-0")
        values: List of hex color values
        key_colors: List of key colors defining the range
    """

    name: str
    values: list[str] = field(default_factory=list)
    key_colors: list[KeyColor] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {
            "name": self.name,
            "values": self.values,
            "keyColors": [kc.to_dict() for kc in self.key_colors],
        }

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "ColorRange":
        """Create ColorRange from dictionary."""
        return cls(
            name=obj.get("name", ""),
            values=obj.get("values", []),
            key_colors=[KeyColor.from_dict(kc) for kc in obj.get("keyColors", [])],
        )


@dataclass
class ColorRule(DomoBase):
    """Represents a color rule defining which colors to use for specific counts.

    Attributes:
        min: Minimum number of colors
        max: Maximum number of colors
        values: List of color references as [range_index, color_index] pairs
    """

    min: int
    max: int
    values: list[list[int]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {"min": self.min, "max": self.max, "values": self.values}

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "ColorRule":
        """Create ColorRule from dictionary."""
        return cls(
            min=obj.get("min", 0), max=obj.get("max", 0), values=obj.get("values", [])
        )


@dataclass
class Gradient(DomoBase):
    """Represents a gradient configuration.

    Attributes:
        col_count: Number of colors in the gradient
        values: List of color references as [range_index, color_index] pairs
    """

    col_count: int
    values: list[list[int]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {"colCount": self.col_count, "values": self.values}

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "Gradient":
        """Create Gradient from dictionary."""
        return cls(col_count=obj.get("colCount", 0), values=obj.get("values", []))


@dataclass
class ColorPaletteSettings(DomoBase):
    """Settings for color palette generation and behavior.

    Attributes:
        selection_method_pop: Selection method for period-over-period colors
        color_mode: Color interpolation mode (e.g., "oklab")
        selection_method: Primary color selection method
        pairing_options: Options for color pairing
        pairing_options_pop: PoP pairing options
        lightness_range: Range for lightness values [min, max]
    """

    selection_method_pop: str = "manual"
    color_mode: str = "oklab"
    selection_method: str = "manual"
    pairing_options: dict[str, Any] = field(default_factory=lambda: {"colorCount": 2})
    pairing_options_pop: dict[str, Any] = field(
        default_factory=lambda: {"colorCount": 3}
    )
    lightness_range: list[int] = field(default_factory=lambda: [30, 95])

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {
            "selectionMethodPoP": self.selection_method_pop,
            "colorMode": self.color_mode,
            "selectionMethod": self.selection_method,
            "pairingOptions": self.pairing_options,
            "pairingOptionsPoP": self.pairing_options_pop,
            "lightnessRange": self.lightness_range,
        }

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "ColorPaletteSettings":
        """Create ColorPaletteSettings from dictionary."""
        return cls(
            selection_method_pop=obj.get("selectionMethodPoP", "manual"),
            color_mode=obj.get("colorMode", "oklab"),
            selection_method=obj.get("selectionMethod", "manual"),
            pairing_options=obj.get("pairingOptions", {"colorCount": 2}),
            pairing_options_pop=obj.get("pairingOptionsPoP", {"colorCount": 3}),
            lightness_range=obj.get("lightnessRange", [30, 95]),
        )


@dataclass
class ColorPalette(DomoBase):
    """Complete color palette composition with all components.

    Attributes:
        name: Palette name
        palette_id: Unique identifier (populated after creation)
        settings: Color palette settings
        color_ranges: List of color ranges
        color_rules: List of color rules
        selector: Selector configuration
        gradients: List of gradient configurations
        line_colors: Line color references
        pop_colors: Period-over-period colors
        pop_var_line_colors: PoP variance line colors
        pop_var_colors: PoP variance colors
        pop_line_colors: PoP line colors
        name_color_map: Named color mappings for specific chart elements
    """

    name: str = "Custom Color Palette"
    palette_id: str | None = None
    settings: ColorPaletteSettings = field(default_factory=ColorPaletteSettings)
    color_ranges: list[ColorRange] = field(default_factory=list)
    color_rules: list[ColorRule] = field(default_factory=list)
    selector: list[list[list[int]]] = field(default_factory=list)
    gradients: list[Gradient] = field(default_factory=list)
    line_colors: list[list[int]] = field(default_factory=list)
    pop_colors: list[list[int]] = field(default_factory=list)
    pop_var_line_colors: list[list[int]] = field(default_factory=list)
    pop_var_colors: list[list[int]] = field(default_factory=list)
    pop_line_colors: list[list[int]] = field(default_factory=list)
    name_color_map: dict[str, list[int]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API payload."""
        return {
            "settings": self.settings.to_dict(),
            "colorRanges": [cr.to_dict() for cr in self.color_ranges],
            "colorRules": [rule.to_dict() for rule in self.color_rules],
            "selector": self.selector,
            "gradients": [g.to_dict() for g in self.gradients],
            "lineColors": self.line_colors,
            "popColors": self.pop_colors,
            "popVarLineColors": self.pop_var_line_colors,
            "popVarColors": self.pop_var_colors,
            "popLineColors": self.pop_line_colors,
            "nameColorMap": self.name_color_map,
        }

    @classmethod
    def from_dict(
        cls, obj: dict[str, Any], name: str = "Custom Color Palette"
    ) -> "ColorPalette":
        """Create ColorPalette from dictionary.

        Args:
            obj: Dictionary containing palette configuration
            name: Palette name

        Returns:
            ColorPalette instance
        """
        return cls(
            name=name,
            palette_id=obj.get("id"),
            settings=ColorPaletteSettings.from_dict(obj.get("settings", {})),
            color_ranges=[
                ColorRange.from_dict(cr) for cr in obj.get("colorRanges", [])
            ],
            color_rules=[
                ColorRule.from_dict(rule) for rule in obj.get("colorRules", [])
            ],
            selector=obj.get("selector", []),
            gradients=[Gradient.from_dict(g) for g in obj.get("gradients", [])],
            line_colors=obj.get("lineColors", []),
            pop_colors=obj.get("popColors", []),
            pop_var_line_colors=obj.get("popVarLineColors", []),
            pop_var_colors=obj.get("popVarColors", []),
            pop_line_colors=obj.get("popLineColors", []),
            name_color_map=obj.get("nameColorMap", {}),
        )


@dataclass
class DomoBrandKit(DomoBase):
    """Manages brand kit configurations in Domo.

    This class provides methods to create, retrieve, and manage custom color palettes
    and set active palettes for the instance.

    Note: Unlike most Domo entities, brand kit represents instance-level configuration
    and palette management.

    Attributes:
        auth: Authentication object for API requests
        active_palette_id: ID of the currently active palette
        active_palette_type: Type of active palette (e.g., "CUSTOMER")
        palettes: Cache of retrieved color palettes
    """

    auth: DomoAuth = field(repr=False)
    active_palette_id: str | None = None
    active_palette_type: str = "CUSTOMER"
    palettes: dict[str, ColorPalette] = field(default_factory=dict, repr=False)

    @property
    def display_url(self) -> str:
        """Return the URL to the brand kit configuration page in Domo."""
        return f"https://{self.auth.domo_instance}.domo.com/admin/company/branding"

    async def get(
        self,
        page_size: int = 50,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoBrandKit":
        """Fill in the instance's color palettes.

        Replaces ``palettes`` with the palettes the instance currently holds, keyed
        by palette ID, paging through ``list_color_palettes`` until a short page.
        ``active_palette_id`` is left as is: domolibrary has no route that reads the
        active palette. The route is assumed to return a bare list (unverified
        against a live instance; the Postman register lists a different path,
        ``/chartColorPalettes/all``, that no route covers).

        Args:
            page_size: Palettes requested per call
            debug_api: Enable debug output
            session: Optional httpx session
            context: Optional RouteContext for API call configuration

        Returns:
            This DomoBrandKit, with ``palettes`` refreshed.

        Raises:
            BrandKit_GET_Error: If palette listing fails or returns a non-list body
        """
        base_context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        palettes: dict[str, ColorPalette] = {}
        offset = 0
        while True:
            res = await brandkit_routes.list_color_palettes(
                auth=self.auth,
                limit=page_size,
                offset=offset,
                context=context,
            )
            if not isinstance(res.response, list):
                raise brandkit_routes.BrandKit_GET_Error(
                    res=res,
                    message=(
                        "Expected a list of color palettes, got "
                        f"{type(res.response).__name__}"
                    ),
                )
            for obj in res.response:
                palettes[obj["id"]] = ColorPalette.from_dict(
                    obj, name=obj.get("name", "Palette")
                )
            if len(res.response) < page_size:
                break
            offset += page_size

        self.palettes = palettes

        return self

    async def create_color_palette(
        self,
        palette: ColorPalette,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ColorPalette | dict[str, Any]:
        """Create a custom color palette.

        Args:
            palette: ColorPalette object with complete configuration
            debug_api: Enable debug output
            session: Optional httpx session
            return_raw: Return raw response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ColorPalette instance with populated palette_id, or raw response if return_raw=True

        Raises:
            BrandKit_CRUD_Error: If palette creation fails
        """
        base_context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await brandkit_routes.create_color_palette(
            auth=self.auth,
            name=palette.name,
            palette_config=palette.to_dict(),
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return res

        # Update palette with returned ID
        palette.palette_id = res.response.get("id")

        # Cache the palette
        if palette.palette_id:
            self.palettes[palette.palette_id] = palette

        return palette

    async def set_active_palette(
        self,
        palette_id: str | None = None,
        palette: ColorPalette | None = None,
        palette_type: str = "CUSTOMER",
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict[str, Any]:
        """Set a color palette as the active default for the instance.

        Args:
            palette_id: ID of palette to set as active (provide either this or palette)
            palette: ColorPalette object (will use its palette_id)
            palette_type: Type of palette (default: "CUSTOMER")
            debug_api: Enable debug output
            session: Optional httpx session
            return_raw: Return raw response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            Response indicating success/failure

        Raises:
            ValueError: If neither palette_id nor palette is provided
            BrandKit_CRUD_Error: If setting active palette fails
        """
        base_context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        # Determine palette_id from arguments
        if palette:
            if not palette.palette_id:
                raise ValueError("Palette must have a palette_id")
            palette_id = palette.palette_id
        elif not palette_id:
            raise ValueError("Must provide either palette_id or palette")

        res = await brandkit_routes.set_active_color_palette(
            auth=self.auth,
            palette_id=palette_id,
            palette_type=palette_type,
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return res

        # Update local state
        self.active_palette_id = palette_id
        self.active_palette_type = palette_type

        return res

    async def get_palette_by_id(
        self,
        palette_id: str,
        use_cache: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ColorPalette | dict[str, Any]:
        """Get a color palette by ID.

        Args:
            palette_id: Unique identifier for the palette
            use_cache: Check cache before making API call
            debug_api: Enable debug output
            session: Optional httpx session
            return_raw: Return raw response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ColorPalette instance or raw response if return_raw=True

        Raises:
            BrandKit_GET_Error: If palette retrieval fails
        """
        # Check cache first
        if use_cache and palette_id in self.palettes:
            return self.palettes[palette_id]

        base_context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await brandkit_routes.get_color_palette_by_id(
            auth=self.auth,
            palette_id=palette_id,
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return res

        # Parse palette from response
        palette = ColorPalette.from_dict(
            res.response, name=res.response.get("name", "Retrieved Palette")
        )

        # Cache the palette
        self.palettes[palette_id] = palette

        return palette

    def clear_cache(self):
        """Clear the palette cache."""
        self.palettes.clear()
