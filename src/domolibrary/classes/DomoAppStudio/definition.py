"""AppStudio definition and view management via composition.

Provides typed access to app-level metadata (title, theme, navigation)
and view management (each view is a DomoPage instance).

Usage:
    app = await DomoAppStudio.get_by_id(auth=auth, appstudio_id='178148620')
    await app.Definition.get()
    app.Definition.title  # "Dynamic card rendering"

    await app.Views.get()
    for view in app.Views.views:
        await view.Layout.get()
        await view.Layout.swap_cards({0: 123456})
"""

from __future__ import annotations

__all__ = [
    "AppStudioDefinition",
    "AppStudioNavigation",
    "AppStudioPersistSettings",
    "AppStudioViewRef",
    "DomoAppStudio_DefinitionManager",
    "DomoAppStudio_ViewsManager",
]

from dataclasses import dataclass, field
from typing import Any

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...routes import appstudio as appstudio_routes
from ...utils import DictDot as util_dd
from ..DomoPage import core as dp_core
from .style_presets import MINIMAL_LIGHT, AppStudioStylePreset


def _to_plain(obj):
    """Recursively convert DictDot objects to plain dicts for JSON serialization."""
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_plain(item) for item in obj]
    return obj


# ============================================================================
# Typed dataclasses for AppStudio definition
# ============================================================================


@dataclass
class AppStudioNavigation:
    """Navigation item in an AppStudio app."""

    data_app_id: int
    entity: str  # "HOME", "VIEW", etc.
    entity_id: str  # "home" or view_id as string
    title: str
    nav_order: int
    visible: bool
    description: str | None = None
    interaction: dict | None = None
    icon: dict | None = None
    icon_position: str | None = None
    style: dict | None = None

    @classmethod
    def from_dict(cls, dd) -> AppStudioNavigation:
        return cls(
            data_app_id=dd.dataAppId,
            entity=dd.entity,
            entity_id=dd.entityId,
            title=dd.title,
            nav_order=dd.navOrder,
            visible=dd.visible,
            description=dd.description,
            interaction=dd.interaction,
            icon=dd.icon,
            icon_position=dd.iconPosition,
            style=dd.style,
        )

    def get_body(self) -> dict:
        body = {
            "dataAppId": self.data_app_id,
            "entity": self.entity,
            "entityId": self.entity_id,
            "title": self.title,
            "navOrder": self.nav_order,
            "visible": self.visible,
        }
        if self.description is not None:
            body["description"] = self.description
        if self.interaction is not None:
            body["interaction"] = self.interaction
        if self.icon is not None:
            body["icon"] = _to_plain(self.icon)
        if self.icon_position is not None:
            body["iconPosition"] = self.icon_position
        if self.style is not None:
            body["style"] = _to_plain(self.style)
        return body


@dataclass
class AppStudioPersistSettings:
    """Persist settings for an AppStudio app."""

    data_app_id: int
    persist_filters_enabled: bool = False
    persist_interactions_enabled: bool = False
    persist_date_enabled: bool = False
    persist_variables_enabled: bool = False
    persisted_columns: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, dd) -> AppStudioPersistSettings:
        if dd is None:
            return None
        return cls(
            data_app_id=dd.dataAppId,
            persist_filters_enabled=dd.persistFiltersEnabled or False,
            persist_interactions_enabled=dd.persistInteractionsEnabled or False,
            persist_date_enabled=dd.persistDateEnabled or False,
            persist_variables_enabled=dd.persistVariablesEnabled or False,
            persisted_columns=dd.persistedColumns or [],
        )

    def get_body(self) -> dict:
        return {
            "dataAppId": self.data_app_id,
            "persistFiltersEnabled": self.persist_filters_enabled,
            "persistInteractionsEnabled": self.persist_interactions_enabled,
            "persistDateEnabled": self.persist_date_enabled,
            "persistVariablesEnabled": self.persist_variables_enabled,
            "persistedColumns": self.persisted_columns,
        }


@dataclass
class AppStudioViewRef:
    """Reference to a view (page) within an AppStudio app.

    This is a lightweight reference — the actual DomoPage is fetched
    separately via the Views manager.
    """

    view_id: int
    title: str
    parent_view_id: int = 0
    view_order: int = 1
    visible: bool = True
    children: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, dd) -> AppStudioViewRef:
        return cls(
            view_id=dd.viewId,
            title=dd.title,
            parent_view_id=dd.parentViewId or 0,
            view_order=dd.viewOrder or 1,
            visible=dd.visible if dd.visible is not None else True,
            children=dd.children or [],
        )

    def get_body(self) -> dict:
        return {
            "viewId": self.view_id,
            "title": self.title,
            "parentViewId": self.parent_view_id,
            "viewOrder": self.view_order,
            "visible": self.visible,
            "view": None,
            "layout": None,
            "children": self.children,
        }


@dataclass
class AppStudioDefinition:
    """Typed representation of the v1/dataapps API response.

    Contains app-level metadata: title, theme, navigation, views, etc.
    Use via DomoAppStudio.Definition.get() / .update().
    """

    data_app_id: int
    title: str
    enabled: bool = True
    locked: bool = False
    description: str | None = None
    landing_view_id: int | None = None
    nav_orientation: str = "TOP"
    show_domo_navigation: bool = True
    show_logo: bool = False
    show_navigation: bool = True
    show_title: bool = True
    app_type: str = "app"
    theme: dict | None = None
    navigations: list[AppStudioNavigation] = field(default_factory=list)
    views: list[AppStudioViewRef] = field(default_factory=list)
    persist_settings: AppStudioPersistSettings | None = None
    owners: list[dict] = field(default_factory=list)
    icon_data_file_id: int = 0
    nav_icon_data_file_id: int | None = None

    @classmethod
    def from_dict(cls, dd) -> AppStudioDefinition:
        if isinstance(dd, dict):
            dd = util_dd.DictDot(dd)

        obj = cls(
            data_app_id=dd.dataAppId,
            title=dd.title,
            enabled=dd.enabled if dd.enabled is not None else True,
            locked=dd.locked or False,
            description=dd.description,
            landing_view_id=dd.landingViewId,
            nav_orientation=dd.navOrientation or "TOP",
            show_domo_navigation=dd.showDomoNavigation
            if dd.showDomoNavigation is not None
            else True,
            show_logo=dd.showLogo or False,
            show_navigation=dd.showNavigation
            if dd.showNavigation is not None
            else True,
            show_title=dd.showTitle if dd.showTitle is not None else True,
            app_type=dd.type or "app",
            theme=_to_plain(dd.theme) if dd.theme else None,
            owners=_to_plain(dd.owners or []),
            icon_data_file_id=dd.iconDataFileId or 0,
            nav_icon_data_file_id=dd.navIconDataFileId,
        )

        if dd.navigations:
            obj.navigations = [AppStudioNavigation.from_dict(n) for n in dd.navigations]

        if dd.views:
            obj.views = [AppStudioViewRef.from_dict(v) for v in dd.views]

        if dd.persistSettings:
            obj.persist_settings = AppStudioPersistSettings.from_dict(
                dd.persistSettings
            )

        return obj

    def apply_preset(self, preset: AppStudioStylePreset) -> AppStudioDefinition:
        """Apply a style preset to this definition.

        Mutates the definition in-place and returns it for chaining.

        Sets:
            - nav_orientation
            - show_domo_navigation
            - show_logo
            - show_title
            - theme (updated with background_color, text_color and dark_mode)

        Args:
            preset: The style preset to apply.

        Returns:
            This definition, mutated in-place.
        """
        self.nav_orientation = preset.nav_orientation
        self.show_domo_navigation = preset.show_domo_navigation
        self.show_logo = preset.show_logo
        self.show_title = preset.show_title

        if self.theme is None:
            self.theme = {}

        self.theme["backgroundColor"] = preset.background_color
        self.theme["textColor"] = preset.text_color
        self.theme["darkMode"] = preset.dark_mode

        return self

    def get_body(self) -> dict:
        body = {
            "dataAppId": self.data_app_id,
            "title": self.title,
            "enabled": self.enabled,
            "locked": self.locked,
            "landingViewId": self.landing_view_id,
            "navOrientation": self.nav_orientation,
            "showDomoNavigation": self.show_domo_navigation,
            "showLogo": self.show_logo,
            "showNavigation": self.show_navigation,
            "showTitle": self.show_title,
            "type": self.app_type,
            "iconDataFileId": self.icon_data_file_id,
            "owners": self.owners,
        }

        if self.description is not None:
            body["description"] = self.description
        if self.theme is not None:
            body["theme"] = self.theme
        if self.nav_icon_data_file_id is not None:
            body["navIconDataFileId"] = self.nav_icon_data_file_id
        if self.persist_settings is not None:
            body["persistSettings"] = self.persist_settings.get_body()

        body["navigations"] = [n.get_body() for n in self.navigations]
        body["views"] = [v.get_body() for v in self.views]

        return body


# ============================================================================
# DomoAppStudio_DefinitionManager — app-level metadata
# ============================================================================


@dataclass
class DomoAppStudio_DefinitionManager(DomoSubEntity):
    """Manager for app-level metadata (title, theme, navigation, views).

    Usage:
        app = await DomoAppStudio.get_by_id(auth=auth, appstudio_id='178148620')
        await app.Definition.get()
        app.Definition.title  # "Dynamic card rendering"
        app.Definition.update()  # push current state
    """

    definition: AppStudioDefinition | None = None

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> AppStudioDefinition:
        """Fetch the app definition from the v1/dataapps API.

        Args:
            context: Optional RouteContext for request configuration
            **context_kwargs: Additional context parameters

        Returns:
            AppStudioDefinition with typed access to all app metadata
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await appstudio_routes.get_appstudio_by_id(
            auth=self.parent.auth,
            appstudio_id=str(self.parent.id),
            context=context,
        )

        self.definition = AppStudioDefinition.from_dict(res.response)
        return self.definition

    async def update(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Push the current definition state to the v1/dataapps API.

        Args:
            context: Optional RouteContext for request configuration
            **context_kwargs: Additional context parameters

        Returns:
            True if successful, raises AppStudio_CRUD_Error otherwise
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if not self.definition:
            raise ValueError("Definition not loaded. Call get() first.")

        res = await appstudio_routes.update_appstudio(
            auth=self.parent.auth,
            appstudio_id=str(self.parent.id),
            body=self.definition.get_body(),
            context=context,
        )

        return res.is_success

    async def apply_style(
        self,
        preset=None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> AppStudioDefinition:
        """Apply a style preset to the app definition and save.

        Fetches the definition if not already loaded, applies the preset,
        and saves the updated definition to the API.

        Args:
            preset: An AppStudioStylePreset instance. Defaults to MINIMAL_LIGHT.
            context: Optional RouteContext for request configuration
            **context_kwargs: Additional context parameters

        Returns:
            The updated AppStudioDefinition.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        preset = preset or MINIMAL_LIGHT

        if not self.definition:
            await self.get(context=context)

        self.definition.apply_preset(preset)
        await self.update(context=context)

        return self.definition


# ============================================================================
# DomoAppStudio_ViewsManager — view management via DomoPage composition
# ============================================================================


@dataclass
class DomoAppStudio_ViewsManager(DomoSubEntity):
    """Manager for AppStudio views as DomoPage instances.

    Each view in an AppStudio app IS a page — this manager fetches
    view IDs from the app definition and hydrates them as DomoPage objects,
    giving you full access to Layout.get(), Layout.swap_cards(), etc.

    Usage:
        app = await DomoAppStudio.get_by_id(auth=auth, appstudio_id='178148620')
        await app.Views.get()
        for view in app.Views.views:
            print(f'View: {view.title} (page_id={view.id})')
            await view.Layout.get()
            await view.Layout.swap_cards({0: 123456})
    """

    views: list[Any] = field(default_factory=list)  # list[DomoPage]

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Fetch all views as DomoPage instances.

        Requires that the app definition has been loaded (via Definition.get()
        or get_by_id). Hydrates each view_id into a full DomoPage.

        Args:
            context: Optional RouteContext for request configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoPage instances, one per view
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Get view IDs from the definition
        if not self.parent.Definition or not self.parent.Definition.definition:
            await self.parent.Definition.get(context=context)

        view_refs = self.parent.Definition.definition.views
        if not view_refs:
            self.views = []
            return self.views

        # Hydrate each view as a DomoPage
        self.views = []
        for view_ref in view_refs:
            page = await dp_core.DomoPage.get_by_id(
                auth=self.parent.auth,
                page_id=str(view_ref.view_id),
                include_layout=True,
                context=context,
            )
            self.views.append(page)

        return self.views
