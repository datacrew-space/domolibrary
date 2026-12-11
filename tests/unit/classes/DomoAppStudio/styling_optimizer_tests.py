"""Unit tests for AppStudio styling optimizer.

Tests the style presets, apply functions, and round-trip serialization
through from_dict → apply_preset → get_body.
"""

import pytest

from domolibrary.classes.DomoAppStudio.definition import AppStudioDefinition
from domolibrary.classes.DomoAppStudio.styling_optimizer import (
    AppStudioStylePreset,
    DENSE,
    EXECUTIVE,
    MINIMAL_DARK,
    MINIMAL_LIGHT,
    PRESETS,
    apply_preset_to_definition,
    apply_preset_to_layout,
    get_preset_by_name,
)
from domolibrary.classes.DomoPage.layout import (
    PageLayout,
)
from domolibrary.utils.DictDot import DictDot


# ============================================================================
# Fixtures: sample raw API data
# ============================================================================

DEFINITION_RAW = {
    "dataAppId": 100,
    "title": "Test App",
    "enabled": True,
    "locked": False,
    "landingViewId": 200,
    "navOrientation": "TOP",
    "showDomoNavigation": True,
    "showLogo": False,
    "showNavigation": True,
    "showTitle": True,
    "type": "app",
    "iconDataFileId": 0,
    "owners": [],
    "navigations": [],
    "views": [],
}


BACKGROUND_RAW = {
    "id": 1,
    "cropHeight": 0,
    "cropWidth": 0,
    "x": 0,
    "y": "0",
    "dataFileId": 0,
    "imageBrightness": 0,
    "imageHeight": 0,
    "imageWidth": 0,
    "selectedColor": "#F5F5F5",
    "textColor": "#666666",
    "type": "COLOR",
    "darkMode": False,
    "alpha": 1,
    "src": "",
}

CARD_CONTENT_RAW = {
    "acceptDateFilter": True,
    "acceptFilters": True,
    "acceptSegments": True,
    "cardId": 123456,
    "cardUrn": "123456",
    "compactInteractionDefault": True,
    "contentKey": 0,
    "fitToFrame": False,
    "hasSummary": False,
    "hideBorder": False,
    "hideDescription": True,
    "hideFooter": False,
    "hideMargins": False,
    "hideSummary": False,
    "hideTimeframe": False,
    "hideTitle": False,
    "hideWrench": False,
    "id": 100,
    "summaryNumberOnly": False,
    "type": "CARD",
    "editInAppViewer": True,
    "showMoreContent": False,
}

BUTTON_CONTENT_RAW = {
    "acceptDateFilter": None,
    "acceptFilters": None,
    "acceptSegments": None,
    "cardId": None,
    "cardUrn": None,
    "compactInteractionDefault": True,
    "contentKey": 1,
    "fitToFrame": None,
    "hasSummary": None,
    "hideBorder": None,
    "hideDescription": None,
    "hideFooter": None,
    "hideMargins": None,
    "hideSummary": None,
    "hideTimeframe": None,
    "hideTitle": None,
    "hideWrench": None,
    "id": 200,
    "summaryNumberOnly": None,
    "text": "Click Me",
    "type": "BUTTON",
}

LAYOUT_RAW = {
    "layoutId": "layout-1",
    "pageUrn": 200,
    "printFriendly": False,
    "enabled": True,
    "isDynamic": False,
    "hasPageBreaks": False,
    "content": [CARD_CONTENT_RAW, BUTTON_CONTENT_RAW],
    "standard": {
        "aspectRatio": 1.0,
        "width": 1200,
        "frameMargin": 0,
        "framePadding": 0,
        "type": "freeform",
        "template": [],
    },
    "compact": {
        "aspectRatio": 1.0,
        "width": 800,
        "frameMargin": 0,
        "framePadding": 0,
        "type": "freeform",
        "template": [],
    },
    "background": BACKGROUND_RAW,
}


# ============================================================================
# Tests: Preset dataclass
# ============================================================================


@pytest.mark.unit
class TestAppStudioStylePreset:
    """Test the AppStudioStylePreset dataclass."""

    def test_default_values(self):
        preset = AppStudioStylePreset(name="test")
        assert preset.name == "test"
        assert preset.nav_orientation == "TOP"
        assert preset.show_domo_navigation is False
        assert preset.show_logo is True
        assert preset.show_title is True
        assert preset.background_color == "#FFFFFF"
        assert preset.text_color == "#333333"
        assert preset.dark_mode is False
        assert preset.hide_borders is True
        assert preset.hide_margins is True
        assert preset.hide_footers is True
        assert preset.fit_to_frame is True
        assert preset.card_spacing == 4

    def test_custom_values(self):
        preset = AppStudioStylePreset(
            name="custom",
            nav_orientation="LEFT",
            show_domo_navigation=True,
            background_color="#000000",
            text_color="#FFFFFF",
            dark_mode=True,
            hide_borders=False,
            card_spacing=10,
        )
        assert preset.nav_orientation == "LEFT"
        assert preset.show_domo_navigation is True
        assert preset.background_color == "#000000"
        assert preset.dark_mode is True
        assert preset.hide_borders is False
        assert preset.card_spacing == 10


# ============================================================================
# Tests: Built-in presets
# ============================================================================


@pytest.mark.unit
class TestBuiltInPresets:
    """Test the built-in style presets."""

    def test_minimal_light_preset(self):
        assert MINIMAL_LIGHT.name == "MINIMAL_LIGHT"
        assert MINIMAL_LIGHT.nav_orientation == "TOP"
        assert MINIMAL_LIGHT.show_domo_navigation is False
        assert MINIMAL_LIGHT.background_color == "#FFFFFF"
        assert MINIMAL_LIGHT.dark_mode is False
        assert MINIMAL_LIGHT.hide_borders is True
        assert MINIMAL_LIGHT.hide_margins is True
        assert MINIMAL_LIGHT.hide_footers is True
        assert MINIMAL_LIGHT.fit_to_frame is True

    def test_minimal_dark_preset(self):
        assert MINIMAL_DARK.name == "MINIMAL_DARK"
        assert MINIMAL_DARK.background_color == "#1A1A2E"
        assert MINIMAL_DARK.text_color == "#E0E0E0"
        assert MINIMAL_DARK.dark_mode is True
        assert MINIMAL_DARK.hide_borders is True

    def test_executive_preset(self):
        assert EXECUTIVE.name == "EXECUTIVE"
        assert EXECUTIVE.nav_orientation == "LEFT"
        assert EXECUTIVE.show_logo is True
        assert EXECUTIVE.hide_borders is False
        assert EXECUTIVE.hide_margins is False
        assert EXECUTIVE.hide_footers is True
        assert EXECUTIVE.card_spacing == 8

    def test_dense_preset(self):
        assert DENSE.name == "DENSE"
        assert DENSE.nav_orientation == "TOP"
        assert DENSE.show_logo is False
        assert DENSE.show_title is False
        assert DENSE.hide_borders is False
        assert DENSE.hide_margins is False
        assert DENSE.hide_footers is False
        assert DENSE.card_spacing == 2

    def test_presets_dict_contains_all(self):
        assert "MINIMAL_LIGHT" in PRESETS
        assert "MINIMAL_DARK" in PRESETS
        assert "EXECUTIVE" in PRESETS
        assert "DENSE" in PRESETS
        assert len(PRESETS) == 4

    def test_presets_are_style_preset_instances(self):
        for name, preset in PRESETS.items():
            assert isinstance(preset, AppStudioStylePreset)
            assert preset.name == name


# ============================================================================
# Tests: get_preset_by_name
# ============================================================================


@pytest.mark.unit
class TestGetPresetByName:
    """Test the get_preset_by_name lookup function."""

    def test_exact_name(self):
        preset = get_preset_by_name("MINIMAL_LIGHT")
        assert preset is MINIMAL_LIGHT

    def test_case_insensitive(self):
        preset = get_preset_by_name("minimal_light")
        assert preset is MINIMAL_LIGHT

    def test_mixed_case(self):
        preset = get_preset_by_name("Minimal_Dark")
        assert preset is MINIMAL_DARK

    def test_unknown_raises(self):
        with pytest.raises(ValueError, match="Unknown preset"):
            get_preset_by_name("nonexistent")

    def test_error_message_lists_available(self):
        with pytest.raises(ValueError, match="MINIMAL_LIGHT"):
            get_preset_by_name("bad_name")


# ============================================================================
# Tests: apply_preset_to_definition
# ============================================================================


@pytest.mark.unit
class TestApplyPresetToDefinition:
    """Test apply_preset_to_definition function."""

    def _make_definition(self) -> AppStudioDefinition:
        dd = DictDot(DEFINITION_RAW)
        return AppStudioDefinition.from_dict(dd)

    def test_sets_nav_orientation(self):
        definition = self._make_definition()
        apply_preset_to_definition(definition, EXECUTIVE)
        assert definition.nav_orientation == "LEFT"

    def test_sets_show_domo_navigation(self):
        definition = self._make_definition()
        assert definition.show_domo_navigation is True  # from raw
        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        assert definition.show_domo_navigation is False

    def test_sets_show_logo(self):
        definition = self._make_definition()
        assert definition.show_logo is False  # from raw
        apply_preset_to_definition(definition, EXECUTIVE)
        assert definition.show_logo is True

    def test_sets_show_title(self):
        definition = self._make_definition()
        apply_preset_to_definition(definition, DENSE)
        assert definition.show_title is False

    def test_creates_theme_if_none(self):
        definition = self._make_definition()
        assert definition.theme is None
        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        assert definition.theme is not None
        assert definition.theme["backgroundColor"] == "#FFFFFF"
        assert definition.theme["textColor"] == "#333333"
        assert definition.theme["darkMode"] is False

    def test_updates_existing_theme(self):
        definition = self._make_definition()
        definition.theme = {"backgroundColor": "#old", "textColor": "#old"}
        apply_preset_to_definition(definition, MINIMAL_DARK)
        assert definition.theme["backgroundColor"] == "#1A1A2E"
        assert definition.theme["textColor"] == "#E0E0E0"
        assert definition.theme["darkMode"] is True

    def test_preserves_other_theme_keys(self):
        definition = self._make_definition()
        definition.theme = {"backgroundColor": "#old", "customKey": "preserved"}
        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        assert definition.theme["customKey"] == "preserved"

    def test_returns_same_definition(self):
        definition = self._make_definition()
        result = apply_preset_to_definition(definition, MINIMAL_LIGHT)
        assert result is definition

    def test_dark_mode_preset(self):
        definition = self._make_definition()
        apply_preset_to_definition(definition, MINIMAL_DARK)
        assert definition.theme["darkMode"] is True
        assert definition.theme["backgroundColor"] == "#1A1A2E"

    def test_get_body_after_apply_includes_changes(self):
        definition = self._make_definition()
        apply_preset_to_definition(definition, EXECUTIVE)
        body = definition.get_body()
        assert body["navOrientation"] == "LEFT"
        assert body["showDomoNavigation"] is False
        assert body["showLogo"] is True
        assert body["theme"]["backgroundColor"] == "#FFFFFF"


# ============================================================================
# Tests: apply_preset_to_layout
# ============================================================================


@pytest.mark.unit
class TestApplyPresetToLayout:
    """Test apply_preset_to_layout function."""

    def _make_layout(self) -> PageLayout:
        dd = DictDot(LAYOUT_RAW)
        return PageLayout.from_dict(dd)

    def test_sets_background_color(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_DARK)
        assert layout.background.selected_color == "#1A1A2E"

    def test_sets_text_color(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_DARK)
        assert layout.background.text_color == "#E0E0E0"

    def test_sets_dark_mode(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_DARK)
        assert layout.background.is_darkMode is True

    def test_sets_card_hide_border(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.hide_border is False  # from raw
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert card.hide_border is True

    def test_sets_card_hide_margins(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.hide_margins is False  # from raw
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert card.hide_margins is True

    def test_sets_card_hide_footer(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.hide_footer is False  # from raw
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert card.hide_footer is True

    def test_sets_card_fit_to_frame(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.fit_to_frame is False  # from raw
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert card.fit_to_frame is True

    def test_does_not_modify_button_content(self):
        layout = self._make_layout()
        button = next(c for c in layout.content if c.type == "BUTTON")
        original_text = button.text
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert button.text == original_text
        # BUTTON flags should remain None (not overridden)
        assert button.hide_border is None

    def test_executive_preset_keeps_borders(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        apply_preset_to_layout(layout, EXECUTIVE)
        assert card.hide_border is False
        assert card.hide_margins is False

    def test_dense_preset_keeps_footers(self):
        layout = self._make_layout()
        card = next(c for c in layout.content if c.type == "CARD")
        apply_preset_to_layout(layout, DENSE)
        assert card.hide_footer is False

    def test_returns_same_layout(self):
        layout = self._make_layout()
        result = apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert result is layout

    def test_handles_none_background(self):
        """Layout with no background should not crash."""
        layout = self._make_layout()
        layout.background = None
        # Should not raise
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        # Card content should still be updated
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.hide_border is True

    def test_handles_empty_content(self):
        """Layout with no content should not crash."""
        layout = self._make_layout()
        layout.content = []
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert layout.background.selected_color == "#FFFFFF"


# ============================================================================
# Tests: round-trip serialization after apply_preset
# ============================================================================


@pytest.mark.unit
class TestRoundTripAfterApplyPreset:
    """Test that from_dict → apply_preset → get_body → from_dict → get_body
    preserves all fields (round-trip fidelity after preset application).
    """

    def _make_layout(self) -> PageLayout:
        dd = DictDot(LAYOUT_RAW)
        return PageLayout.from_dict(dd)

    def test_layout_round_trip_after_minimal_light(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_LIGHT)

        body1 = layout.get_body()
        dd2 = DictDot(body1)
        layout2 = PageLayout.from_dict(dd=dd2)
        body2 = layout2.get_body()

        assert body1 == body2

    def test_layout_round_trip_after_minimal_dark(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_DARK)

        body1 = layout.get_body()
        dd2 = DictDot(body1)
        layout2 = PageLayout.from_dict(dd=dd2)
        body2 = layout2.get_body()

        assert body1 == body2

    def test_layout_round_trip_after_executive(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, EXECUTIVE)

        body1 = layout.get_body()
        dd2 = DictDot(body1)
        layout2 = PageLayout.from_dict(dd=dd2)
        body2 = layout2.get_body()

        assert body1 == body2

    def test_layout_round_trip_after_dense(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, DENSE)

        body1 = layout.get_body()
        dd2 = DictDot(body1)
        layout2 = PageLayout.from_dict(dd=dd2)
        body2 = layout2.get_body()

        assert body1 == body2

    def test_definition_round_trip_after_apply(self):
        dd = DictDot(DEFINITION_RAW)
        definition = AppStudioDefinition.from_dict(dd)
        apply_preset_to_definition(definition, EXECUTIVE)

        body1 = definition.get_body()
        dd2 = DictDot(body1)
        definition2 = AppStudioDefinition.from_dict(dd2)
        body2 = definition2.get_body()

        assert body1 == body2

    def test_background_color_in_round_trip_body(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_DARK)

        body = layout.get_body()
        assert body["background"]["selectedColor"] == "#1A1A2E"
        assert body["background"]["textColor"] == "#E0E0E0"
        assert body["background"]["darkMode"] is True

    def test_card_flags_in_round_trip_body(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_LIGHT)

        body = layout.get_body()
        card_body = next(c for c in body["content"] if c["type"] == "CARD")
        assert card_body["hideBorder"] is True
        assert card_body["hideMargins"] is True
        assert card_body["hideFooter"] is True
        assert card_body["fitToFrame"] is True

    def test_button_unmodified_in_round_trip_body(self):
        layout = self._make_layout()
        apply_preset_to_layout(layout, MINIMAL_LIGHT)

        body = layout.get_body()
        button_body = next(c for c in body["content"] if c["type"] == "BUTTON")
        assert button_body["text"] == "Click Me"


# ============================================================================
# Tests: preset application is idempotent
# ============================================================================


@pytest.mark.unit
class TestIdempotentApply:
    """Test that applying the same preset twice gives the same result."""

    def test_definition_idempotent(self):
        dd = DictDot(DEFINITION_RAW)
        definition = AppStudioDefinition.from_dict(dd)
        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        body1 = definition.get_body()

        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        body2 = definition.get_body()

        assert body1 == body2

    def test_layout_idempotent(self):
        dd = DictDot(LAYOUT_RAW)
        layout = PageLayout.from_dict(dd=dd)
        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        body1 = layout.get_body()

        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        body2 = layout.get_body()

        assert body1 == body2


# ============================================================================
# Tests: switching between presets
# ============================================================================


@pytest.mark.unit
class TestSwitchPresets:
    """Test that switching from one preset to another updates all fields."""

    def test_switch_light_to_dark(self):
        dd = DictDot(DEFINITION_RAW)
        definition = AppStudioDefinition.from_dict(dd)

        apply_preset_to_definition(definition, MINIMAL_LIGHT)
        assert definition.theme["darkMode"] is False

        apply_preset_to_definition(definition, MINIMAL_DARK)
        assert definition.theme["darkMode"] is True
        assert definition.theme["backgroundColor"] == "#1A1A2E"

    def test_switch_layout_light_to_dark(self):
        dd = DictDot(LAYOUT_RAW)
        layout = PageLayout.from_dict(dd=dd)

        apply_preset_to_layout(layout, MINIMAL_LIGHT)
        assert layout.background.is_darkMode is False
        assert layout.background.selected_color == "#FFFFFF"

        apply_preset_to_layout(layout, MINIMAL_DARK)
        assert layout.background.is_darkMode is True
        assert layout.background.selected_color == "#1A1A2E"

    def test_switch_executive_to_dense(self):
        dd = DictDot(LAYOUT_RAW)
        layout = PageLayout.from_dict(dd=dd)

        apply_preset_to_layout(layout, EXECUTIVE)
        card = next(c for c in layout.content if c.type == "CARD")
        assert card.hide_border is False
        assert card.hide_margins is False

        apply_preset_to_layout(layout, DENSE)
        assert card.hide_border is False
        assert card.hide_margins is False
        assert card.hide_footer is False
