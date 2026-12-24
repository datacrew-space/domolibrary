"""Tests ensuring card lineage aligns with raw metadata and API responses."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.classes.DomoCard.core import DomoCard

CARD_ID = "5426091139"
CARD_DATASET_VIEW_ID = "491079cb-cea7-40a8-b2d9-67b0c3f1c5f3"

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def card_with_lineage(token_auth):
    card = await DomoCard.get_by_id(auth=token_auth, card_id=CARD_ID)
    lineage = await card.Lineage.get(recursive=False)
    raw_api = await card.Lineage.get_datacenter_lineage(return_raw=True)
    return card, lineage, raw_api


def test_card_metadata_contains_single_datasource(card_with_lineage):
    card, _, _ = card_with_lineage
    datasources = card.raw.get("datasources", []) if getattr(card, "raw", None) else []
    assert len(datasources) == 1


def test_card_metadata_datasource_matches_view(card_with_lineage):
    card, _, _ = card_with_lineage
    datasources = card.raw.get("datasources", []) if getattr(card, "raw", None) else []
    assert datasources[0].get("dataSourceId") == CARD_DATASET_VIEW_ID


def test_card_lineage_contains_single_link(card_with_lineage):
    _, lineage, _ = card_with_lineage
    assert len(lineage) == 1


def test_card_lineage_link_is_view(card_with_lineage):
    _, lineage, _ = card_with_lineage
    link = lineage[0]
    assert link.type == "DATA_SOURCE"
    assert link.id == CARD_DATASET_VIEW_ID
    assert link.entity is not None and link.entity.is_view is True


def test_card_raw_api_contains_view_and_dataset(card_with_lineage):
    card, _, raw_api = card_with_lineage
    response = raw_api.response if hasattr(raw_api, "response") else {}
    assert CARD_DATASET_VIEW_ID in {obj.get("id") for obj in response.values()}
    assert card.id != CARD_DATASET_VIEW_ID


def test_card_raw_api_view_has_dataset_parent(card_with_lineage):
    _, _, raw_api = card_with_lineage
    response = raw_api.response if hasattr(raw_api, "response") else {}
    view_entry = next(
        (
            obj
            for obj in response.values()
            if str(obj.get("id")) == CARD_DATASET_VIEW_ID
        ),
        None,
    )
    assert view_entry is not None
    parent_ids = {parent.get("id") for parent in view_entry.get("parents", [])}
    assert parent_ids, "Dataset view should list its parent dataset in API response"
