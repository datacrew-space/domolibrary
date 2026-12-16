"""Page layout and content management subentity."""

__all__ = [
    "DomoPageLayout",
    "PageLayout",
    "PageLayoutBackground",
    "PageLayoutCompact",
    "PageLayoutContent",
    "PageLayoutStandard",
    "PageLayoutTemplate",
]

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...client.trace_scope import within_trace
from ...routes.page import core as page_routes_core
from ...routes.page import crud as page_routes_crud
from ...utils import (
    DictDot as util_dd,
)
from ...utils import (
    chunk_execution as dmce,
)
from ...utils import (
    convert as dmcv,
)

# ============================================================================
# Layout dataclasses (previously in page_content.py)
# ============================================================================


def _to_plain(obj):
    """Recursively convert DictDot objects to plain dicts for JSON serialization."""
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_plain(item) for item in obj]
    return obj


@dataclass
class PageLayoutTemplate:
    content_key: int
    x: int
    y: int
    width: int
    height: int
    type: str
    virtual: bool
    virtual_appendix: bool
    # Nested grid children (empty for flat layouts; populated for grouped/nested slots).
    children: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, dd):
        return cls(
            content_key=dd.contentKey,
            x=dd.x,
            y=dd.y,
            width=dd.width,
            height=dd.height,
            type=dd.type,
            virtual=dd.virtual,
            virtual_appendix=dd.virtualAppendix,
            children=_to_plain(dd.children) if dd.children is not None else [],
        )

    def get_body(self):
        return {
            "contentKey": self.content_key,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "type": self.type,
            "virtual": self.virtual,
            "virtualAppendix": self.virtual_appendix,
            "children": self.children,
        }


@dataclass
class PageLayoutBackground:
    id: int
    crop_height: int
    crop_width: int
    x: int
    y: str
    data_file_id: int
    image_brightness: int
    image_height: int
    image_width: int
    selected_color: str
    text_color: str
    type: str
    is_darkMode: bool
    alpha: float
    src: str

    @classmethod
    def from_dict(cls, dd):
        if dd is not None:
            return cls(
                id=dd.id,
                crop_height=dd.cropHeight,
                crop_width=dd.cropWidth,
                x=dd.x,
                y=dd.y,
                data_file_id=dd.dataFileId,
                image_brightness=dd.imageBrightness,
                image_height=dd.imageHeight,
                image_width=dd.imageWidth,
                selected_color=dd.selectedColor,
                text_color=dd.textColor,
                type=dd.type,
                is_darkMode=dd.darkMode,
                alpha=dd.alpha,
                src=dd.src,
            )
        return None

    def get_body(self):
        return {
            "id": self.id,
            "cropHeight": self.crop_height,
            "cropWidth": self.crop_width,
            "x": self.x,
            "y": self.y,
            "dataFileId": self.data_file_id,
            "imageBrightness": self.image_brightness,
            "imageHeight": self.image_height,
            "imageWidth": self.image_width,
            "selectedColor": self.selected_color,
            "textColor": self.text_color,
            "type": self.type,
            "darkMode": self.is_darkMode,
            "alpha": self.alpha,
            "src": self.src,
        }


@dataclass
class PageLayoutContent:
    """A content slot in a page layout.

    Content types and their key fields:
    - CARD: has cardId/cardUrn, all display flags are bool, optional style dict
    - BUTTON: has text, most display flags are null
    - TABS: container for tab navigation, has tab_type/collapsible/style/hide_title
    - TAB_CONTENT: has text (tab label), icon, icon_position
    - VARIABLE: filter/variable control, display flags are bool
    - FORM: form input, most display flags are null
    - HEADER: has text (section label), display flags are bool, id can be null

    Type-specific fields (null for other types):
    - tab_type: TABS only — e.g. "TAB"
    - collapsible: TABS only — whether tabs can collapse
    - style: TABS and CARD — visual styling dict with sourceId, textColor, etc.
    - icon: TAB_CONTENT only — dict with value (icon name) and size
    - icon_position: TAB_CONTENT only — e.g. "LEFT"
    """

    # Identity
    content_key: int
    type: str  # CARD, BUTTON, TABS, TAB_CONTENT, VARIABLE, FORM, HEADER
    id: int | None  # null for HEADER types

    # Card reference (null for non-CARD types)
    card_id: int | None
    card_urn: str | None

    # Display text (BUTTON label, TAB_CONTENT label, HEADER text)
    text: str | None

    # Interaction flags (null for BUTTON/TABS/TAB_CONTENT/FORM, bool for CARD/VARIABLE/HEADER)
    accept_date_filter: bool | None
    accept_filters: bool | None
    accept_segments: bool | None
    compact_interaction_default: bool
    fit_to_frame: bool | None
    has_summary: bool | None
    hide_border: bool | None
    hide_description: bool | None
    hide_footer: bool | None
    hide_margins: bool | None
    hide_summary: bool | None
    hide_timeframe: bool | None
    hide_title: bool | None
    hide_wrench: bool | None
    summary_number_only: bool | None

    # App viewer flags (always present)
    edit_in_app_viewer: bool = True
    show_more_content: bool = False

    # Chart styling flag (bool for CARD, null for HEADER/BUTTON/etc.)
    chart_styles: bool | None = None

    # Background (optional)
    background_id: int | None = None
    background: PageLayoutBackground | None = None

    # Type-specific fields (null for other types)
    tab_type: str | None = None  # TABS only
    collapsible: bool | None = None  # TABS only
    style: dict | None = None  # TABS and CARD
    icon: dict | None = None  # TAB_CONTENT only
    icon_position: str | None = None  # TAB_CONTENT only

    # Variable control reference (VARIABLE only) — links the slot to a page
    # variable control defined on the page. Both id and urn carry the same value.
    variable_control_id: int | None = None
    variable_control_urn: str | None = None

    @classmethod
    def from_dict(cls, dd):
        return cls(
            content_key=dd.contentKey,
            type=dd.type,
            id=dd.id,
            card_id=dd.cardId,
            card_urn=dd.cardUrn,
            text=dd.text,
            accept_date_filter=dd.acceptDateFilter,
            accept_filters=dd.acceptFilters,
            accept_segments=dd.acceptSegments,
            compact_interaction_default=dd.compactInteractionDefault,
            fit_to_frame=dd.fitToFrame,
            has_summary=dd.hasSummary,
            hide_border=dd.hideBorder,
            hide_description=dd.hideDescription,
            hide_footer=dd.hideFooter,
            hide_margins=dd.hideMargins,
            hide_summary=dd.hideSummary,
            hide_timeframe=dd.hideTimeframe,
            hide_title=dd.hideTitle,
            hide_wrench=dd.hideWrench,
            summary_number_only=dd.summaryNumberOnly,
            edit_in_app_viewer=dd.editInAppViewer
            if dd.editInAppViewer is not None
            else True,
            show_more_content=dd.showMoreContent
            if dd.showMoreContent is not None
            else False,
            chart_styles=dd.chartStyles,
            background_id=dd.backgroundId,
            background=PageLayoutBackground.from_dict(dd=dd.background),
            # Type-specific fields
            tab_type=dd.tabType,
            collapsible=dd.collapsible,
            style=_to_plain(dd.style) if dd.style else None,
            icon=_to_plain(dd.icon) if dd.icon else None,
            icon_position=dd.iconPosition,
            variable_control_id=dd.variableControlId,
            variable_control_urn=dd.variableControlUrn,
        )

    def get_body(self):
        body = {
            "acceptDateFilter": self.accept_date_filter,
            "acceptFilters": self.accept_filters,
            "acceptSegments": self.accept_segments,
            "cardId": self.card_id,
            "cardUrn": self.card_urn,
            "compactInteractionDefault": self.compact_interaction_default,
            "contentKey": self.content_key,
            "fitToFrame": self.fit_to_frame,
            "hasSummary": self.has_summary,
            "hideBorder": self.hide_border,
            "hideDescription": self.hide_description,
            "hideFooter": self.hide_footer,
            "hideMargins": self.hide_margins,
            "hideSummary": self.hide_summary,
            "hideTimeframe": self.hide_timeframe,
            "hideTitle": self.hide_title,
            "hideWrench": self.hide_wrench,
            "id": self.id,
            "summaryNumberOnly": self.summary_number_only,
            "type": self.type,
            "editInAppViewer": self.edit_in_app_viewer,
            "showMoreContent": self.show_more_content,
        }

        if self.chart_styles is not None:
            body["chartStyles"] = self.chart_styles
        if self.text is not None:
            body["text"] = self.text
        if self.background_id is not None:
            body["backgroundId"] = self.background_id
        if self.background is not None:
            body["background"] = self.background.get_body()
        # Type-specific fields
        if self.tab_type is not None:
            body["tabType"] = self.tab_type
        if self.collapsible is not None:
            body["collapsible"] = self.collapsible
        if self.style is not None:
            body["style"] = self.style
        if self.icon is not None:
            body["icon"] = self.icon
        if self.icon_position is not None:
            body["iconPosition"] = self.icon_position
        if self.variable_control_id is not None:
            body["variableControlId"] = self.variable_control_id
        if self.variable_control_urn is not None:
            body["variableControlUrn"] = self.variable_control_urn
        return body


@dataclass
class PageLayoutStandard:
    aspect_ratio: float
    width: int
    frame_margin: int
    frame_padding: int
    type: str
    template: list[PageLayoutTemplate]

    @classmethod
    def from_dict(cls, dd):
        obj = cls(
            aspect_ratio=dd.aspectRatio,
            width=dd.width,
            frame_margin=dd.frameMargin,
            frame_padding=dd.framePadding,
            type=dd.type,
            template=[],
        )

        if dd.template is not None:
            for template_item in dd.template:
                dc = PageLayoutTemplate.from_dict(dd=template_item)
                if dc not in obj.template:
                    obj.template.append(dc)
        return obj


@dataclass
class PageLayoutCompact:
    aspect_ratio: float
    width: int
    frame_margin: int
    frame_padding: int
    type: str
    template: list[PageLayoutTemplate]

    @classmethod
    def from_dict(cls, dd):
        obj = cls(
            aspect_ratio=dd.aspectRatio,
            width=dd.width,
            frame_margin=dd.frameMargin,
            frame_padding=dd.framePadding,
            type=dd.type,
            template=[],
        )
        if dd.template is not None:
            for template_item in dd.template:
                dc = PageLayoutTemplate.from_dict(dd=template_item)
                if dc not in obj.template:
                    obj.template.append(dc)
        return obj


@dataclass
class PageLayout:
    id: str
    page_id: int
    is_print_friendly: bool
    is_enabled: bool
    is_dynamic: bool
    has_page_breaks: bool
    content: list[PageLayoutContent]
    standard: PageLayoutStandard
    compact: PageLayoutCompact
    background: PageLayoutBackground

    @classmethod
    def from_dict(cls, dd):
        obj = cls(
            id=dd.layoutId,
            page_id=dd.pageUrn,
            is_print_friendly=dd.printFriendly,
            is_enabled=dd.enabled,
            is_dynamic=dd.isDynamic,
            content=[],
            has_page_breaks=dd.hasPageBreaks,
            standard=PageLayoutStandard.from_dict(dd=dd.standard),
            compact=PageLayoutCompact.from_dict(dd=dd.compact),
            background=PageLayoutBackground.from_dict(dd=dd.background),
        )
        if dd.content is not None:
            for content_item in dd.content:
                dc = PageLayoutContent.from_dict(dd=content_item)
                if dc not in obj.content:
                    obj.content.append(dc)
        return obj

    @classmethod
    def generate_new_background_body(cls):
        background_body = {
            "selectedColor": "#EEE000",
            "textColor": "#4A4A4A",
            "type": "COLOR",
            "darkMode": False,
            "alpha": 1,
        }

        return background_body  # noqa: RET504

    def get_body(self):
        body = {
            "layoutId": self.id,
            "pageUrn": self.page_id,
            "printFriendly": self.is_print_friendly,
            "enabled": self.is_enabled,
            "isDynamic": self.is_dynamic,
            "hasPageBreaks": self.has_page_breaks,
            "standard": {
                "aspectRatio": self.standard.aspect_ratio,
                "width": self.standard.width,
                "frameMargin": self.standard.frame_margin,
                "framePadding": self.standard.frame_padding,
                "type": self.standard.type,
            },
            "compact": {
                "aspectRatio": self.compact.aspect_ratio,
                "width": self.compact.width,
                "frameMargin": self.compact.frame_margin,
                "framePadding": self.compact.frame_padding,
                "type": self.compact.type,
            },
        }
        if self.background is not None:
            body["background"] = self.background.get_body()

        if self.content == [] or self.content is None:
            body["content"] = []
        else:
            temp_list = []
            for content_item in self.content:
                temp_list.append(content_item.get_body())
            body["content"] = temp_list

        if self.standard.template is None or self.standard.template == []:
            body["standard"]["template"] = []
        else:
            temp_list = []
            for template_item in self.standard.template:
                temp_list.append(template_item.get_body())
            body["standard"]["template"] = temp_list

        if self.compact.template is None or self.compact.template == []:
            body["compact"]["template"] = []
        else:
            temp_list = []
            for template_item in self.compact.template:
                temp_list.append(template_item.get_body())
            body["compact"]["template"] = temp_list
        return body


# ============================================================================
# DomoPageLayout subentity (merges layout + content management)
# ============================================================================


@dataclass
class DomoPageLayout(DomoSubEntity):
    """Page layout and content management subentity.

    Manages page layout configuration and content operations including cards and datasets.
    Combines layout management with content operations that require page definition.

    Attributes:
        layout: PageLayout configuration object
        cards: list of DomoCard objects on the page
        datasets: list of DomoDataset objects used by page cards

    Example:
        >>> page = await DomoPage.get_by_id(page_id="123", auth=auth)
        >>> # Get cards from page
        >>> await page.Layout.get_cards()
        >>> print(f"Found {len(page.Layout.cards)} cards")
        >>> # Update layout
        >>> await page.Layout.update(layout_changes={...})
    """

    layout: PageLayout | None = None
    cards: list[Any] = field(default_factory=list)
    datasets: list[Any] = field(default_factory=list)

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> PageLayout:
        """Fetch the page layout from the v4/layouts API.

        Retrieves the full layout including content slots and grid templates.
        Stores the result in self.layout for subsequent operations.

        Args:
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            PageLayout object with content slots and grid templates
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # First, get the layout ID from the page definition
        if not self.layout:
            res = await page_routes_core.get_page_by_id(
                auth=self.parent.auth,
                page_id=self.parent.id,
                include_layout=True,
                context=context,
            )
            page_data = res.response
            if isinstance(page_data, dict):
                page_data = util_dd.DictDot(page_data)
            if hasattr(page_data, "pageLayoutV4") and page_data.pageLayoutV4:
                self.layout = PageLayout.from_dict(dd=page_data.pageLayoutV4)

        if not self.layout:
            # Fallback: try the direct layout endpoint if we know the layout_id
            raise ValueError(
                f"Could not determine layout ID for page {self.parent.id}. "
                "Fetch the page definition first with include_layout=True."
            )

        # Now fetch the full layout from the v4 endpoint (more complete than pageLayoutV4)
        res = await page_routes_crud.get_page_layout(
            auth=self.parent.auth,
            layout_id=str(self.layout.id),
            context=context,
        )
        dd = (
            util_dd.DictDot(res.response)
            if isinstance(res.response, dict)
            else res.response
        )
        self.layout = PageLayout.from_dict(dd=dd)
        return self.layout

    async def swap_cards(
        self,
        card_mappings: dict[int, int],
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool:
        """Swap card IDs in the layout content slots.

        Replaces cards in the layout by content_key. Acquires write lock,
        updates layout, then releases lock.

        **Appendix behavior**: The Domo layout API is append-only for content
        slots. When you change a cardId on a slot, the old card is NOT deleted —
        it gets displaced to the "appendix" (a hidden section of the page where
        unplaced content lives). Each swap adds a HEADER + the old card to the
        appendix. Repeated swaps will accumulate orphaned cards in the appendix.
        To clean up, use the Domo UI to delete appendix content, or call
        remove_appendix() after swapping.

        Args:
            card_mappings: Dict mapping content_key → new card_id.
                Example: {0: 123456, 2: 789012} replaces the card at
                content_key 0 with card 123456 and content_key 2 with card 789012.
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            True if successful, False otherwise
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if not self.layout:
            await self.get(context=context)

        # Apply card swaps to content slots
        for content_item in self.layout.content:
            if content_item.content_key in card_mappings:
                new_card_id = card_mappings[content_item.content_key]
                content_item.card_id = new_card_id
                content_item.card_urn = str(new_card_id)

        # Push the updated layout (update() uses self.layout.get_body() internally)
        return await self.update(context=context)

    @within_trace
    async def get_cards(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        parent_auth_retrieval_fn: Callable[[str], Any] | None = None,
        check_if_published: bool | None = None,
        **context_kwargs,
    ):
        """Get all cards from the page.

        Fetches page definition and returns all cards, optionally checking if they're published.

        Args:
            return_raw: Return raw ResponseGetData without processing
            context: Optional RouteContext for API call configuration
            parent_auth_retrieval_fn: Callable returning publisher auth when given publisher domain
            check_if_published: Check if cards are published (requires subscription check)
            **context_kwargs: Additional context parameters

        Returns:
            list of DomoCard objects or ResponseGetData if return_raw=True
        """

        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await page_routes_core.get_page_definition(
            auth=self.parent.auth, page_id=self.parent.id, context=context
        )

        if return_raw:
            return res

        if len(res.response.get("cards")) == 0:
            return []

        # Local import: DomoCard.card_default -> manager_page imports DomoPage.core, so a
        # module-level import here closes a DomoCard <-> DomoPage cycle.
        from ..DomoCard import core as dc_core

        check_publish = True if check_if_published is None else check_if_published

        self.cards = await dmce.gather_with_concurrency(
            n=60,
            *[  # noqa: B026
                dc_core.DomoCard.get_by_id(
                    card_id=card["id"],
                    auth=self.parent.auth,
                    parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                    check_if_published=check_publish,
                    context=context,
                )
                for card in res.response.get("cards")
            ],
        )

        # Auto-fetch datasets with lineage for each card when parent_auth_retrieval_fn is provided
        if parent_auth_retrieval_fn:
            await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    card.Datasets.get(
                        parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                        context=context,
                    )
                    for card in self.cards
                    if card.Datasets
                ],
            )

        return self.cards

    async def get_datasets(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get all datasets used by cards on the page.

        Args:
            return_raw: Return raw ResponseGetData without processing
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            list of DomoDataset objects or ResponseGetData if return_raw=True
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await page_routes_core.get_page_definition(
            auth=self.parent.auth, page_id=self.parent.id, context=context
        )

        if return_raw:
            return res

        cards = await self.get_cards(context=context)

        card_datasets = await dmce.gather_with_concurrency(
            *[card.get_datasets(context=context) for card in cards],
            n=10,
        )

        self.datasets = [
            ds for ds_ls in card_datasets for ds in ds_ls if ds is not None
        ]

        return self.datasets

    async def update(
        self,
        body: dict | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update page layout.

        Acquires write lock, updates layout, then releases lock.
        If no body is provided, uses self.layout.get_body().

        Args:
            body: Layout configuration dictionary (optional — uses self.layout.get_body() if not provided)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            True if successful, False otherwise
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if not self.layout:
            # Need layout ID - fetch it first
            res = await page_routes_core.get_page_by_id(
                auth=self.parent.auth,
                page_id=self.parent.id,
                include_layout=True,
                context=context,
            )
            page_data = res.response
            if isinstance(page_data, dict):
                page_data = util_dd.DictDot(page_data)
            if hasattr(page_data, "pageLayoutV4") and page_data.pageLayoutV4:
                self.layout = PageLayout.from_dict(dd=page_data.pageLayoutV4)

        if not self.layout:
            return False

        layout_id = self.layout.id
        layout_body = body or self.layout.get_body()

        datetime_now = dt.datetime.now()
        start_time_epoch = dmcv.convert_datetime_to_epoch_millisecond(datetime_now)

        res_writelock = await page_routes_crud.put_writelock(
            auth=self.parent.auth,
            layout_id=layout_id,
            user_id=self.parent.auth.user_id,
            epoch_time=start_time_epoch,
            context=context,
        )

        if res_writelock.status == 200:
            res = await page_routes_crud.update_page_layout(
                auth=self.parent.auth,
                body=layout_body,
                layout_id=layout_id,
                context=context,
            )

            if not res.is_success:
                return False

            res_writelock = await page_routes_crud.delete_writelock(
                auth=self.parent.auth, layout_id=layout_id, context=context
            )
            if res_writelock.status != 200:
                return False

        else:
            return False

        return True
