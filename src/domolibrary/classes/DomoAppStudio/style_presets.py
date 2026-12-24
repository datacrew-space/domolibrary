"""Style presets for AppStudio apps: the preset dataclass, the built-in presets and lookup."""

from __future__ import annotations

__all__ = [
    "DENSE",
    "EXECUTIVE",
    "MINIMAL_DARK",
    "MINIMAL_LIGHT",
    "PRESETS",
    "AppStudioStylePreset",
    "get_preset_by_name",
]

from dataclasses import dataclass

# ============================================================================
# Style Preset dataclass
# ============================================================================


@dataclass
class AppStudioStylePreset:
    """Pre-built styling configuration for AppStudio apps.

    Captures the most common styling knobs in a single object so they
    can be applied consistently to both the app definition and every
    view layout.

    Attributes:
        name: Human-readable preset name.
        nav_orientation: Navigation bar position — TOP, LEFT, RIGHT, BOTTOM.
        show_domo_navigation: Whether to show the Domo chrome navigation bar.
        show_logo: Whether to show the instance logo.
        show_title: Whether to show the app title.
        background_color: Hex color for the page background.
        text_color: Hex color for text on the background.
        dark_mode: Whether the background is dark (affects Domo rendering).
        hide_borders: Whether to hide card borders.
        hide_margins: Whether to hide card margins.
        hide_footers: Whether to hide card footers.
        fit_to_frame: Whether cards should fit to their frame.
        card_spacing: Page density / card spacing in pixels.
    """

    name: str
    nav_orientation: str = "TOP"  # TOP, LEFT, RIGHT, BOTTOM
    show_domo_navigation: bool = False
    show_logo: bool = True
    show_title: bool = True
    background_color: str = "#FFFFFF"
    text_color: str = "#333333"
    dark_mode: bool = False
    hide_borders: bool = True
    hide_margins: bool = True
    hide_footers: bool = True
    fit_to_frame: bool = True
    card_spacing: int = 4  # page density in px


# ============================================================================
# Built-in presets
# ============================================================================

MINIMAL_LIGHT = AppStudioStylePreset(
    name="MINIMAL_LIGHT",
    nav_orientation="TOP",
    show_domo_navigation=False,
    show_logo=True,
    show_title=True,
    background_color="#FFFFFF",
    text_color="#333333",
    dark_mode=False,
    hide_borders=True,
    hide_margins=True,
    hide_footers=True,
    fit_to_frame=True,
    card_spacing=4,
)

MINIMAL_DARK = AppStudioStylePreset(
    name="MINIMAL_DARK",
    nav_orientation="TOP",
    show_domo_navigation=False,
    show_logo=True,
    show_title=True,
    background_color="#1A1A2E",
    text_color="#E0E0E0",
    dark_mode=True,
    hide_borders=True,
    hide_margins=True,
    hide_footers=True,
    fit_to_frame=True,
    card_spacing=4,
)

EXECUTIVE = AppStudioStylePreset(
    name="EXECUTIVE",
    nav_orientation="LEFT",
    show_domo_navigation=False,
    show_logo=True,
    show_title=True,
    background_color="#FFFFFF",
    text_color="#333333",
    dark_mode=False,
    hide_borders=False,
    hide_margins=False,
    hide_footers=True,
    fit_to_frame=True,
    card_spacing=8,
)

DENSE = AppStudioStylePreset(
    name="DENSE",
    nav_orientation="TOP",
    show_domo_navigation=False,
    show_logo=False,
    show_title=False,
    background_color="#FFFFFF",
    text_color="#333333",
    dark_mode=False,
    hide_borders=False,
    hide_margins=False,
    hide_footers=False,
    fit_to_frame=True,
    card_spacing=2,
)

PRESETS: dict[str, AppStudioStylePreset] = {
    "MINIMAL_LIGHT": MINIMAL_LIGHT,
    "MINIMAL_DARK": MINIMAL_DARK,
    "EXECUTIVE": EXECUTIVE,
    "DENSE": DENSE,
}


def get_preset_by_name(name: str) -> AppStudioStylePreset:
    """Look up a preset by name (case-insensitive).

    Args:
        name: Preset name, e.g. "minimal_light" or "MINIMAL_LIGHT".

    Returns:
        The matching AppStudioStylePreset.

    Raises:
        ValueError: If no preset matches the given name.
    """
    key = name.upper()
    if key not in PRESETS:
        available = ", ".join(sorted(PRESETS.keys()))
        raise ValueError(f"Unknown preset '{name}'. Available presets: {available}")
    return PRESETS[key]
