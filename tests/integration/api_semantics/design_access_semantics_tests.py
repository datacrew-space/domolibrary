"""Proofs for how Domo's app-design ACL actually behaves.

Each test here exists to back a specific sentence written elsewhere in the repo.
Cite the test from the claim, not the other way round — a docstring that asserts
API behaviour with nothing runnable behind it is how this repo shipped a defect
that did not exist (see `test_post_admin_permission_is_additive`).

Run: `uv run pytest tests/integration/api_semantics -m integration -v`
"""

from __future__ import annotations

import pytest

from domolibrary.client import get_data as gd


async def _get(auth, path):
    return await gd.get_data(
        auth=auth,
        url=f"https://{auth.domo_instance}.domo.com/api{path}",
        method="GET",
        return_raw=True,
    )


async def _owner_ids(auth, design_id) -> list[int]:
    res = await _get(auth, f"/apps/v1/designs/{design_id}?parts=owners")
    return sorted(o["id"] for o in (res.response or {}).get("owners", []))


async def _post_admins(auth, design_id, ids: list[str]):
    return await gd.get_data(
        auth=auth,
        url=f"https://{auth.domo_instance}.domo.com/api/apps/v1/designs/{design_id}/permissions/ADMIN",
        method="POST",
        body=ids,
        return_raw=True,
    )


async def _find_domoapp_card(auth, page_scan_limit: int = 40) -> int | None:
    """Return the id of any `domoapp` card, or None.

    Walks pages because that is the only listing that surfaces app cards; see
    the note at the call site for the two endpoints that silently return none.
    """
    from domolibrary.routes.page import core as page_core

    res = await page_core.get_pages_adminsummary(auth=auth)
    pages = res.response if isinstance(res.response, list) else []
    for page in pages[:page_scan_limit]:
        page_id = page.get("pageId") if isinstance(page, dict) else None
        if not page_id or not page.get("cardCount"):
            continue
        cards = await _get(auth, f"/content/v1/pages/{page_id}/cards")
        for card in cards.response or []:
            if isinstance(card, dict) and card.get("type") == "domoapp":
                return card["id"]
    return None


async def _a_design_i_can_mutate(auth) -> tuple[str, list[int]]:
    """Find a design whose ACL has >= 2 principals, so omitting one is meaningful."""
    res = await _get(auth, "/apps/v1/designs?limit=200")
    designs = res.response if isinstance(res.response, list) else []
    for d in designs:
        if not isinstance(d, dict) or not d.get("id"):
            continue
        owners = await _owner_ids(auth, d["id"])
        if len(owners) >= 2:
            return d["id"], owners
    pytest.skip("no design with >=2 principals available to mutate safely")


@pytest.mark.asyncio
async def test_post_admin_permission_is_additive(sandbox_auth):
    """PROVES: POST /designs/{id}/permissions/ADMIN does NOT drop omitted principals.

    Backs the `add_design_admin`
    docstring in `routes/enterprise_apps.py`.

    History worth keeping: both previously asserted the OPPOSITE — that this
    endpoint replaces, so `add_design_admin` promoted every owner to admin and
    dropped every admin who was not an owner. That was inferred from the fact
    that it POSTs a full list, never tested, and shipped as documentation. It is
    wrong. This test is why we now know.

    Fully reversible: the original ACL is restored and the restoration asserted,
    so a failure mid-test cannot leave the design mis-shared.
    """
    design_id, before = await _a_design_i_can_mutate(sandbox_auth)
    kept, omitted = before[0], before[1]

    try:
        res = await _post_admins(sandbox_auth, design_id, [str(kept)])
        assert res.status < 300, f"POST rejected: {res.status} {res.response}"

        after = await _owner_ids(sandbox_auth, design_id)
        assert omitted in after, (
            f"principal {omitted} was dropped by a POST that omitted it — the "
            f"endpoint IS a replace, and the docs claiming 'additive' are wrong. "
            f"before={before} after={after}"
        )
        assert set(after) == set(before), f"ACL changed: {before} -> {after}"
    finally:
        await _post_admins(sandbox_auth, design_id, [str(i) for i in before])

    restored = await _owner_ids(sandbox_auth, design_id)
    assert restored == before, f"FAILED TO RESTORE {design_id}: {before} -> {restored}"


@pytest.mark.asyncio
async def test_permissions_endpoint_is_not_readable(sandbox_auth):
    """PROVES: there is no readable per-level permission list on a design.

    `GET /designs/{id}/permissions/{LEVEL}` is 405 for every level, which is why
    `get_design_owners` reads `parts="owners"` — that IS the access list, not a
    substitute for one.
    """
    design_id, _ = await _a_design_i_can_mutate(sandbox_auth)
    for level in ("ADMIN", "READ", "WRITE"):
        res = await _get(
            sandbox_auth, f"/apps/v1/designs/{design_id}/permissions/{level}"
        )
        assert res.status == 405, (
            f"GET .../permissions/{level} returned {res.status}, not 405 — a "
            f"readable per-level list may now exist, which would change what "
            f"get_design_owners should read."
        )


@pytest.mark.asyncio
async def test_app_cards_have_no_owner_list(sandbox_auth):
    """PROVES: the card-owner endpoints 404 for a `domoapp` card.

    App cards carry no owner list of their own — they inherit visibility from
    their page and their app instance. Backs the `replace_card_owners` docstring.

    Both calls 404, so neither mutates anything; this is safe against a live card.
    """
    # App cards are found per-PAGE. `/content/v1/cards?parts=metadata` does not
    # list them, and `/apps/v1/designs?parts=cards` returns no cards part — both
    # were tried and produce an empty set, which looks like "no app cards exist"
    # rather than "wrong endpoint".
    card_id = await _find_domoapp_card(sandbox_auth)
    if card_id is None:
        pytest.skip("no domoapp card on this instance to probe")

    base = f"https://{sandbox_auth.domo_instance}.domo.com/api"

    put = await gd.get_data(
        auth=sandbox_auth,
        url=f"{base}/content/v1/cards/{card_id}/owners",
        method="PUT",
        body=[{"id": "1", "type": "USER"}],
        return_raw=True,
    )
    assert put.status == 404, f"PUT .../owners returned {put.status}, not 404"

    post = await gd.get_data(
        auth=sandbox_auth,
        url=f"{base}/content/v1/cards/owners/ADD",
        method="POST",
        body={"cardIds": [card_id], "owners": [{"id": 1, "type": "USER"}]},
        return_raw=True,
    )
    assert post.status == 404, f"POST .../owners/ADD returned {post.status}, not 404"
