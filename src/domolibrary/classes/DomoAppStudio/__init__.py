"""DomoAppStudio package."""

from .core import DomoAppStudio, DomoAppStudios
from .definition import (
    AppStudioDefinition,
    AppStudioNavigation,
    AppStudioPersistSettings,
    AppStudioViewRef,
    DomoAppStudio_DefinitionManager,
    DomoAppStudio_ViewsManager,
)
from .styling_optimizer import (
    PRESETS,
    AppStudioStylePreset,
    apply_preset_to_definition,
    apply_preset_to_layout,
    get_preset_by_name,
    optimize_app,
)

__all__ = [
    "PRESETS",
    "AppStudioDefinition",
    "AppStudioNavigation",
    "AppStudioPersistSettings",
    "AppStudioStylePreset",
    "AppStudioViewRef",
    "DomoAppStudio",
    "DomoAppStudio_DefinitionManager",
    "DomoAppStudio_ViewsManager",
    "DomoAppStudios",
    "apply_preset_to_definition",
    "apply_preset_to_layout",
    "get_preset_by_name",
    "optimize_app",
]
