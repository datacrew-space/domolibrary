"""Unit tests for the read-only publication-content routes (mocked HTTP)."""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish import content as pc

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)
BASE = "https://test-instance.domo.com/api/publish/v2/publications/contents/pub1/"

CASES = [
    ("get_publication_card_union", [], "card"),
    ("get_publication_app_collections", [], "card/app/collections"),
    ("get_publication_app_templates", [], "card/app/templates"),
    ("get_publication_card_calc_dspub_map", [], "card/calc-dspub-map"),
    (
        "get_publication_doc_preview_metadata",
        ["data_file_id-v", "revision_id-v"],
        "card/doc-previews/data_file_id-v/revision_id-v/metadata",
    ),
    (
        "get_publication_doc_preview_file",
        ["data_file_id-v", "revision_id-v", "image_type-v"],
        "card/doc-previews/data_file_id-v/revision_id-v/image_type-v",
    ),
    ("get_publication_card_union_v2", [], "card/v2"),
    ("get_publication_chart_color_palettes", [], "chart-color-palettes"),
    (
        "get_publication_orchestration_entity",
        ["entity_type-v"],
        "content-orchestration/entity/entity_type-v",
    ),
    (
        "get_publication_custom_map",
        ["custom_map_name-v"],
        "custom-maps/custom_map_name-v",
    ),
    ("get_publication_custom_roles", [], "custom-roles"),
    ("get_publication_datasource", [], "datasource"),
    ("get_publication_shared_beastmode_map", [], "datasource/shared-beastmode-map"),
    (
        "get_publication_beastmode_templates",
        ["data_source_id-v"],
        "datasources/data_source_id-v/beastmodes/templates",
    ),
]


def _fake(calls, status=200, ok=True):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=status, response={"k": 1}, is_success=ok)

    return fake


@pytest.mark.parametrize(("name", "args", "suffix"), CASES)
@pytest.mark.asyncio
async def test_route_issues_get_to_expected_url(monkeypatch, name, args, suffix):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    res = await getattr(pc, name)(token_auth, "pub1", *args)

    assert res.response == {"k": 1}
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == BASE + suffix


@pytest.mark.parametrize(("name", "args", "suffix"), CASES)
@pytest.mark.asyncio
async def test_route_raises_on_non_2xx(monkeypatch, name, args, suffix):
    monkeypatch.setattr(gd, "get_data", _fake([], status=404, ok=False))

    with pytest.raises(pc.GET_PublishContent_Error):
        await getattr(pc, name)(token_auth, "pub1", *args)


@pytest.mark.asyncio
async def test_return_raw_skips_the_error(monkeypatch):
    monkeypatch.setattr(gd, "get_data", _fake([], status=404, ok=False))

    res = await pc.get_publication_datasource(token_auth, "pub1", return_raw=True)

    assert res.status == 404


def test_all_lists_every_route():
    assert {c[0] for c in CASES} <= set(pc.__all__)
