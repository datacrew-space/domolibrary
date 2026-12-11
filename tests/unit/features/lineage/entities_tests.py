"""Integration tests validating lineage behavior for key entity types."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoPage.core import DomoPage

DATASET_ID = "61398a73-485a-47d5-8aee-96b8e10a2597"
DATASET_VIEW_ID = "491079cb-cea7-40a8-b2d9-67b0c3f1c5f3"
CARD_ID = "5426091139"
PAGE_ID = "195028404"
PAGE_CARD_IDS = {
    "788377951",
    "9612949731",
    "6104484919",
    "5494334942",
    "5426091139",
    "97956430",
    "6486075584",
}


pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def dataset_lineage(token_auth):
    dataset = await DomoDataset.get_by_id(auth=token_auth, dataset_id=DATASET_ID)
    lineage = await dataset.Lineage.get(recursive=False, max_depth=1)
    return dataset, lineage


@pytest_asyncio.fixture(scope="module")
async def dataset_view_lineage(token_auth):
    dataset_view = await DomoDataset.get_by_id(
        auth=token_auth, dataset_id=DATASET_VIEW_ID
    )
    lineage = await dataset_view.Lineage.get(recursive=False, max_depth=1)
    return dataset_view, lineage


@pytest_asyncio.fixture(scope="module")
async def card_lineage(token_auth):
    card = await DomoCard.get_by_id(auth=token_auth, card_id=CARD_ID)
    lineage = await card.Lineage.get(recursive=False)
    return card, lineage


@pytest_asyncio.fixture(scope="module")
async def page_lineage(token_auth):
    page = await DomoPage.get_by_id(auth=token_auth, page_id=PAGE_ID)
    lineage = await page.Lineage.get(recursive=False, max_depth=1)
    return page, lineage


def test_dataset_is_not_view(dataset_lineage):
    dataset, _ = dataset_lineage
    assert dataset.is_view is False


def test_dataset_lineage_has_single_view(dataset_lineage):
    _, lineage = dataset_lineage
    assert len(lineage) == 1


def test_dataset_lineage_link_type(dataset_lineage):
    _, lineage = dataset_lineage
    assert lineage[0].type == "DATA_SOURCE"


def test_dataset_lineage_link_id(dataset_lineage):
    _, lineage = dataset_lineage
    assert lineage[0].id == DATASET_VIEW_ID


def test_dataset_lineage_link_entity_is_view(dataset_lineage):
    _, lineage = dataset_lineage
    assert lineage[0].entity is not None and lineage[0].entity.is_view is True


def test_dataset_view_is_view(dataset_view_lineage):
    dataset_view, _ = dataset_view_lineage
    assert dataset_view.is_view is True


def test_dataset_view_lineage_has_parent(dataset_view_lineage):
    _, lineage = dataset_view_lineage
    dataset_links = [link for link in lineage if link.type == "DATA_SOURCE"]
    assert dataset_links


def test_dataset_view_lineage_parent_id(dataset_view_lineage):
    _, lineage = dataset_view_lineage
    dataset_links = [link for link in lineage if link.type == "DATA_SOURCE"]
    assert dataset_links[0].id == DATASET_ID


def test_dataset_view_lineage_parent_not_view(dataset_view_lineage):
    _, lineage = dataset_view_lineage
    dataset_links = [link for link in lineage if link.type == "DATA_SOURCE"]
    parent_entity = dataset_links[0].entity
    assert parent_entity is not None and parent_entity.is_view is False


def test_card_lineage_has_single_link(card_lineage):
    _, lineage = card_lineage
    assert len(lineage) == 1


def test_card_lineage_link_type(card_lineage):
    _, lineage = card_lineage
    assert lineage[0].type == "DATA_SOURCE"


def test_card_lineage_link_id(card_lineage):
    _, lineage = card_lineage
    assert lineage[0].id == DATASET_VIEW_ID


def test_card_lineage_link_entity_is_view(card_lineage):
    _, lineage = card_lineage
    assert lineage[0].entity is not None and lineage[0].entity.is_view is True


def test_page_lineage_not_empty(page_lineage):
    _, lineage = page_lineage
    assert len(lineage) > 0


def test_page_lineage_all_cards(page_lineage):
    _, lineage = page_lineage
    assert all(link.type == "CARD" for link in lineage)


def test_page_lineage_expected_cards(page_lineage):
    _, lineage = page_lineage
    card_ids = {link.id for link in lineage}
    assert card_ids >= PAGE_CARD_IDS
