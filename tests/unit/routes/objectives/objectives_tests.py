r"""
Integration tests for objectives (goals) routes.

This file contains integration tests for the Goals/Objectives product API.
Tests require real API credentials via environment variables.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes.objectives.core import (
    get_events,
    get_objective_drafts,
    get_objectives,
    get_objectives_needing_update,
    get_objectives_report,
    get_periods,
    get_personal_objectives,
    get_team_objectives,
)
from domolibrary.routes.objectives.crud import (
    create_objective,
    delete_objective,
    update_objective,
)
from domolibrary.routes.objectives.tags import (
    create_category,
    create_tag,
    delete_category,
    delete_tag,
    get_tag_categories,
    get_tags,
)

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


def _skip_if_no_creds():
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_objectives():
    _skip_if_no_creds()

    res = await get_objectives(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_personal_objectives():
    _skip_if_no_creds()

    res = await get_personal_objectives(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_team_objectives():
    _skip_if_no_creds()

    res = await get_team_objectives(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_periods():
    _skip_if_no_creds()

    res = await get_periods(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_events():
    _skip_if_no_creds()

    res = await get_events(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_objectives_needing_update():
    _skip_if_no_creds()

    res = await get_objectives_needing_update(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_objective_drafts():
    _skip_if_no_creds()

    res = await get_objective_drafts(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_objectives_report():
    _skip_if_no_creds()

    res = await get_objectives_report(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_tags():
    _skip_if_no_creds()

    res = await get_tags(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_tag_categories():
    _skip_if_no_creds()

    res = await get_tag_categories(auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_update_delete_objective():
    _skip_if_no_creds()

    periods_res = await get_periods(auth=token_auth)
    assert periods_res.is_success
    period_id = periods_res.response[0]["id"]

    create_res = await create_objective(
        auth=token_auth, name="domolibrary test objective", period_id=period_id
    )
    assert create_res.is_success
    objective_id = create_res.response["id"]

    try:
        update_payload = dict(create_res.response)
        update_payload["name"] = "domolibrary test objective (updated)"
        update_res = await update_objective(
            auth=token_auth,
            objective_id=objective_id,
            payload=update_payload,
            period_id=period_id,
        )
        assert update_res.is_success
    finally:
        delete_res = await delete_objective(auth=token_auth, objective_id=objective_id)
        assert delete_res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_update_delete_category_and_tag():
    _skip_if_no_creds()

    category_res = await create_category(
        auth=token_auth, name="domolibrary test category"
    )
    assert category_res.is_success
    category_id = category_res.response["id"]

    try:
        tag_res = await create_tag(
            auth=token_auth, name="domolibrary test tag", category_id=category_id
        )
        assert tag_res.is_success
        tag_id = tag_res.response["id"]

        delete_tag_res = await delete_tag(auth=token_auth, tag_id=tag_id)
        assert delete_tag_res.is_success
    finally:
        delete_category_res = await delete_category(
            auth=token_auth, category_id=category_id
        )
        assert delete_category_res.is_success
