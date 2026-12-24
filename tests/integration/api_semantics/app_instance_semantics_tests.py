"""Proofs for how Domo's app-instance (Custom App wiring) API behaves.

`PUT /api/apps/v1/instances/{id}` is the endpoint behind the card wiring screen.
Its two surprising behaviours — a 200 that discards unrecognised keys, and
whole-object replace semantics — are the reason anything writing to it must read
back before believing it worked.

Run: `uv run pytest tests/integration/api_semantics -m integration -v`
"""

from __future__ import annotations

import copy

import pytest

from domolibrary.client import get_data as gd


async def _call(auth, method, path, body=None):
    return await gd.get_data(
        auth=auth,
        url=f"https://{auth.domo_instance}.domo.com/api{path}",
        method=method,
        body=body,
        return_raw=True,
    )


@pytest.fixture
async def temp_instance(sandbox_auth):
    """A `?temporary=true` app instance, deleted afterwards.

    Domo's own throwaway flag — this is the safe surface for probing write
    semantics without touching a wired, live app.
    """
    res = await _call(sandbox_auth, "GET", "/apps/v1/designs?limit=200")
    designs = res.response if isinstance(res.response, list) else []
    if not designs:
        pytest.skip("no app design on this instance")
    design_id = designs[0]["id"]

    vres = await _call(sandbox_auth, "GET", f"/apps/v1/designs/{design_id}/versions")
    versions = vres.response or []
    version = versions[-1]
    if isinstance(version, dict):
        version = version.get("version") or version.get("name")

    created = await _call(
        sandbox_auth,
        "POST",
        "/apps/v1/instances?temporary=true",
        {"designId": design_id, "designVersion": version, "id": None},
    )
    instance = (created.response or {}).get("instance", created.response)
    instance_id = instance["id"]

    yield sandbox_auth, instance_id

    await _call(sandbox_auth, "DELETE", f"/apps/v1/instances/{instance_id}")


@pytest.mark.asyncio
async def test_put_returns_200_while_discarding_unknown_keys(temp_instance):
    """PROVES: a 200 from PUT /apps/v1/instances/{id} does NOT mean the write landed.

    Domo silently nulls keys it does not recognise and still answers 200, so
    `is_success` cannot distinguish "stored" from "ignored". Anything writing
    here must GET afterwards and compare.

    This is the general shape of the failure to watch for with this API, and
    the reason a caller should re-read and
    hard-fail instead of trusting its status code.
    """
    auth, instance_id = temp_instance
    current = (await _call(auth, "GET", f"/apps/v1/instances/{instance_id}")).response

    body = copy.deepcopy(current)
    # `packageId`/`version`/`functionName` are the real field names; `id`,
    # `packageVersion` and a nested `package` object are NOT, and get nulled.
    body["packagesMapping"] = [
        {
            "alias": "probeAlias",
            "id": "not-the-real-key",
            "packageVersion": "not-the-real-key",
            "package": {"id": "not-the-real-key"},
            "functionName": "probe_fn",
        }
    ]

    res = await _call(auth, "PUT", f"/apps/v1/instances/{instance_id}", body)
    assert res.status == 200, f"expected a misleading 200, got {res.status}"

    after = (await _call(auth, "GET", f"/apps/v1/instances/{instance_id}")).response
    stored = (after.get("packagesMapping") or [{}])[0]

    assert stored.get("functionName") == "probe_fn", "a recognised key should persist"
    assert stored.get("packageId") is None, (
        "unrecognised key `id` appears to have been accepted as packageId — the "
        "field-name mapping may have changed; re-derive it before trusting "
        "wire_app.py's shape."
    )
    assert "packageVersion" not in stored or stored.get("packageVersion") is None


@pytest.mark.asyncio
async def test_put_replaces_the_whole_instance(temp_instance):
    """PROVES: PUT /apps/v1/instances/{id} replaces the object, it does not merge.

    Sending a body that omits `packagesMapping` clears it. This is why
    `wire_app.py`'s ownership step starts from a fresh GET rather than a
    hand-built body — an ownership change built from partial fields would
    silently un-wire the app.
    """
    auth, instance_id = temp_instance

    current = (await _call(auth, "GET", f"/apps/v1/instances/{instance_id}")).response
    seeded = copy.deepcopy(current)
    seeded["packagesMapping"] = [{"alias": "probeAlias", "functionName": "probe_fn"}]
    await _call(auth, "PUT", f"/apps/v1/instances/{instance_id}", seeded)

    before = (await _call(auth, "GET", f"/apps/v1/instances/{instance_id}")).response
    assert before.get("packagesMapping"), "precondition: mapping seeded"

    stripped = copy.deepcopy(before)
    stripped.pop("packagesMapping", None)
    await _call(auth, "PUT", f"/apps/v1/instances/{instance_id}", stripped)

    after = (await _call(auth, "GET", f"/apps/v1/instances/{instance_id}")).response
    assert not after.get("packagesMapping"), (
        "omitting packagesMapping preserved it — the endpoint merges rather than "
        "replaces, and callers that re-read a full object before PUTting are "
        "being more careful than they need to be (harmless, but the docs lie)."
    )
