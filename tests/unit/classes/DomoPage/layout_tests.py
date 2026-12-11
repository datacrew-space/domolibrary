"""Unit tests for PageLayoutContent round-trip fidelity.

Verifies that from_dict(raw) → get_body() → from_dict(body) → get_body()
preserves all fields for every content type.
"""

import pytest

from domolibrary.classes.DomoPage.layout import (
    PageLayoutContent,
)
from domolibrary.utils.DictDot import DictDot


# ============================================================================
# Fixtures: anonymized raw API responses for each content type
# ============================================================================

CARD_RAW = {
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
    "hideFooter": True,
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
    "style": {"sourceId": "ca3", "textColor": "light"},
}

CARD_RAW_NO_STYLE = {
    "acceptDateFilter": True,
    "acceptFilters": True,
    "acceptSegments": True,
    "cardId": 789012,
    "cardUrn": "789012",
    "compactInteractionDefault": True,
    "contentKey": 7,
    "fitToFrame": False,
    "hasSummary": False,
    "hideBorder": False,
    "hideDescription": True,
    "hideFooter": True,
    "hideMargins": False,
    "hideSummary": False,
    "hideTimeframe": False,
    "hideTitle": False,
    "hideWrench": False,
    "id": 101,
    "summaryNumberOnly": False,
    "type": "CARD",
    "editInAppViewer": True,
    "showMoreContent": False,
}

BUTTON_RAW = {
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
    "text": "Play Video",
    "type": "BUTTON",
}

TABS_RAW = {
    "id": 300,
    "contentKey": 1,
    "compactInteractionDefault": True,
    "style": {
        "sourceId": None,
        "textColor": "light",
        "background": None,
        "isDynamic": None,
        "density": None,
        "margin": None,
    },
    "tabType": "TAB",
    "collapsible": False,
    "hideTitle": False,
    "type": "TABS",
}

TAB_CONTENT_RAW = {
    "id": 301,
    "contentKey": 3,
    "compactInteractionDefault": True,
    "text": "Results",
    "icon": {"value": "chart-bar-horizontal", "size": "DEFAULT"},
    "iconPosition": "LEFT",
    "type": "TAB_CONTENT",
}

VARIABLE_RAW = {
    "acceptDateFilter": True,
    "acceptFilters": True,
    "acceptSegments": True,
    "cardId": None,
    "cardUrn": None,
    "compactInteractionDefault": True,
    "contentKey": 17,
    "fitToFrame": False,
    "hasSummary": False,
    "hideBorder": False,
    "hideDescription": True,
    "hideFooter": True,
    "hideMargins": False,
    "hideSummary": False,
    "hideTimeframe": False,
    "hideTitle": True,
    "hideWrench": False,
    "id": 400,
    "summaryNumberOnly": False,
    "type": "VARIABLE",
    "editInAppViewer": True,
    "showMoreContent": False,
}

FORM_RAW = {
    "acceptDateFilter": None,
    "acceptFilters": None,
    "acceptSegments": None,
    "cardId": None,
    "cardUrn": None,
    "compactInteractionDefault": True,
    "contentKey": 22,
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
    "id": 500,
    "summaryNumberOnly": None,
    "type": "FORM",
}

HEADER_RAW = {
    "acceptDateFilter": None,
    "acceptFilters": None,
    "acceptSegments": None,
    "compactInteractionDefault": True,
    "contentKey": 235,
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
    "id": None,
    "summaryNumberOnly": None,
    "text": "Appendix",
    "type": "HEADER",
}


# ============================================================================
# Tests: from_dict parses without error for all content types
# ============================================================================


@pytest.mark.unit
class TestPageLayoutContentFromDict:
    """Test that from_dict parses all content types without error."""

    @pytest.mark.parametrize(
        "raw,name",
        [
            (CARD_RAW, "CARD"),
            (CARD_RAW_NO_STYLE, "CARD_no_style"),
            (BUTTON_RAW, "BUTTON"),
            (TABS_RAW, "TABS"),
            (TAB_CONTENT_RAW, "TAB_CONTENT"),
            (VARIABLE_RAW, "VARIABLE"),
            (FORM_RAW, "FORM"),
            (HEADER_RAW, "HEADER"),
        ],
    )
    def test_from_dict_parses(self, raw, name):
        dd = DictDot(raw)
        content = PageLayoutContent.from_dict(dd)
        assert content is not None
        assert content.type == raw["type"]
        assert content.content_key == raw["contentKey"]

    def test_card_has_style(self):
        dd = DictDot(CARD_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.style is not None
        assert content.style["sourceId"] == "ca3"
        assert content.style["textColor"] == "light"

    def test_card_no_style(self):
        dd = DictDot(CARD_RAW_NO_STYLE)
        content = PageLayoutContent.from_dict(dd)
        assert content.style is None

    def test_tabs_fields(self):
        dd = DictDot(TABS_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.tab_type == "TAB"
        assert content.collapsible is False
        assert content.style is not None
        assert content.style["textColor"] == "light"
        assert content.hide_title is False

    def test_tab_content_fields(self):
        dd = DictDot(TAB_CONTENT_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.text == "Results"
        assert content.icon is not None
        assert content.icon["value"] == "chart-bar-horizontal"
        assert content.icon_position == "LEFT"

    def test_button_has_text(self):
        dd = DictDot(BUTTON_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.text == "Play Video"
        assert content.card_id is None

    def test_header_null_id(self):
        dd = DictDot(HEADER_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.id is None
        assert content.text == "Appendix"

    def test_variable_display_flags_are_bool(self):
        dd = DictDot(VARIABLE_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.accept_date_filter is True
        assert content.hide_title is True
        assert content.edit_in_app_viewer is True

    def test_form_flags_are_null(self):
        dd = DictDot(FORM_RAW)
        content = PageLayoutContent.from_dict(dd)
        assert content.accept_date_filter is None
        assert content.card_id is None
        assert content.fit_to_frame is None


# ============================================================================
# Tests: round-trip fidelity (from_dict → get_body → from_dict → get_body)
# ============================================================================


@pytest.mark.unit
class TestPageLayoutContentRoundTrip:
    """Test that from_dict → get_body → from_dict → get_body preserves all fields."""

    @pytest.mark.parametrize(
        "raw,name",
        [
            (CARD_RAW, "CARD"),
            (CARD_RAW_NO_STYLE, "CARD_no_style"),
            (BUTTON_RAW, "BUTTON"),
            (TABS_RAW, "TABS"),
            (TAB_CONTENT_RAW, "TAB_CONTENT"),
            (VARIABLE_RAW, "VARIABLE"),
            (FORM_RAW, "FORM"),
            (HEADER_RAW, "HEADER"),
        ],
    )
    def test_round_trip_body_equality(self, raw, name):
        """First get_body() output should equal second get_body() output."""
        # First pass
        dd1 = DictDot(raw)
        content1 = PageLayoutContent.from_dict(dd1)
        body1 = content1.get_body()

        # Second pass (from the body output)
        dd2 = DictDot(body1)
        content2 = PageLayoutContent.from_dict(dd2)
        body2 = content2.get_body()

        assert body1 == body2, f"Round-trip mismatch for {name}: {body1} != {body2}"

    def test_card_style_preserved(self):
        dd = DictDot(CARD_RAW)
        content = PageLayoutContent.from_dict(dd)
        body = content.get_body()
        assert "style" in body
        assert body["style"]["sourceId"] == "ca3"

    def test_tabs_type_specific_fields_in_body(self):
        dd = DictDot(TABS_RAW)
        content = PageLayoutContent.from_dict(dd)
        body = content.get_body()
        assert body["tabType"] == "TAB"
        assert body["collapsible"] is False
        assert "style" in body
        assert body["style"]["textColor"] == "light"

    def test_tab_content_icon_in_body(self):
        dd = DictDot(TAB_CONTENT_RAW)
        content = PageLayoutContent.from_dict(dd)
        body = content.get_body()
        assert "icon" in body
        assert body["icon"]["value"] == "chart-bar-horizontal"
        assert body["iconPosition"] == "LEFT"

    def test_card_no_style_omits_from_body(self):
        dd = DictDot(CARD_RAW_NO_STYLE)
        content = PageLayoutContent.from_dict(dd)
        body = content.get_body()
        assert "style" not in body

    def test_button_no_type_specific_fields_in_body(self):
        dd = DictDot(BUTTON_RAW)
        content = PageLayoutContent.from_dict(dd)
        body = content.get_body()
        assert "tabType" not in body
        assert "collapsible" not in body
        assert "style" not in body
        assert "icon" not in body
        assert "iconPosition" not in body
