"""AppStudio styling optimizer — batch styling for AppStudio apps.

Applies a style preset (see `style_presets`) consistently across an AppStudio
app's definition and all view layouts. The definition applies a preset to
itself with `AppStudioDefinition.apply_preset`.

Usage:
    from domolibrary.classes.DomoAppStudio.style_presets import PRESETS
    from domolibrary.classes.DomoAppStudio.styling_optimizer import (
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
    "apply_preset_to_layout",
    "optimize_app",
]

from ...client.context import RouteContext
from ...utils import chunk_execution as dmce
from .definition import AppStudioDefinition
from .style_presets import MINIMAL_LIGHT, AppStudioStylePreset

# ============================================================================
# Apply functions
# ============================================================================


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
    context = RouteContext.build_context(context=context, **context_kwargs)
    preset = preset or MINIMAL_LIGHT

    # 1. Fetch definition if not loaded
    if not app.Definition.definition:
        await app.Definition.get(context=context)

    # 2. Apply preset to definition
    app.Definition.definition.apply_preset(preset)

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
