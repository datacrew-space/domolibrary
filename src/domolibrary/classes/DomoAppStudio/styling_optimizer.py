"""AppStudio styling optimizer — presets and batch styling for AppStudio apps.

Provides pre-built style presets and functions to apply them consistently
across an AppStudio app's definition and all view layouts.

Usage:
    from domolibrary.classes.DomoAppStudio.styling_optimizer import (
        AppStudioStylePreset,
        PRESETS,
        apply_preset_to_definition,
        apply_preset_to_layout,
        optimize_app,
    )

    # Apply a preset to an app
    app = await DomoAppStudio.get_by_id(auth=auth, appstudio_id='178148620')
    await optimize_app(app, preset=PRESETS["MINIMAL_LIGHT"], save=True)

    # Or use the convenience method on the app itself
    await app.optimize_style(preset_name="minimal_light", save=True)

    # Or apply to just the definition
    await app.Definition.apply_style(preset=PRESETS["EXECUTIVE"])
"""

from __future__ import annotations

__all__ = [
    "PRESETS",
    "AppStudioStylePreset",
    "apply_preset_to_definition",
    "apply_preset_to_layout",
    "get_preset_by_name",
    "optimize_app",
]

from dataclasses import dataclass

from ...client.context import RouteContext
from .definition import AppStudioDefinition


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


# ============================================================================
# Apply functions
# ============================================================================


def apply_preset_to_definition(
    definition: AppStudioDefinition,
    preset: AppStudioStylePreset,
) -> AppStudioDefinition:
    """Apply a style preset to an AppStudioDefinition.

    Mutates the definition in-place and returns it for chaining.

    Sets:
        - nav_orientation
        - show_domo_navigation
        - show_logo
        - show_title
        - theme (updated with background_color and text_color if present)

    Args:
        definition: The AppStudioDefinition to modify.
        preset: The style preset to apply.

    Returns:
        The same definition object, mutated in-place.
    """
    definition.nav_orientation = preset.nav_orientation
    definition.show_domo_navigation = preset.show_domo_navigation
    definition.show_logo = preset.show_logo
    definition.show_title = preset.show_title

    # Update theme dict with preset colors
    if definition.theme is None:
        definition.theme = {}

    definition.theme["backgroundColor"] = preset.background_color
    definition.theme["textColor"] = preset.text_color
    definition.theme["darkMode"] = preset.dark_mode

    return definition


def apply_preset_to_layout(layout, preset: AppStudioStylePreset):
    """Apply a style preset to a PageLayout.

    Mutates the layout in-place and returns it for chaining.

    Sets:
        - background.selected_color, text_color, is_darkMode
        - For each CARD content: hide_border, hide_margins, hide_footer, fit_to_frame

    Args:
        layout: The PageLayout to modify.
        preset: The style preset to apply.

    Returns:
        The same layout object, mutated in-place.
    """
    # Update page-level background
    if layout.background is not None:
        layout.background.selected_color = preset.background_color
        layout.background.text_color = preset.text_color
        layout.background.is_darkMode = preset.dark_mode

    # Update each CARD content slot
    for content in layout.content:
        if content.type == "CARD":
            content.hide_border = preset.hide_borders
            content.hide_margins = preset.hide_margins
            content.hide_footer = preset.hide_footers
            content.fit_to_frame = preset.fit_to_frame

    return layout


# ============================================================================
# Main async entry point
# ============================================================================


async def optimize_app(
    app,
    preset: AppStudioStylePreset | None = None,
    save: bool = True,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> AppStudioDefinition:
    """Apply a style preset to an entire AppStudio app.

    Fetches the definition (if not already loaded), applies the preset
    to the definition, fetches all views, applies the preset to each
    view's layout, and optionally saves all changes.

    Args:
        app: A DomoAppStudio instance.
        preset: The style preset to apply. Defaults to MINIMAL_LIGHT.
        save: If True, saves definition and layout changes to the API.
        context: Optional RouteContext for request configuration.
        **context_kwargs: Additional context parameters.

    Returns:
        The AppStudioDefinition after applying the preset.
    """
    from ...utils import chunk_execution as dmce

    context = RouteContext.build_context(context=context, **context_kwargs)
    preset = preset or MINIMAL_LIGHT

    # 1. Fetch definition if not loaded
    if not app.Definition.definition:
        await app.Definition.get(context=context)

    # 2. Apply preset to definition
    apply_preset_to_definition(app.Definition.definition, preset)

    # 3. Save definition if requested
    if save:
        await app.Definition.update(context=context)

    # 4. Fetch all views
    if not app.Views.views:
        await app.Views.get(context=context)

    # 5. Apply preset to each view's layout and save
    async def _apply_and_save_layout(view):
        if not view.Layout.layout:
            await view.Layout.get(context=context)

        apply_preset_to_layout(view.Layout.layout, preset)

        if save:
            await view.Layout.update(context=context)

    if app.Views.views:
        await dmce.gather_with_concurrency(
            n=10,
            *[_apply_and_save_layout(view) for view in app.Views.views],  # noqa: B026
        )

    return app.Definition.definition
